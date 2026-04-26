import threading
from config import WALL, PELLET, EMPTY, POWER, TILE_SIZE, COLS, ROWS

# 1=pared, 2=pellet, 3=power pellet, 0=vacío
_LAYOUT = [
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    [1,2,2,2,2,2,2,2,2,2,1,2,2,2,2,2,2,2,2,2,1],
    [1,3,1,1,2,1,1,1,2,1,1,1,2,1,1,1,2,1,1,3,1],
    [1,2,1,1,2,1,1,1,2,1,1,1,2,1,1,1,2,1,1,2,1],
    [1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,1],
    [1,2,1,1,2,1,2,1,1,1,1,1,1,1,2,1,2,1,1,2,1],
    [1,2,2,2,2,1,2,2,2,2,1,2,2,2,2,1,2,2,2,2,1],
    [1,1,1,1,2,1,1,1,0,0,1,0,0,1,1,1,2,1,1,1,1],
    [1,1,1,1,2,1,1,0,0,0,0,0,0,0,1,1,2,1,1,1,1],
    [1,1,1,1,2,1,1,0,0,1,1,1,0,0,1,1,2,1,1,1,1],
    [1,1,1,1,2,0,0,0,0,1,0,1,0,0,0,0,2,1,1,1,1],
    [1,1,1,1,2,1,1,0,0,1,1,1,0,0,1,1,2,1,1,1,1],
    [1,1,1,1,2,1,1,0,0,0,0,0,0,0,1,1,2,1,1,1,1],
    [1,1,1,1,2,1,1,0,0,1,1,1,0,0,1,1,2,1,1,1,1],
    [1,2,2,2,2,2,2,2,2,2,1,2,2,2,2,2,2,2,2,2,1],
    [1,2,1,1,2,1,1,1,2,1,1,1,2,1,1,1,2,1,1,2,1],
    [1,3,2,1,2,2,2,2,2,2,0,2,2,2,2,2,2,1,2,3,1],
    [1,1,2,1,2,1,2,1,1,1,1,1,1,1,2,1,2,1,2,1,1],
    [1,2,2,2,2,1,2,2,2,2,1,2,2,2,2,1,2,2,2,2,1],
    [1,2,1,1,1,1,1,1,2,1,1,1,2,1,1,1,1,1,1,2,1],
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
]


class Mapa:
    def __init__(self):
        # Copia profunda para que el layout original no mute
        self._grid = [row[:] for row in _LAYOUT]
        self._lock = threading.Lock()
        self.pellets_totales = self._contar_pellets()

    def _contar_pellets(self):
        return sum(1 for row in self._grid for c in row if c in (PELLET, POWER))

    def es_pared(self, col, fila):
        if 0 <= fila < ROWS and 0 <= col < COLS:
            return self._grid[fila][col] == WALL
        return True  # fuera de límites = pared

    def consumir(self, col, fila):
        """Retorna el tipo de celda consumida (PELLET/POWER) o EMPTY."""
        with self._lock:
            tipo = self._grid[fila][col]
            if tipo in (PELLET, POWER):
                self._grid[fila][col] = EMPTY
            return tipo

    def get_celda(self, col, fila):
        with self._lock:
            return self._grid[fila][col]

    def snapshot(self):
        """Copia thread-safe para el renderer."""
        with self._lock:
            return [row[:] for row in self._grid]

    # Convierte posición en píxeles al tile correspondiente
    @staticmethod
    def px_a_tile(px):
        return px // TILE_SIZE

    @staticmethod
    def tile_a_px(tile):
        return tile * TILE_SIZE
