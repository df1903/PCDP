"""
estado_juego.py — Recurso compartido central

LECCIÓN: CONDICIÓN DE CARRERA (Race Condition)
═══════════════════════════════════════════════

Una condición de carrera ocurre cuando el resultado depende del
orden en que el SO planifica los hilos — un orden que el programa-
dor no puede predecir. No produce excepción; produce datos corruptos.

EJEMPLO CONCRETO — la resta de vidas en este juego:
────────────────────────────────────────────────────
Supón vidas = 1. Blinky y Pinky detectan colisión al mismo tiempo.

La instrucción `vidas -= 1` se descompone en bytecode en 3 pasos:

    PASO 1: LOAD  vidas       → leer el valor actual (1)
    PASO 2: BINARY_OP  -  1   → calcular  1 - 1 = 0
    PASO 3: STORE vidas       → escribir 0

El SO puede interrumpir un hilo entre cualquier par de pasos:

    Hilo Blinky              Hilo Pinky
    ─────────────────────    ─────────────────────
    LOAD  vidas → 1
    BINARY_OP   → 0
    [context switch]
                             LOAD  vidas → 1   ← lee valor VIEJO
                             BINARY_OP   → 0
                             STORE vidas = 0
    [context switch]
    STORE vidas = 0          ← sobreescribe, pero da lo mismo
    if vidas == 0 → game over
                             if vidas == 0 → game over   ← ¡DOBLE!

Resultado: dos game-overs, o un golpe se ignora silenciosamente.
No hay traceback. Solo lógica rota.

LA SOLUCIÓN — threading.Lock():
────────────────────────────────
Un Lock garantiza EXCLUSIÓN MUTUA: solo un hilo puede estar dentro
del bloque protegido en cualquier momento. Los demás esperan.

Forma larga (equivalente exacto de `with lock:`):

    lock.acquire()          ← bloquea si otro hilo lo tiene
    try:
        vidas -= 1          ← sección crítica: solo un hilo aquí
    finally:
        lock.release()      ← SIEMPRE libera, incluso si hay excepción

Forma idiomática (la que usaremos):

    with lock:
        vidas -= 1          ← acquire al entrar, release al salir

El context-manager garantiza el release incluso ante excepciones.

¿QUÉ PASA SI OLVIDAMOS LIBERAR EL LOCK?
────────────────────────────────────────
Si un hilo hace lock.acquire() pero nunca llama a lock.release()
(por un bug, un return prematuro, o una excepción no capturada):

    Hilo A:  lock.acquire()  →  hace algo  →  *crash sin release*
    Hilo B:  lock.acquire()  →  espera...  →  espera...  →  FOREVER

El programa no crashea — simplemente se congela. El hilo B queda
en estado BLOQUEADO indefinidamente. Esto se llama DEADLOCK.
Por eso `with lock:` es preferible a acquire/release manual:
el `finally` implícito garantiza el release en cualquier escenario.
"""

import threading
import time


