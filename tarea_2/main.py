import sys
import pygame

from config import SCREEN_W, SCREEN_H, FPS, RED, PINK, CYAN
from core.mapa import Mapa
from core.estado_juego import EstadoJuego
from entidades.pacman import Pacman, Direccion
from entidades.fantasma import Fantasma
from concurrencia.director import DirectorJuego
from render.renderer import Renderer


def crear_fantasmas(mapa, pacman, estado) -> list[Fantasma]:
    return [
        Fantasma("Blinky", col=8,  fila=8,  color=RED,  mapa=mapa,
                 pacman=pacman, estado=estado, velocidad=0.28),
        Fantasma("Pinky",  col=12, fila=8,  color=PINK, mapa=mapa,
                 pacman=pacman, estado=estado, velocidad=0.32),
        Fantasma("Inky",   col=7,  fila=10, color=CYAN, mapa=mapa,
                 pacman=pacman, estado=estado, velocidad=0.35),
    ]


def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Pacman Concurrente — Fase 4: Director")

    clock    = pygame.time.Clock()
    mapa     = Mapa()
    estado   = EstadoJuego(vidas_iniciales=3)
    pacman   = Pacman(mapa, estado)
    renderer = Renderer(screen)

    fantasmas = crear_fantasmas(mapa, pacman, estado)
    director  = DirectorJuego(estado, fantasmas, intervalo=0.4)

    # Orden de inicio: primero fantasmas, luego Director.
    # El Director ya puede leer el puntaje desde el primer tick.
    for f in fantasmas:
        f.start()
    director.start()

    TECLAS = {
        pygame.K_UP:    Direccion.ARRIBA,
        pygame.K_DOWN:  Direccion.ABAJO,
        pygame.K_LEFT:  Direccion.IZQUIERDA,
        pygame.K_RIGHT: Direccion.DERECHA,
        pygame.K_w:     Direccion.ARRIBA,
        pygame.K_s:     Direccion.ABAJO,
        pygame.K_a:     Direccion.IZQUIERDA,
        pygame.K_d:     Direccion.DERECHA,
    }

    corriendo = True

    while corriendo:
        # ── 1. Eventos ────────────────────────────────────────────────
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                corriendo = False

            elif evento.type == pygame.KEYDOWN:
                if evento.key in TECLAS:
                    if not estado.esta_pausado():
                        pacman.pedir_direccion(TECLAS[evento.key])

                elif evento.key == pygame.K_p:
                    # Toggle de pausa: una sola tecla, estado decide
                    if estado.esta_pausado():
                        estado.reanudar()
                    else:
                        estado.pausar()

                elif evento.key == pygame.K_ESCAPE:
                    corriendo = False

        # ── 2. Señales de hilos secundarios ───────────────────────────
        if estado.pacman_golpeado.is_set():
            estado.pacman_golpeado.clear()
            pacman.resetear()

        if estado.es_game_over():
            corriendo = False
            continue

        # ── 3. Lógica (solo si no está pausado) ───────────────────────
        if not estado.esta_pausado():
            pacman.actualizar()

        # ── 4. Render ─────────────────────────────────────────────────
        grid_snap = mapa.snapshot()
        renderer.dibujar_frame(
            grid_snap, pacman, fantasmas,
            estado.puntaje, estado.vidas,
            nivel=estado.nivel,
            pausado=estado.esta_pausado(),
        )

        clock.tick(FPS)

    # ── Pantalla de game over ─────────────────────────────────────────
    if estado.es_game_over():
        renderer.dibujar_game_over(estado.puntaje)
        esperando = True
        while esperando:
            for ev in pygame.event.get():
                if ev.type in (pygame.QUIT, pygame.KEYDOWN):
                    esperando = False
            clock.tick(15)

    # ── Cierre ordenado de TODOS los hilos ────────────────────────────
    # 1. Señalizar a todos simultáneamente
    # 2. Si el juego estaba pausado, reanudar para que los hilos
    #    en wait() puedan avanzar y detectar el stop_event.
    estado.reanudar()
    director.detener()
    for f in fantasmas:
        f.detener()

    # 3. Esperar confirmación de muerte en orden determinista
    director.join(timeout=1.0)
    for f in fantasmas:
        f.join(timeout=1.0)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
