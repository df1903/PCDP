# Guía de Setup Paso a Paso

## Opción 1: Setup Rápido (Recomendado)

### Para Windows

```bash
# 1. Verificar que Python está instalado
python --version

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Ejecutar el juego
python main.py
```

### Para macOS/Linux

```bash
# 1. Verificar que Python está instalado
python3 --version

# 2. Instalar dependencias
pip3 install -r requirements.txt

# 3. Ejecutar el juego
python3 main.py
```

---

## Opción 2: Setup con Entorno Virtual (Recomendado para desarrollo)

### Windows

```bash
# 1. Crear entorno virtual
python -m venv venv

# 2. Activar entorno virtual
venv\Scripts\activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar el juego
python main.py

# Para desactivar más tarde
deactivate
```

### macOS/Linux

```bash
# 1. Crear entorno virtual
python3 -m venv venv

# 2. Activar entorno virtual
source venv/bin/activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar el juego
python3 main.py

# Para desactivar más tarde
deactivate
```

---

## Verificación de la Instalación

Después de instalar, verifica que todo funciona correctamente:

```bash
# Verificar que pygame está instalado
python -c "import pygame; print(f'pygame {pygame.version.ver} instalado correctamente')"

# Probar la importación de módulos locales
python -c "from core.mapa import Mapa; from entidades.pacman import Pacman; print('✓ Todos los módulos importan correctamente')"
```

---

## Solución de Problemas

### Problema: `ModuleNotFoundError: No module named 'pygame'`

**Solución:**
```bash
pip install pygame
```

### Problema: `python: command not found` (en macOS/Linux)

**Solución:** Usa `python3` en lugar de `python`:
```bash
python3 main.py
```

### Problema: Ventana no se abre o error gráfico

**Solución para Windows:**
- Asegúrate de tener habilitada la aceleración gráfica
- Intenta: `pip install --upgrade pygame`

**Solución para macOS:**
```bash
pip install pygame --upgrade
```

**Solución para Linux (WSL o sin display):**
```bash
# Usar driver dummy
export SDL_VIDEODRIVER=dummy
python main.py
```

### Problema: `pygame.Clock not found`

Este error fue corregido en la última versión del código. Si aún ocurre:
- Verifica que estés usando pygame 2.6.1: `pip show pygame`
- Usa `pygame.time.Clock()` en lugar de `pygame.Clock()`

---

## Ejecución Alternativa: Sin Instalar

Si prefieres no instalar dependencias globales:

```bash
# Instalar pygame solo para este proyecto (temporal)
pip install --user pygame

# Ejecutar
python main.py
```

---

## Verificación Final

Una vez que el juego se ejecute:

✅ **Deberías ver:**
- Ventana de 672x732 píxeles
- Mapa azul con pellets (puntos blancos)
- Un Pacman amarillo en el centro
- 3 fantasmas (rojo, rosa, cian)
- HUD con Score y vidas en la parte inferior

✅ **Funcionalidad básica:**
- Presiona flechas para mover Pacman
- Presiona P para pausar
- Presiona ESC para salir
- Al comer pellets, aumenta el puntaje
- Cuando el score sube, los fantasmas se aceleran

---

## Notas de Desarrollo

- **Python mínimo**: 3.8 (aunque 3.10+ recomendado)
- **Sistema operativo**: Windows, macOS, Linux
- **Dependencias adicionales**: Ninguna aparte de pygame
- **Tamaño de instalación**: ~150MB (la mayoría es pygame con binarios SDL)

