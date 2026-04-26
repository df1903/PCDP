import pygame
from config import (TILE_SIZE, SCREEN_W, SCREEN_H, ROWS, COLS,
                    BLACK, BLUE, WHITE, YELLOW, RED, ORANGE,
                    WALL, PELLET, POWER, EMPTY)
from concurrencia.director import DirectorJuego

_OVERLAY = (0, 0, 0, 180)  # negro semitransparente para el game-over


class Renderer:
    """
    REGLA ABSOLUTA: todos los métodos de esta clase deben ser
    llamados EXCLUSIVAMENTE desde el hilo principal de Pygame.

    Pygame no es thread-safe: sus operaciones de dibujo usan
    estructuras internas (SDL surface locks, display lists) que
    no están protegidas con mutexes. Llamarlas desde otro hilo
    produce corrupción de memoria o crashes silenciosos.
    """

    PELLET_RADIO = 3
    POWER_RADIO  = 7

    def __init__(self, surface):
        self.surface = surface
        self.font       = pygame.font.SysFont("monospace", 22, bold=True)
        self.font_big   = pygame.font.SysFont("monospace", 48, bold=True)
        self.font_small = pygame.font.SysFont("monospace", 18)

    def dibujar_frame(self, grid_snapshot, pacman, fantasmas,
                      puntaje, vidas, nivel=0, pausado=False):
        self.surface.fill(BLACK)
        self._dibujar_mapa(grid_snapshot)
        for f in fantasmas:
            f.dibujar(self.surface)
        pacman.dibujar(self.surface)
        self._dibujar_hud(puntaje, vidas, nivel)
        if pausado:
            self._dibujar_pausa()
        pygame.display.flip()

    def _dibujar_mapa(self, grid):
        for fila in range(ROWS):
            for col in range(COLS):
                x = col * TILE_SIZE
                y = fila * TILE_SIZE
                celda = grid[fila][col]
                if celda == WALL:
                    pygame.draw.rect(self.surface, BLUE,
                                     (x, y, TILE_SIZE, TILE_SIZE))
                    # Borde interior más claro para efecto 3D
                    pygame.draw.rect(self.surface, (0, 0, 180),
                                     (x+2, y+2, TILE_SIZE-4, TILE_SIZE-4))
                elif celda == PELLET:
                    cx = x + TILE_SIZE // 2
                    cy = y + TILE_SIZE // 2
                    pygame.draw.circle(self.surface, WHITE,
                                       (cx, cy), self.PELLET_RADIO)
                elif celda == POWER:
                    cx = x + TILE_SIZE // 2
                    cy = y + TILE_SIZE // 2
                    pygame.draw.circle(self.surface, WHITE,
                                       (cx, cy), self.POWER_RADIO)

    def dibujar_game_over(self, puntaje):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill(_OVERLAY)
        self.surface.blit(overlay, (0, 0))

        txt1 = self.font_big.render("GAME OVER", True, RED)
        txt2 = self.font.render(f"Puntaje final: {puntaje}", True, WHITE)
        txt3 = self.font_small.render("ESC para salir", True, (180, 180, 180))

        self.surface.blit(txt1, txt1.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 - 50)))
        self.surface.blit(txt2, txt2.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 10)))
        self.surface.blit(txt3, txt3.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 50)))
        pygame.display.flip()

    def _dibujar_pausa(self):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill(_OVERLAY)
        self.surface.blit(overlay, (0, 0))
        txt = self.font_big.render("PAUSADO", True, YELLOW)
        sub = self.font_small.render("Pulsa P para continuar", True, WHITE)
        self.surface.blit(txt, txt.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 - 30)))
        self.surface.blit(sub, sub.get_rect(center=(SCREEN_W // 2, SCREEN_H // 2 + 30)))

    def _dibujar_hud(self, puntaje, vidas, nivel=0):
        y_hud = ROWS * TILE_SIZE + 10
        txt_puntaje = self.font.render(f"SCORE: {puntaje}", True, WHITE)
        self.surface.blit(txt_puntaje, (10, y_hud))

        etiqueta = DirectorJuego.etiqueta_nivel(nivel)
        if etiqueta:
            color_nivel = ORANGE if nivel > 0 else WHITE
            txt_nivel = self.font_small.render(etiqueta, True, color_nivel)
            self.surface.blit(txt_nivel, txt_nivel.get_rect(
                center=(SCREEN_W // 2, y_hud + 12)))

        for i in range(vidas):
            pygame.draw.circle(self.surface, YELLOW,
                               (SCREEN_W - 30 - i * 28, y_hud + 10), 10)
