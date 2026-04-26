# Pacman Concurrente

Clon educativo de Pacman en Python con énfasis en **programación concurrente con hilos**. El proyecto implementa enemigos (fantasmas) que se ejecutan en hilos separados, sincronización thread-safe, y un sistema de dificultad dinámico que aumenta según el puntaje.

## Características

- **3 fantasmas concurrentes** (Blinky, Pinky, Inky) ejecutándose en hilos separados
- **Director de dificultad**: ajusta automáticamente la velocidad de enemigos según el puntaje (5 niveles)
- **Sistema de vidas**: empieza con 3 vidas
- **Sincronización thread-safe**: protección con locks y eventos para comunicación entre hilos
- **Pausa/reanudación**: pausar el juego sin interrumpir hilos
- **Pantalla de Game Over**: muestra puntaje final

## Requisitos

- Python 3.8+
- pygame 2.6.1

## Instalación

### 1. Clonar o descargar el proyecto

```bash
cd juego_1
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Ejecutar el juego

```bash
python main.py
```

## Controles

| Tecla | Acción |
|-------|--------|
| **↑** / **W** | Mover arriba |
| **↓** / **S** | Mover abajo |
| **←** / **A** | Mover izquierda |
| **→** / **D** | Mover derecha |
| **P** | Pausar/Reanudar |
| **ESC** | Salir del juego |

## Estructura del Proyecto

```
juego_1/
├── main.py                 # Punto de entrada y loop principal
├── config.py               # Constantes (tamaño pantalla, colores, velocidades)
├── requirements.txt        # Dependencias del proyecto
├── core/
│   ├── mapa.py             # Lógica del mapa, gestión de pellets
│   └── estado_juego.py     # Estado global (puntaje, vidas, pausa, game-over)
├── entidades/
│   ├── pacman.py           # Lógica de Pacman (movimiento, colisiones)
│   └── fantasma.py         # Lógica de fantasmas (IA, threading)
├── concurrencia/
│   └── director.py         # Hilo supervisor de dificultad
└── render/
    └── renderer.py         # Renderizado de gráficos (Pygame)
```

## Conceptos Educativos

### Threads y Sincronización

- **Fantasmas en hilos**: Cada fantasma corre en su propio `threading.Thread`
- **Estado compartido thread-safe**: 
  - `Lock`: protege variables escalar (velocidad, puntaje)
  - `Event`: señales binarias (pausa, game-over, golpe)
- **Director concurrente**: Hilo supervisor que monitorea el puntaje y ajusta dificultad en tiempo real
- **Sleep interrumpible**: `Event.wait(timeout)` en lugar de `time.sleep()` para shutdown limpio

### Niveles de Dificultad

| Umbral de Puntaje | Multiplicador | Etiqueta |
|-------------------|---------------|----------|
| 0 | 1.00 (base) | INICIO |
| 100 | 0.80 | NIVEL 1 + |
| 250 | 0.62 | NIVEL 2 ++ |
| 500 | 0.45 | NIVEL 3 +++ |
| 800+ | 0.30 | MAXIMO !!! |

Multiplicador < 1.0 significa que los fantasmas duermen menos → se mueven más rápido.

## Solución de Problemas

### `AttributeError: module 'pygame' has no attribute 'Clock'`

Esto ocurre con pygame 2.6.1 en Python 3.13. La solución es usar `pygame.time.Clock()` en lugar de `pygame.Clock()`.

**Estado**: Ya corregido en el código.

### Ventana no se abre

- Verifica que pygame esté instalado: `pip list | grep pygame`
- En sistemas Linux sin X11 (WSL, SSH): configura `export SDL_VIDEODRIVER=dummy` o usa un display remoto

### Los fantasmas se mueven muy rápido/lento

Ajusta `velocidad` en la creación de fantasmas en `main.py:13-21` o modifica los umbrales en `concurrencia/director.py:70-76`.

## Desarrollo

### Ejecutar tests (si existen)

```bash
python -m pytest
```

### Ver logs de debug

Los hilos escriben a stdout. Abre la consola para ver mensajes de sincronización.

## Autor

Desarrollado como proyecto educativo para la asignatura de Programación Distribuida y Concurrente.

## Licencia

MIT
