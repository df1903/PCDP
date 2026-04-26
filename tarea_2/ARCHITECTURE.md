# Arquitectura: Pacman Concurrente

Documentación de la arquitectura y decisiones de diseño del proyecto.

## Diagrama de Flujo General

```
┌─────────────────────────────────────────────────────────────┐
│                      HILO PRINCIPAL                          │
│                     (pygame loop)                            │
│                                                               │
│  while corriendo:                                            │
│    1. Procesar eventos (teclado, ventana)                   │
│    2. Leer señales de hilos secundarios (Events)            │
│    3. Actualizar lógica (Pacman)                            │
│    4. Renderizar frame                                       │
│    5. Esperar al tick de FPS (clock.tick)                   │
└─────────────────────────────────────────────────────────────┘
         ↑                          ↑                     ↑
         │                          │                     │
    ┌────┴────┐           ┌─────────┴────────┐    ┌──────┴──────┐
    │ FANTASMA│           │ FANTASMA         │    │ FANTASMA    │
    │ (Blinky)│           │ (Pinky)          │    │ (Inky)      │
    │ Thread 1│           │ Thread 2         │    │ Thread 3    │
    └────┬────┘           └─────────┬────────┘    └──────┬──────┘
         │                          │                     │
         └──────────────┬───────────┴─────────────────────┘
                        │
              ┌─────────▼──────────┐
              │  DIRECTOR          │
              │  (Thread 4)        │
              │ Ajusta dificultad  │
              └────────────────────┘
```

## Módulos Principales

### 1. `main.py` — Punto de Entrada

**Responsabilidades:**
- Inicializar pygame y la ventana
- Crear instancias de todas las entidades
- Ejecutar el loop principal (pygame event loop)
- Gestionar el ciclo de vida del juego

**Flujo:**
```python
main():
  ├─ pygame.init()
  ├─ Crear mapa, estado, Pacman
  ├─ Crear 3 fantasmas
  ├─ Crear Director
  ├─ Iniciar todos los hilos (fantasmas, director)
  ├─ Loop principal (60 FPS):
  │  ├─ Procesar eventos
  │  ├─ Leer señales de hilos (Events)
  │  ├─ Actualizar Pacman
  │  └─ Renderizar frame
  └─ Shutdown limpio: detener hilos, joins, pygame.quit()
```

**Thread-safety:** No accede a datos compartidos sin protección.

---

### 2. `config.py` — Constantes Globales

```python
TILE_SIZE = 32        # Tamaño de cada celda en píxeles
COLS = 21, ROWS = 21  # Dimensiones del mapa
SCREEN_W/H            # Dimensiones de la ventana
FPS = 60              # Frames por segundo objetivo
PACMAN_SPEED = 4      # Píxeles por frame
COLORES               # Paleta (BLUE, RED, PINK, CYAN, etc.)
CELDA_*               # Tipos de celda (WALL, PELLET, EMPTY, POWER)
```

**Cómo usar:**
```python
from config import SCREEN_W, SCREEN_H, FPS
# Cambiar aquí para ajustar velocidades, tamaños, etc.
```

---

### 3. `core/mapa.py` — Lógica del Mapa

**Clase: `Mapa`**

```python
class Mapa:
    grid: list[list[int]]  # 21x21, valores: WALL, PELLET, EMPTY, POWER
    
    def snapshot() -> list[list[int]]
        """Retorna copia del grid (thread-safe para render)"""
    
    def comer_pellet(x, y) -> int
        """Come pellet en (x,y), retorna puntaje (0 o 10)"""
```

**Características:**
- Grid es de solo lectura desde hilos; escritura sincronizada con locks
- `snapshot()` devuelve una copia para evitar race conditions
- Pellets y power-ups se generan al inicio

**Thread-safety:** Usa `Lock` internamente para proteger mutaciones.

---

### 4. `core/estado_juego.py` — Estado Global

**Clase: `EstadoJuego`**

```python
class EstadoJuego:
    puntaje: int          # Lock protegido
    vidas: int            # Lock protegido
    nivel: int            # Lock protegido
    
    # Sincronización inter-hilos
    pacman_golpeado: Event    # Se activa cuando fantasma toca Pacman
    pause_event: Event        # Se activa en pausa
    stop_event: Event         # Se activa en shutdown
    
    def incrementar_puntaje(puntos) -> None
    def restar_vidas() -> None
    def pausar() / reanudar() -> None
    def es_game_over() -> bool
```

**Responsabilidades:**
- Almacenar estado inmutable (puntaje, vidas, nivel)
- Señalizar eventos entre hilos (golpes, pausa, shutdown)
- Proteger acceso concurrente con locks

**Patrón de comunicación:**
```python
# Fantasma detecta colisión
if colisiona_con_pacman():
    estado.pacman_golpeado.set()      # Señal
    
# Main thread (lo ve en siguiente frame)
if estado.pacman_golpeado.is_set():
    pacman.resetear()
    estado.pacman_golpeado.clear()
```

