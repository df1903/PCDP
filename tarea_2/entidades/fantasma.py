"""
fantasma.py

LECCIÓN DE HILOS — léelo de arriba a abajo como un tutorial:

PASO 1 — Crear un hilo: heredar de threading.Thread
   Al hacer `class Fantasma(threading.Thread)` le decimos a Python
   que esta clase ES un hilo. Todavía no existe en el SO; solo es
   un objeto Python con metadatos (nombre, estado, pila vacía).

PASO 2 — Inicializar: llamar a super().__init__()
   Esto registra el hilo en el subsistema de threading de CPython
   y le asigna un identificador interno. Sigue sin existir en el SO.

PASO 3 — Definir run(): el código que vive dentro del hilo
   `run()` es el "main" del hilo secundario. Todo lo que pongas
   aquí se ejecuta en paralelo (concurrente) con el hilo principal.
   NUNCA llames a run() directamente — eso lo ejecutaría en tu
   hilo actual sin crear ningún hilo nuevo.

PASO 4 — start(): nacer
   `start()` le pide al SO que cree un hilo real (un kernel thread).
   El SO asigna una pila de ejecución y llama a run() en ese nuevo
   contexto. Retorna INMEDIATAMENTE al hilo que llamó a start().

PASO 5 — join(): esperar la muerte
   `join()` bloquea al hilo que lo llama hasta que el hilo objetivo
   termina (run() retorna). Úsalo al cerrar el juego para asegurarte
   de que ningún fantasma queda ejecutándose después de `pygame.quit()`.
"""

import threading
import time
import random
import math
import pygame

from config import TILE_SIZE, COLS, ROWS


# Direcciones en coordenadas de TILE (dcol, dfila)
DIRS = {
    "DERECHA":    ( 1,  0),
    "IZQUIERDA":  (-1,  0),
    "ABAJO":      ( 0,  1),
    "ARRIBA":     ( 0, -1),
}
DIRS_LISTA = list(DIRS.values())


