import threading
import math
import pygame

from config import TILE_SIZE, PACMAN_SPEED, YELLOW, BLACK, COLS, ROWS
from core.mapa import Mapa


class Direccion:
    NINGUNA   = ( 0,  0)
    ARRIBA    = ( 0, -1)
    ABAJO     = ( 0,  1)
    IZQUIERDA = (-1,  0)
    DERECHA   = ( 1,  0)


# Posición de spawn
SPAWN_X = TILE_SIZE * 10 + TILE_SIZE // 2
SPAWN_Y = TILE_SIZE * 16 + TILE_SIZE // 2


class Pacman:
    """
    Vive completamente en el hilo principal.

    ¿Por qué su posición (x, y) necesita un Lock si solo el hilo
    principal la escribe?

    RESPUESTA: porque los hilos de los fantasmas la LEEN para
    detectar colisiones. La regla es:
        "Si más de un hilo accede a un recurso y al menos uno
         escribe, todos los accesos necesitan coordinación."

    Sin el lock, un fantasma podría leer `x` actualizado e `y` sin
    actualizar (a mitad de un movimiento diagonal), calculando una
    posición que Pacman nunca ocupó realmente.
    """

    RADIO = TILE_SIZE // 2 - 2

    def __init__(self, mapa: Mapa, estado):
        self.mapa   = mapa
        self.estado = estado

        # Coordenadas en píxeles — recurso compartido con hilos fantasma
        self._lock_pos = threading.Lock()
        self._x = SPAWN_X
        self._y = SPAWN_Y

        self.dir_actual    = Direccion.NINGUNA
        self.dir_pendiente = Direccion.NINGUNA
        self._angulo_boca  = 0
        self._abriendo     = True

    # ── Posición thread-safe ──────────────────────────────────────────

    def pos_tile(self):
        """Lee (col, fila) de forma atómica. Llamado desde hilos fantasma."""
        with self._lock_pos:
            return self._x // TILE_SIZE, self._y // TILE_SIZE

    @property
    def x(self):
        with self._lock_pos:
            return self._x

    @property
    def y(self):
        with self._lock_pos:
            return self._y

    def resetear(self):
        """Vuelve a spawn. Llamado desde el hilo principal."""
        with self._lock_pos:
            self._x = SPAWN_X
            self._y = SPAWN_Y
        self.dir_actual    = Direccion.NINGUNA
        self.dir_pendiente = Direccion.NINGUNA

    # ── Input ─────────────────────────────────────────────────────────

    def pedir_direccion(self, dir_nueva):
        self.dir_pendiente = dir_nueva

    # ── Lógica (hilo principal) ───────────────────────────────────────

    def actualizar(self):
        if self._puede_moverse(self.dir_pendiente):
            self.dir_actual = self.dir_pendiente

        if self._puede_moverse(self.dir_actual):
            dx, dy = self.dir_actual
            # Calculamos la nueva posición FUERA del lock (solo usa
            # valores locales), luego la escribimos DENTRO del lock
            # de forma atómica para que ningún fantasma lea un estado
            # parcialmente actualizado (x nuevo + y viejo).
            with self._lock_pos:
                nuevo_x = (self._x + dx * PACMAN_SPEED) % (COLS * TILE_SIZE)
                nuevo_y =  self._y + dy * PACMAN_SPEED
                self._x = nuevo_x
                self._y = nuevo_y

            self._consumir_pellet()

        self._animar_boca()

    def _puede_moverse(self, direccion):
        if direccion == Direccion.NINGUNA:
            return False
        dx, dy = direccion
        r = self.RADIO
        with self._lock_pos:
            cx, cy = self._x, self._y
        puntos = [
            (cx + dx * PACMAN_SPEED + r * dx - r * abs(dy) + 1,
             cy + dy * PACMAN_SPEED + r * dy - r * abs(dx) + 1),
            (cx + dx * PACMAN_SPEED + r * dx + r * abs(dy) - 1,
             cy + dy * PACMAN_SPEED + r * dy + r * abs(dx) - 1),
        ]
        return all(
            not self.mapa.es_pared(px // TILE_SIZE, py // TILE_SIZE)
            for px, py in puntos
        )

    def _consumir_pellet(self):
        from config import PELLET, POWER
        with self._lock_pos:
            col  = self._x // TILE_SIZE
            fila = self._y // TILE_SIZE
        tipo = self.mapa.consumir(col, fila)
        if tipo == PELLET:
            self.estado.sumar_puntaje(10)
        elif tipo == POWER:
            self.estado.sumar_puntaje(50)

    def _animar_boca(self):
        if self.dir_actual == Direccion.NINGUNA:
            return
        if self._abriendo:
            self._angulo_boca = min(self._angulo_boca + 4, 45)
            if self._angulo_boca >= 45:
                self._abriendo = False
        else:
            self._angulo_boca = max(self._angulo_boca - 4, 0)
            if self._angulo_boca <= 0:
                self._abriendo = True

    # ── Render (hilo principal) ───────────────────────────────────────

    def dibujar(self, surface):
        with self._lock_pos:
            cx, cy = self._x, self._y
        r      = self.RADIO
        angulo = self._angulo_boca
        rotaciones = {
            Direccion.DERECHA:    0,
            Direccion.IZQUIERDA: 180,
            Direccion.ARRIBA:    90,
            Direccion.ABAJO:     270,
            Direccion.NINGUNA:   0,
        }
        rot = rotaciones.get(self.dir_actual, 0)
        pygame.draw.circle(surface, YELLOW, (cx, cy), r)
        if angulo > 0:
            a1 = math.radians(rot + angulo)
            a2 = math.radians(rot - angulo)
            p1 = (cx + (r + 1) * math.cos(a1), cy - (r + 1) * math.sin(a1))
            p2 = (cx + (r + 1) * math.cos(a2), cy - (r + 1) * math.sin(a2))
            pygame.draw.polygon(surface, BLACK, [(cx, cy), p1, p2])