class EstadoJuego:
    """
    Único dueño del estado mutable visible desde múltiples hilos.

    Mapa de recursos compartidos:
    ┌─────────────────┬──────────────────┬────────────────────────┐
    │ Recurso         │ Escritor(es)     │ Lector(es)             │
    ├─────────────────┼──────────────────┼────────────────────────┤
    │ _puntaje        │ hilo principal   │ hilo principal         │
    │ _vidas          │ hilos fantasma   │ hilo principal,        │
    │                 │ (perder_vida)    │ renderer               │
    │ pacman_golpeado │ hilos fantasma   │ hilo principal         │
    │ _game_over      │ hilos fantasma   │ hilo principal,        │
    │                 │ (vía Event.set)  │ hilos fantasma         │
    └─────────────────┴──────────────────┴────────────────────────┘
    """

    COOLDOWN_GOLPE = 1.5  # segundos de invencibilidad tras recibir daño

    def __init__(self, vidas_iniciales: int = 3):
        # Puntaje — Lock dedicado (operaciones rápidas, sin contención alta)
        self._puntaje      = 0
        self._lock_puntaje = threading.Lock()

        # Vidas — mismo Lock protege también el timestamp del cooldown.
        # Verificar el cooldown Y restar vida deben ser una operación
        # atómica compuesta (ver perder_vida() abajo).
        self._vidas               = vidas_iniciales
        self._lock_vidas          = threading.Lock()
        self._tiempo_ultimo_golpe = 0.0

        # threading.Event: flag thread-safe con primitiva de espera.
        # Ventaja sobre bool+Lock: wait() permite a un hilo dormir
        # eficientemente hasta que el flag cambie, sin busy-wait.
        self.pacman_golpeado = threading.Event()  # fantasma → main thread
        self._game_over      = threading.Event()  # main thread lo lee

        # Nivel de dificultad — Director escribe, renderer lee
        self._nivel      = 0
        self._lock_nivel = threading.Lock()

        # Gate de pausa: set=corriendo, clear=pausado.
        # Todos los hilos secundarios llaman wait() al inicio de
        # cada iteración. Mientras el Event esté clear(), los hilos
        # bloquean aquí sin consumir CPU (no hay busy-wait).
        # Cuando el hilo principal llama set(), todos se desbloquean
        # simultáneamente — una señal de broadcast nativa de Python.
        self.permiso_correr = threading.Event()
        self.permiso_correr.set()  # arranca en modo corriendo

    # ── Lectura ───────────────────────────────────────────────────────

    @property
    def puntaje(self) -> int:
        with self._lock_puntaje:
            return self._puntaje

    @property
    def vidas(self) -> int:
        with self._lock_vidas:
            return self._vidas

    def es_game_over(self) -> bool:
        return self._game_over.is_set()

    @property
    def nivel(self) -> int:
        with self._lock_nivel:
            return self._nivel

    def esta_pausado(self) -> bool:
        return not self.permiso_correr.is_set()

    # ── Escritura ─────────────────────────────────────────────────────

    def sumar_puntaje(self, puntos: int) -> None:
        with self._lock_puntaje:
            self._puntaje += puntos

    def perder_vida(self) -> bool:
        """
        Resta una vida de forma atómica. Retorna True si se procesó.

        La ATOMICIDAD COMPUESTA es la clave aquí:
        El cooldown y la resta deben vivir dentro del MISMO lock.
        Si los separáramos en dos operaciones con lock distintos:

            if not_en_cooldown():   ← lock adquirido y liberado
                vidas -= 1          ← segundo lock adquirido

        Dos fantasmas podrían pasar ambos el primer if antes de que
        ninguno haya ejecutado el segundo bloque. Resultado: dos
        restas. Con un solo `with self._lock_vidas:` que envuelve
        ambas operaciones, esto es imposible por definición.
        """
        with self._lock_vidas:
            ahora = time.monotonic()
            if ahora - self._tiempo_ultimo_golpe < self.COOLDOWN_GOLPE:
                return False  # cooldown activo — golpe ignorado

            self._tiempo_ultimo_golpe = ahora
            if self._vidas > 0:
                self._vidas -= 1

            if self._vidas == 0:
                self._game_over.set()
            else:
                # Señaliza al hilo principal para resetear la posición
                # de Pacman. El hilo principal limpiará el evento.
                self.pacman_golpeado.set()

            return True

    def set_nivel(self, nivel: int) -> None:
        with self._lock_nivel:
            self._nivel = nivel

    def pausar(self) -> None:
        self.permiso_correr.clear()  # bloquea a todos los hilos en wait()

    def reanudar(self) -> None:
        self.permiso_correr.set()    # desbloquea a todos simultáneamente

    def reiniciar(self, vidas: int = 3) -> None:
        """Usado al empezar un nuevo nivel o reiniciar la partida."""
        with self._lock_puntaje:
            self._puntaje = 0
        with self._lock_vidas:
            self._vidas = vidas
            self._tiempo_ultimo_golpe = 0.0
        with self._lock_nivel:
            self._nivel = 0
        self.pacman_golpeado.clear()
        self._game_over.clear()
        self.permiso_correr.set()