---

### 5. `entidades/pacman.py` — Lógica de Pacman

**Clase: `Pacman`**

```python
class Pacman:
    x, y: float           # Posición en píxeles
    direccion_actual: Direccion     # UP, DOWN, LEFT, RIGHT
    direccion_solicitada: Direccion # Input del jugador
    
    def pedir_direccion(d: Direccion) -> None
        """Llamada desde el loop principal al detectar teclado"""
    
    def actualizar() -> None
        """Lógica de movimiento (solo en hilo principal)"""
    
    def dibujar(surface) -> None
        """Renderizar (solo en hilo principal)"""
    
    def resetear() -> None
        """Volver a posición inicial (tras ser golpeado)"""
```

**Movimiento:**
1. Input del jugador: teclado → `pedir_direccion()`
2. Cada frame: `actualizar()` intenta moverse
3. Si hay colisión de pared → no se mueve
4. Verifica si hay pellet en nueva posición → come pellet

**Enum: `Direccion`**
```python
class Direccion(Enum):
    ARRIBA, ABAJO, IZQUIERDA, DERECHA
```

**Thread-safety:** 
- Accede a `mapa.grid` (thread-safe, con locks internos)
- Accede a `estado.puntaje` (protegido con lock)
- Nunca modifica desde hilos secundarios

---

### 6. `entidades/fantasma.py` — Lógica de Fantasmas

**Clase: `Fantasma(threading.Thread)`**

```python
class Fantasma(threading.Thread):
    nombre: str           # "Blinky", "Pinky", "Inky"
    x, y: float           # Posición
    velocidad: float      # Píxeles por iteración (ajustada por Director)
    vel_base: float       # Velocidad base (inmutable)
    color: tuple(r, g, b)
    
    # Synchronization
    _lock_vel: Lock       # Protege acceso a velocidad
    _stop_event: Event    # Señal de shutdown
    
    def run() -> None
        """Cuerpo del hilo: loop infinito de movimiento"""
    
    def set_velocidad(v: float) -> None
        """API thread-safe para cambiar velocidad (llamada por Director)"""
    
    def detener() -> None
        """Señaliza para que el hilo salga"""
    
    def dibujar(surface) -> None
        """Renderizar círculo coloreado"""
```

**Algoritmo de Movimiento:**
```
while not parado:
    # 1. IA simple: caza a Pacman
    siguiente_pos = calcular_siguiente_pos(pos_actual, pacman_pos)
    
    # 2. Dormir según velocidad
    #    vel=0.28 → dormir ~100ms → mueve ~1px cada 100ms
    #    vel=0.10 → dormir ~300ms → mueve ~1px cada 300ms
    sleep(1 / velocidad)
    
    # 3. Verificar detención o pausa
    if _stop_event.is_set() or estado.pausado:
        return/wait
    
    # 4. Detección de colisión
    if colisiona(siguiente_pos, pacman):
        estado.pacman_golpeado.set()
        return
    
    # 5. Actualizar posición
    x, y = siguiente_pos
```

**Thread-safety:**
- `_lock_vel`: protege `velocidad` contra carrera de datos con Director
- `_stop_event`: shutdown seguro sin busy-wait
- `estado.pause_event`: pausa sincronizada

---

### 7. `concurrencia/director.py` — Supervisor de Dificultad

**Clase: `DirectorJuego(threading.Thread)`**

```python
class DirectorJuego(threading.Thread):
    def run() -> None:
        """Loop: monitorea puntaje, ajusta dificultad"""
        while not parado:
            puntaje = estado.puntaje     # Lectura thread-safe (Lock interno)
            nuevo_nivel = _nivel_para(puntaje)
            
            if nuevo_nivel != nivel_actual:
                # Actualizar velocidad de todos los fantasmas
                for fantasma in fantasmas:
                    fantasma.set_velocidad(vel_base * multiplicador)
                estado.set_nivel(nuevo_nivel)
            
            # Sleep interrumpible
            _stop_event.wait(timeout=0.4)
```

**Tabla de Niveles:**
| Puntaje | Multiplicador | Efecto |
|---------|---------------|--------|
| 0       | 1.00          | Velocidad normal |
| 100     | 0.80          | 20% más rápido |
| 250     | 0.62          | 38% más rápido |
| 500     | 0.45          | 55% más rápido |
| 800+    | 0.30          | 70% más rápido (máximo) |

**Patrón: Sleep Interrumpible**
```python
# ❌ MAL: Si detener() se llama, espera hasta 0.4s
time.sleep(0.4)

# ✅ BIEN: Si detener() se llama, wait() retorna en ~0ms
_stop_event.wait(timeout=0.4)
```

---

### 8. `render/renderer.py` — Renderización

**Clase: `Renderer`**

