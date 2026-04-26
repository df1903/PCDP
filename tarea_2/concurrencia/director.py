"""
director.py — Hilo supervisor de dificultad

LECCIÓN: COMUNICACIÓN SEGURA ENTRE HILOS
═════════════════════════════════════════

Cuando dos hilos necesitan comunicarse, existen tres mecanismos
principales en Python. Usamos los tres en este proyecto:

┌──────────────────────┬──────────────────────────────────────────┐
│ Mecanismo            │ Cuándo usarlo                            │
├──────────────────────┼──────────────────────────────────────────┤
│ Variable + Lock      │ Valor escalar que ambos hilos leen y     │
│                      │ escriben (puntaje, vidas, velocidad).    │
├──────────────────────┼──────────────────────────────────────────┤
│ threading.Event      │ Señal binaria one-way: notificar un      │
│                      │ cambio de estado (pausa, game-over,      │
│                      │ golpe). El receptor puede hacer wait()   │
│                      │ sin consumir CPU (no busy-wait).         │
├──────────────────────┼──────────────────────────────────────────┤
│ queue.Queue          │ Mensajes complejos entre hilos. FIFO     │
│                      │ thread-safe integrado. Para casos donde  │
│                      │ el receptor procesa los mensajes en      │
│                      │ orden (ej. sistema de chat, pipeline).   │
└──────────────────────┴──────────────────────────────────────────┘

EL PATRÓN "SLEEP INTERRUMPIBLE":
─────────────────────────────────
El Director duerme entre chequeos, pero debe poder terminar
rápido cuando se le señaliza. La diferencia es crítica:

    time.sleep(0.5)              # NO interrumpible
    ─────────────────────────────────────────────────
    t=0.0  Director empieza a dormir
    t=0.1  main llama detener() → _stop_event.set()
    t=0.5  Director se despierta y detecta stop_event
    Latencia de apagado: hasta 0.5s

    _stop_event.wait(timeout=0.5)  # SÍ interrumpible
    ─────────────────────────────────────────────────
    t=0.0  Director empieza a esperar
    t=0.1  main llama detener() → _stop_event.set()
           wait() retorna INMEDIATAMENTE porque el Event se activó
    t=0.1  Director detecta stop_event y sale del bucle
    Latencia de apagado: ~0ms

CÓMO EL DIRECTOR MODIFICA VARIABLES DE HILOS EN EJECUCIÓN:
────────────────────────────────────────────────────────────
El Director llama `fantasma.set_velocidad(v)`, que adquiere
el lock de velocidad del fantasma y escribe el nuevo valor.

Mientras tanto, el fantasma puede estar:
  a) Durmiendo en time.sleep() — no hay conflicto, no hay lock
  b) Leyendo su velocidad con _get_velocidad() — el lock hace que
     uno espere al otro; el más corto (~microsegundos) cede el paso

No hay riesgo de deadlock porque:
  1. Ningún hilo adquiere dos locks al mismo tiempo en este flujo
  2. El Director solo adquiere _lock_vel del fantasma (un lock)
  3. El fantasma en _get_velocidad() solo adquiere su _lock_vel
  Regla: deadlock requiere un CICLO de dependencias de locks.
  Aquí no hay ciclo → no hay deadlock.
"""

import threading


# (umbral_puntaje, multiplicador_velocidad, etiqueta)
# Multiplicador < 1.0 → duerme menos → se mueve más rápido
NIVELES = [
    (0,   1.00, "INICIO"),
    (100, 0.80, "NIVEL 1 +"),
    (250, 0.62, "NIVEL 2 ++"),
    (500, 0.45, "NIVEL 3 +++"),
    (800, 0.30, "MAXIMO !!!"),
]


class DirectorJuego(threading.Thread):
    """
    Hilo supervisor: observa el puntaje y ajusta la velocidad de
    los fantasmas cuando se cruzan los umbrales de dificultad.

    No interactúa con Pygame ni con el mapa. Solo lee el puntaje
    (via estado) y escribe la velocidad de los fantasmas (via
    su API thread-safe). Es el ejemplo más limpio de comunicación
    hilo-a-hilo de todo el proyecto.
    """

    def __init__(self, estado, fantasmas: list, intervalo: float = 0.4):
        super().__init__(name="DirectorJuego", daemon=True)
        self._estado    = estado
        self._fantasmas = fantasmas
        self._intervalo = intervalo     # segundos entre chequeos de puntaje
        self._stop_event   = threading.Event()
        self._nivel_actual = -1         # -1 fuerza aplicar nivel 0 al arrancar

    def detener(self) -> None:
        self._stop_event.set()

    # ── Cuerpo del hilo ───────────────────────────────────────────────

    def run(self) -> None:
        while not self._stop_event.is_set() and not self._estado.es_game_over():
            puntaje     = self._estado.puntaje
            nuevo_nivel = self._nivel_para(puntaje)

            if nuevo_nivel != self._nivel_actual:
                self._nivel_actual = nuevo_nivel
                self._aplicar_nivel(nuevo_nivel)
                self._estado.set_nivel(nuevo_nivel)

            # SLEEP INTERRUMPIBLE — ver docstring del módulo
            # Si detener() activa _stop_event, wait() retorna en ~0ms
            # en lugar de esperar el intervalo completo.
            self._stop_event.wait(timeout=self._intervalo)

    # ── Lógica interna ────────────────────────────────────────────────

    def _nivel_para(self, puntaje: int) -> int:
        nivel = 0
        for i, (umbral, _, _) in enumerate(NIVELES):
            if puntaje >= umbral:
                nivel = i
        return nivel

    def _aplicar_nivel(self, nivel: int) -> None:
        """
        Modifica la velocidad de cada fantasma en ejecución.

        El Director llama set_velocidad() desde su propio hilo.
        Cada Fantasma protege 'velocidad' con su _lock_vel, de modo
        que la escritura del Director y la lectura del Fantasma en
        su run() no se pisan nunca.
        """
        _, multiplicador, _ = NIVELES[nivel]
        for f in self._fantasmas:
            nueva_vel = f.vel_base * multiplicador
            f.set_velocidad(nueva_vel)

    @staticmethod
    def etiqueta_nivel(nivel: int) -> str:
        if 0 <= nivel < len(NIVELES):
            return NIVELES[nivel][2]
        return ""