class Fantasma(threading.Thread):
    """
    Cada instancia de Fantasma ES un hilo del SO.

    Flujo de vida:
        __init__()  →  start()  →  run() [bucle]  →  detener()  →  join()
        (objeto)       (nace)       (vive)            (señal)       (muere)

    Diseño thread-safety:
    - La posición (col, fila) está protegida por _lock_pos.
      El renderer la lee en el hilo principal; el fantasma la escribe
      en su propio hilo. Sin lock → race condition → posición corrupta.
    - _stop_event es un threading.Event: el hilo principal lo activa
      con set() y el fantasma lo detecta en su bucle con is_set().
    """

    RADIO = TILE_SIZE // 2 - 2

    def __init__(self, nombre: str, col: int, fila: int,
                 color: tuple, mapa, pacman, estado,
                 velocidad: float = 0.25):
        super().__init__(name=nombre, daemon=True)

        self.mapa      = mapa
        self._pacman   = pacman   # referencia para leer pos_tile()
        self._estado   = estado   # referencia para llamar perder_vida()
        self.color     = color
        self.velocidad = velocidad

        self._lock_pos = threading.Lock()
        self._col  = col
        self._fila = fila

        # Velocidad — recurso compartido entre este hilo (lectura en run)
        # y el DirectorJuego (escritura en _aplicar_nivel).
        # _vel_base nunca cambia; velocidad sí cambia bajo _lock_vel.
        self._vel_base  = velocidad
        self._velocidad = velocidad
        self._lock_vel  = threading.Lock()

        self._dir        = random.choice(DIRS_LISTA)
        self._stop_event = threading.Event()

    # ── Interfaz pública (llamada desde el hilo principal) ────────────

    @property
    def vel_base(self) -> float:
        return self._vel_base

    def detener(self) -> None:
        self._stop_event.set()

    def set_velocidad(self, nueva: float) -> None:
        """
        Llamado por DirectorJuego desde su propio hilo.
        El lock garantiza que el fantasma no lee una velocidad
        parcialmente escrita (aunque en CPython el float write
        sería atómico, el lock lo hace correcto en toda implementación).
        """
        with self._lock_vel:
            self._velocidad = max(nueva, 0.06)  # piso de seguridad

    def _get_velocidad(self) -> float:
        with self._lock_vel:
            return self._velocidad

    def pos_tile(self):
        """Lectura thread-safe de la posición en tiles."""
        with self._lock_pos:
            return self._col, self._fila

    def pos_px(self):
        """Lectura thread-safe de la posición en píxeles (centro)."""
        with self._lock_pos:
            return (
                self._col * TILE_SIZE + TILE_SIZE // 2,
                self._fila * TILE_SIZE + TILE_SIZE // 2,
            )

    # ── PASO 3: run() — el cuerpo del hilo ───────────────────────────

    def run(self):
        """
        Este método es llamado por el SO cuando start() crea el hilo.
        Corre en su propio contexto de ejecución, con su propia pila.

        El bucle tiene dos fases por iteración:
          1. Calcular y aplicar el siguiente movimiento (CPU, ~microsegundos).
          2. time.sleep(velocidad)  ← BLOQUEO VOLUNTARIO (ver explicación abajo).

        SOBRE EL SLEEP Y EL CONTEXT SWITCH (requisito educativo):
        ──────────────────────────────────────────────────────────
        Cuando este hilo ejecuta time.sleep(0.25), ocurre lo siguiente:

        a) time.sleep() es una syscall. El hilo le dice al SO:
           "No me des CPU durante al menos 0.25 segundos".

        b) El SO marca este hilo como BLOQUEADO (estado: sleeping).
           Una vez bloqueado, NO consume CPU — no hay busy-wait.

        c) El SCHEDULER del SO elige qué hilo ejecutar a continuación.
           Con 3 fantasmas y el hilo principal, el scheduler rotará
           entre los hilos LISTOS (no bloqueados). Este proceso se
           llama CONTEXT SWITCH:
             - Guarda el estado de registros de la CPU del hilo saliente.
             - Carga el estado de registros del hilo entrante.
             - Costo: ~1-10 microsegundos por switch.

        d) Después de 0.25s, el SO despierta este hilo y lo pone en
           estado LISTO. En la próxima ranura de CPU que le asigne
           el scheduler, continúa desde la instrucción siguiente al sleep.

        GIL + sleep: durante el sleep, CPython libera el GIL.
        Esto significa que los otros hilos Python pueden ejecutar
        bytecode mientras este fantasma duerme. Si los 3 fantasmas
        duermen el 99% del tiempo, el GIL nunca es un cuello de botella.
        """
        while not self._stop_event.is_set() and not self._estado.es_game_over():

            # ── GATE DE PAUSA ──────────────────────────────────────────
            # permiso_correr es un threading.Event que el hilo principal
            # controla. Cuando está clear() (pausado), wait() bloquea
            # este hilo sin consumir CPU. Cuando set() (reanudado),
            # todos los hilos en wait() se desbloquean simultáneamente.
            # Es el equivalente a un semáforo verde/rojo compartido.
            self._estado.permiso_correr.wait()

            # Re-verificar flags después del wait: pueden haber cambiado
            # mientras esperábamos el permiso de correr.
            if self._stop_event.is_set() or self._estado.es_game_over():
                break

            self._calcular_movimiento()
            self._verificar_colision()

            # El Director puede haber cambiado _velocidad entre frames.
            # _get_velocidad() lee el valor actual bajo lock.
            time.sleep(self._get_velocidad())

    # ── Lógica de movimiento (privada, solo corre en este hilo) ──────

    def _calcular_movimiento(self):
        with self._lock_pos:
            col, fila = self._col, self._fila

        dcol, dfila = self._dir
        opuesto = (-dcol, -dfila)

        # Recopilar direcciones válidas (sin retroceder, sin paredes)
        validas = [
            d for d in DIRS_LISTA
            if d != opuesto and
               not self.mapa.es_pared(col + d[0], fila + d[1])
        ]

        # Si el fantasma está encerrado, el único escape es retroceder
        if not validas:
            if not self.mapa.es_pared(col + opuesto[0], fila + opuesto[1]):
                validas = [opuesto]
            else:
                return  # sin salida (no debería ocurrir con un mapa válido)

        # Preferir continuar recto si es posible (comportamiento más natural)
        if self._dir in validas and random.random() < 0.6:
            nueva = self._dir
        else:
            nueva = random.choice(validas)

        self._dir = nueva

        with self._lock_pos:
            self._col = col + nueva[0]
            self._fila = fila + nueva[1]

    def _verificar_colision(self):
        """
        Compara la posición del fantasma con la de Pacman.
        Ambas lecturas ocurren bajo sus respectivos locks.

        ORDEN DE LOCKS — regla antiinterbloqueo:
        Siempre adquirimos primero el lock del fantasma, luego
        el de Pacman. Si invirtiéramos el orden en algún lugar,
        dos hilos podrían esperarse mutuamente (deadlock).
        Aquí no hay peligro porque Pacman NUNCA adquiere el lock
        de un fantasma; la jerarquía es siempre fantasma → pacman.
        """
        with self._lock_pos:
            mi_col, mi_fila = self._col, self._fila

        # pos_tile() de Pacman adquiere su propio _lock_pos internamente
        pac_col, pac_fila = self._pacman.pos_tile()

        if mi_col == pac_col and mi_fila == pac_fila:
            self._estado.perder_vida()

    # ── Render — llamado SOLO desde el hilo principal ─────────────────

    def dibujar(self, surface):
        """
        Lee la posición bajo lock y dibuja.
        Este método lo llama el hilo principal, no run().
        """
        cx, cy = self.pos_px()
        r = self.RADIO

        # Cuerpo del fantasma (media circunferencia + rectángulo)
        cuerpo = pygame.Rect(cx - r, cy - r, r * 2, r * 2)
        pygame.draw.circle(surface, self.color, (cx, cy - r // 4), r)
        pygame.draw.rect(surface, self.color, (cx - r, cy - r // 4, r * 2, r + r // 4))

        # Parte inferior ondulada (3 "patas")
        base_y = cy + r + r // 4
        ancho_pata = (r * 2) // 3
        for i in range(3):
            x_pata = cx - r + i * ancho_pata
            puntos = [
                (x_pata, cy + r // 4),
                (x_pata + ancho_pata // 2, base_y),
                (x_pata + ancho_pata, cy + r // 4),
            ]
            pygame.draw.polygon(surface, self.color, puntos)

        # Ojos
        ojo_offset = r // 2
        for ox in (-ojo_offset // 2, ojo_offset // 2):
            pygame.draw.circle(surface, (255, 255, 255), (cx + ox, cy - r // 3), 4)
            pygame.draw.circle(surface, (0, 0, 200),     (cx + ox, cy - r // 3), 2)