```python
class Renderer:
    surface: pygame.Surface  # Ventana
    
    def dibujar_frame(grid, pacman, fantasmas, puntaje, vidas) -> None
        """Renderiza un frame completo"""
    
    def _dibujar_mapa(grid) -> None
        """Dibuja muros, pellets, power-ups"""
    
    def _dibujar_hud(puntaje, vidas, nivel) -> None
        """Dibuja HUD (score, vidas, nivel)"""
```

**Regla crítica: SOLO HILO PRINCIPAL**
- ⚠️ pygame **NO es thread-safe**
- SDL (base de pygame) usa mutexes globales no protegidos
- Llamar desde otro hilo → crash o memory corruption
- **Solución:** Pasar datos por snapshot (copia), renderizar en main

---

## Sincronización Inter-Hilos

### Patrón 1: Lock para Variables Escalares

```python
# En EstadoJuego
class EstadoJuego:
    def __init__(self):
        self._puntaje = 0
        self._lock_puntaje = threading.Lock()
    
    @property
    def puntaje(self):
        with self._lock_puntaje:
            return self._puntaje
    
    @puntaje.setter
    def puntaje(self, valor):
        with self._lock_puntaje:
            self._puntaje = valor

# Uso:
# Varios hilos pueden leer/escribir sin race conditions
estado.puntaje += 10  # Atomático
```

### Patrón 2: Event para Señales Binarias

```python
# En estado_juego.py
pacman_golpeado = threading.Event()

# Hilo de fantasma:
if colisiona_con_pacman():
    pacman_golpeado.set()  # Señal

# Hilo principal:
if pacman_golpeado.is_set():
    pacman.resetear()
    pacman_golpeado.clear()
```

### Patrón 3: Snapshot para Estructuras Complejas

```python
# En mapa.py
def snapshot(self) -> list[list[int]]:
    with self._lock_grid:
        return [fila[:] for fila in self.grid]  # Copia profunda

# Uso en render:
grid_snap = mapa.snapshot()      # Copia segura
renderer.dibujar_frame(grid_snap)  # Sin locks
```

---

## Ciclo de Vida del Programa

### Arranque

```
main()
  ├─ pygame.init()
  ├─ Crear entidades
  ├─ Iniciar hilos:
  │  ├─ fantasma[0].start()  → Blinky comienza run()
  │  ├─ fantasma[1].start()  → Pinky comienza run()
  │  ├─ fantasma[2].start()  → Inky comienza run()
  │  └─ director.start()     → Director comienza run()
  └─ Loop principal (60 FPS)
```

### Durante el Juego

```
Hilo Principal (60 FPS):          Hilos Secundarios:
├─ Leer eventos teclado           ├─ Fantasma 1 (loop infinito)
├─ Actualizar Pacman              ├─ Fantasma 2 (loop infinito)
├─ Renderizar                     ├─ Fantasma 3 (loop infinito)
├─ Dormir 16.67ms                 └─ Director (monitorea puntaje)
└─ Siguiente frame...
```

### Shutdown

```
Usuario presiona ESC o Game Over:
  ├─ main(): corriendo = False
  ├─ director.detener()     → Activa _stop_event
  ├─ fantasma[i].detener()  → Activa _stop_event en cada una
  ├─ director.join(timeout=1.0)  → Espera a que termine
  ├─ fantasma[i].join(timeout=1.0)
  └─ pygame.quit(), sys.exit()
```

---

## Decisiones de Diseño

### 1. ¿Por qué hilos (threading) y no procesos?

- **Comparte memoria**: más fácil de sincronizar
- **Menos overhead**: más rápido para IA simple
- **GIL de Python**: OK porque hilos gastan tiempo en I/O (sleep)

### 2. ¿Por qué Evento para pausa en lugar de Lock?

```python
# ❌ Con Lock: esperaría en busy-loop
while not pausa:
    calcular()  # CPU al 100%

# ✅ Con Event: sleep sin CPU
pause_event.wait()  # CPU al 0%
```

### 3. ¿Por qué snapshot del mapa?

- Evita que el hilo de render sea bloqueado por updates del mapa
- Race condition: render lee grid mientras fantasma modifica
- Solución: pasar copia, no referencia

### 4. ¿Por qué Director es un hilo?

- Monitorea puntaje continuamente
- Ajusta dificultad sin bloquear el loop principal
- Educativo: ejemplo de supervisor concurrente

---

## Extensiones Posibles

1. **Inteligencia artificial mejorada**
   - Algoritmo A* en lugar de búsqueda simple
   - Comportamientos diferentes por fantasma

2. **Multiplayer**
   - Red con sockets (threading + socket server)
   - Sincronización de estado

3. **Persistencia**
   - Guardar/cargar partidas (JSON)
   - Ranking de puntajes

4. **Más características**
   - Power-ups (invulnerabilidad temporal)
   - Múltiples niveles de mapa
   - Animaciones suavizadas

---

## Referencias

- Python `threading`: https://docs.python.org/3/library/threading.html
- Pygame: https://www.pygame.org/docs/
- Thread-safe patterns: https://realpython.com/intro-to-python-threading/

