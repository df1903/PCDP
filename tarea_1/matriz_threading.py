"""
Multiplicación de matrices con hilos (threading) en Python.
Compara: versión secuencial, versión fila-columna (1x1) y versión bloque (2x2).
Mide tiempo y speed-up para 2, 4, 8 y 16 hilos concurrentes.
"""

import threading
import time
import random
import queue
import matplotlib
matplotlib.use("Agg")   # sin pantalla; quitar si quieres ventana interactiva
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

# ─────────────────────────────────────────────
# Generación de matrices aleatorias
# ─────────────────────────────────────────────

def generar_matriz(filas, cols, min_val=1, max_val=10):
    """Devuelve una matriz filas×cols con enteros aleatorios."""
    return [[random.randint(min_val, max_val) for _ in range(cols)]
            for _ in range(filas)]


# ─────────────────────────────────────────────
# 1. Versión SECUENCIAL (referencia)
# ─────────────────────────────────────────────

def multiplicar_secuencial(A, B):
    """Multiplicación clásica O(n³). Sirve de referencia para el speed-up."""
    n = len(A)
    C = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            C[i][j] = sum(A[i][k] * B[k][j] for k in range(n))
    return C


# ─────────────────────────────────────────────
# 2. Versión FILA-COLUMNA (1×1) con hilos
# ─────────────────────────────────────────────

def producto_punto(A, B, C, i, j, n):
    """Calcula UN elemento C[i][j] = fila i de A · columna j de B."""
    C[i][j] = sum(A[i][k] * B[k][j] for k in range(n))


def worker_1x1(tarea_queue, A, B, C, n):
    """Consumidor: saca pares (i,j) de la cola y calcula C[i][j]."""
    while True:
        try:
            i, j = tarea_queue.get_nowait()
        except queue.Empty:
            break
        producto_punto(A, B, C, i, j, n)
        tarea_queue.task_done()


def multiplicar_threading_1x1(A, B, num_hilos):
    """
    Lanza exactamente `num_hilos` hilos para calcular todos los elementos
    de C usando el enfoque fila×columna (un elemento por tarea).
    """
    n = len(A)
    C = [[0] * n for _ in range(n)]

    # Cargamos TODAS las tareas (i,j) en la cola
    tarea_queue = queue.Queue()
    for i in range(n):
        for j in range(n):
            tarea_queue.put((i, j))

    # Creamos exactamente num_hilos hilos
    hilos = []
    for _ in range(num_hilos):
        t = threading.Thread(target=worker_1x1, args=(tarea_queue, A, B, C, n))
        t.start()
        hilos.append(t)

    for t in hilos:
        t.join()

    return C


# ─────────────────────────────────────────────
# 3. Versión BLOQUE 2×2 con hilos
# ─────────────────────────────────────────────

def producto_bloque_2x2(A, B, C, i0, j0, n):
    """
    Calcula un bloque 2×2 de C a partir de la posición (i0, j0).
    Cada hilo procesa hasta 4 elementos en vez de 1.
    Si el bloque cae fuera del rango de la matriz, lo recorta.
    """
    for di in range(2):
        for dj in range(2):
            i = i0 + di
            j = j0 + dj
            if i < n and j < n:
                C[i][j] = sum(A[i][k] * B[k][j] for k in range(n))


def worker_2x2(tarea_queue, A, B, C, n):
    """Consumidor: saca posiciones de bloque (i0,j0) y calcula el bloque 2×2."""
    while True:
        try:
            i0, j0 = tarea_queue.get_nowait()
        except queue.Empty:
            break
        producto_bloque_2x2(A, B, C, i0, j0, n)
        tarea_queue.task_done()


def multiplicar_threading_2x2(A, B, num_hilos):
    """
    Igual que la versión 1×1 pero cada tarea cubre un bloque 2×2,
    reduciendo el número de tareas encoladas a ~n²/4.
    """
    n = len(A)
    C = [[0] * n for _ in range(n)]

    tarea_queue = queue.Queue()
    for i in range(0, n, 2):      # salto de 2 en filas
        for j in range(0, n, 2):  # salto de 2 en columnas
            tarea_queue.put((i, j))

    hilos = []
    for _ in range(num_hilos):
        t = threading.Thread(target=worker_2x2, args=(tarea_queue, A, B, C, n))
        t.start()
        hilos.append(t)

    for t in hilos:
        t.join()

    return C


# ─────────────────────────────────────────────
# 4. Utilidades de medición
# ─────────────────────────────────────────────

def medir_tiempo(func, *args, repeticiones=3):
    """Ejecuta func(*args) varias veces y devuelve el tiempo medio."""
    tiempos = []
    resultado = None
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        resultado = func(*args)
        tiempos.append(time.perf_counter() - t0)
    return sum(tiempos) / len(tiempos), resultado


def matrices_iguales(A, B, tolerancia=0):
    """Verifica que dos matrices tengan los mismos valores."""
    n = len(A)
    for i in range(n):
        for j in range(n):
            if abs(A[i][j] - B[i][j]) > tolerancia:
                return False
    return True


# ─────────────────────────────────────────────
# 5. Experimento principal
# ─────────────────────────────────────────────

def ejecutar_experimento(N=200, repeticiones=3):
    print(f"\n{'='*60}")
    print(f"  Multiplicacion de matrices {N}x{N} con threading")
    print(f"{'='*60}\n")

    random.seed(42)
    A = generar_matriz(N, N)
    B = generar_matriz(N, N)

    # ── Línea de base: versión secuencial ──────────────────────
    print("Midiendo versión secuencial (referencia)...")
    t_seq, C_seq = medir_tiempo(multiplicar_secuencial, A, B,
                                repeticiones=repeticiones)
    print(f"  Tiempo secuencial: {t_seq:.4f} s\n")

    # ── Configuraciones de hilos a probar ──────────────────────
    configs_hilos = [2, 4, 8, 16]

    resultados_1x1 = {}
    resultados_2x2 = {}

    # ── Versión 1×1 ────────────────────────────────────────────
    print("-" * 40)
    print("  VERSION FILA-COLUMNA (1x1)")
    print("-" * 40)
    print(f"{'Hilos':>6}  {'Tiempo (s)':>12}  {'Speed-up':>10}  {'Correcto':>8}")

    for nh in configs_hilos:
        t, C = medir_tiempo(multiplicar_threading_1x1, A, B, nh,
                            repeticiones=repeticiones)
        speedup = t_seq / t
        correcto = matrices_iguales(C, C_seq)
        resultados_1x1[nh] = {"tiempo": t, "speedup": speedup}
        marca = "OK" if correcto else "FAIL"
        print(f"{nh:>6}  {t:>12.4f}  {speedup:>10.3f}x  {marca:>8}")

    # -- Version 2x2 --------------------------------------------
    print()
    print("-" * 40)
    print("  VERSION BLOQUE 2x2")
    print("-" * 40)
    print(f"{'Hilos':>6}  {'Tiempo (s)':>12}  {'Speed-up':>10}  {'Correcto':>8}")

    for nh in configs_hilos:
        t, C = medir_tiempo(multiplicar_threading_2x2, A, B, nh,
                            repeticiones=repeticiones)
        speedup = t_seq / t
        correcto = matrices_iguales(C, C_seq)
        resultados_2x2[nh] = {"tiempo": t, "speedup": speedup}
        marca = "OK" if correcto else "FAIL"
        print(f"{nh:>6}  {t:>12.4f}  {speedup:>10.3f}x  {marca:>8}")

    return t_seq, configs_hilos, resultados_1x1, resultados_2x2


# ─────────────────────────────────────────────
# 6. Generación de gráficas
# ─────────────────────────────────────────────

def graficar(N, t_seq, configs_hilos, res_1x1, res_2x2):
    fig = plt.figure(figsize=(14, 10))
    fig.suptitle(f"Multiplicacion de matrices {N}x{N} - Analisis de threading",
                 fontsize=14, fontweight="bold")

    gs = gridspec.GridSpec(2, 2, figure=fig, hspace=0.4, wspace=0.35)

    speedups_1x1 = [res_1x1[nh]["speedup"] for nh in configs_hilos]
    speedups_2x2 = [res_2x2[nh]["speedup"] for nh in configs_hilos]
    tiempos_1x1  = [res_1x1[nh]["tiempo"]  for nh in configs_hilos]
    tiempos_2x2  = [res_2x2[nh]["tiempo"]  for nh in configs_hilos]

    colores = {"1x1": "#2196F3", "2x2": "#FF5722", "ideal": "#4CAF50", "seq": "#9E9E9E"}

    # ── Gráfica 1: Speed-up vs Hilos ──────────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(configs_hilos, speedups_1x1, "o-", color=colores["1x1"],
             linewidth=2, markersize=7, label="Fila-Columna (1x1)")
    ax1.plot(configs_hilos, speedups_2x2, "s-", color=colores["2x2"],
             linewidth=2, markersize=7, label="Bloque (2x2)")
    ax1.plot(configs_hilos, configs_hilos, "--", color=colores["ideal"],
             linewidth=1.5, alpha=0.7, label="Speed-up ideal")
    ax1.axhline(y=1.0, color=colores["seq"], linestyle=":", linewidth=1.5,
                label="Secuencial")
    ax1.set_xlabel("Número de hilos")
    ax1.set_ylabel("Speed-up")
    ax1.set_title("Speed-up vs Número de hilos")
    ax1.legend(fontsize=8)
    ax1.set_xticks(configs_hilos)
    ax1.grid(True, alpha=0.3)

    # ── Gráfica 2: Tiempo de ejecución ────────────────────────
    ax2 = fig.add_subplot(gs[0, 1])
    ax2.plot(configs_hilos, tiempos_1x1, "o-", color=colores["1x1"],
             linewidth=2, markersize=7, label="Fila-Columna (1x1)")
    ax2.plot(configs_hilos, tiempos_2x2, "s-", color=colores["2x2"],
             linewidth=2, markersize=7, label="Bloque (2x2)")
    ax2.axhline(y=t_seq, color=colores["seq"], linestyle="--", linewidth=1.5,
                label=f"Secuencial ({t_seq:.3f} s)")
    ax2.set_xlabel("Número de hilos")
    ax2.set_ylabel("Tiempo (s)")
    ax2.set_title("Tiempo de ejecución vs Número de hilos")
    ax2.legend(fontsize=8)
    ax2.set_xticks(configs_hilos)
    ax2.grid(True, alpha=0.3)

    # ── Gráfica 3: Comparación de speed-up (barras) ───────────
    ax3 = fig.add_subplot(gs[1, 0])
    x = range(len(configs_hilos))
    ancho = 0.35
    bars1 = ax3.bar([xi - ancho/2 for xi in x], speedups_1x1, ancho,
                    color=colores["1x1"], label="Fila-Columna (1x1)", alpha=0.85)
    bars2 = ax3.bar([xi + ancho/2 for xi in x], speedups_2x2, ancho,
                    color=colores["2x2"], label="Bloque (2x2)", alpha=0.85)
    ax3.set_xlabel("Número de hilos")
    ax3.set_ylabel("Speed-up")
    ax3.set_title("Comparacion de Speed-up (1x1 vs 2x2)")
    ax3.set_xticks(list(x))
    ax3.set_xticklabels(configs_hilos)
    ax3.legend(fontsize=8)
    ax3.grid(True, alpha=0.3, axis="y")

    for bar in bars1:
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                 f"{bar.get_height():.2f}x", ha="center", va="bottom", fontsize=7)
    for bar in bars2:
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                 f"{bar.get_height():.2f}x", ha="center", va="bottom", fontsize=7)

    # ── Gráfica 4: Eficiencia (speed-up / hilos) ──────────────
    ax4 = fig.add_subplot(gs[1, 1])
    efic_1x1 = [s / nh for s, nh in zip(speedups_1x1, configs_hilos)]
    efic_2x2 = [s / nh for s, nh in zip(speedups_2x2, configs_hilos)]
    ax4.plot(configs_hilos, efic_1x1, "o-", color=colores["1x1"],
             linewidth=2, markersize=7, label="Fila-Columna (1x1)")
    ax4.plot(configs_hilos, efic_2x2, "s-", color=colores["2x2"],
             linewidth=2, markersize=7, label="Bloque (2x2)")
    ax4.axhline(y=1.0, color=colores["ideal"], linestyle="--", linewidth=1.5,
                alpha=0.7, label="Eficiencia ideal (100%)")
    ax4.set_xlabel("Número de hilos")
    ax4.set_ylabel("Eficiencia (speed-up / hilos)")
    ax4.set_title("Eficiencia de paralelismo")
    ax4.legend(fontsize=8)
    ax4.set_xticks(configs_hilos)
    ax4.grid(True, alpha=0.3)

    nombre_archivo = f"resultados_threading_{N}x{N}.png"
    plt.savefig(nombre_archivo, dpi=150, bbox_inches="tight")
    print(f"\nGráficas guardadas en: {nombre_archivo}")
    # plt.show()  # descomentar si usas backend interactivo


# ─────────────────────────────────────────────
# 7. Resumen de análisis
# ─────────────────────────────────────────────

def imprimir_resumen(t_seq, configs_hilos, res_1x1, res_2x2):
    print(f"\n{'='*60}")
    print("  RESUMEN COMPARATIVO")
    print(f"{'='*60}")
    print(f"\nTiempo secuencial base: {t_seq:.4f} s")
    print()
    print(f"{'Config':>12} | {'1x1 Speed-up':>14} | {'2x2 Speed-up':>14} | {'Diferencia':>10}")
    print("-" * 60)
    for nh in configs_hilos:
        s1 = res_1x1[nh]["speedup"]
        s2 = res_2x2[nh]["speedup"]
        diff = ((s2 - s1) / s1) * 100
        signo = "+" if diff >= 0 else ""
        print(f"{f'{nh} hilos':>12} | {s1:>13.3f}x | {s2:>13.3f}x | {signo}{diff:>8.1f}%")

    print()
    mejor_1x1 = max(res_1x1, key=lambda nh: res_1x1[nh]["speedup"])
    mejor_2x2 = max(res_2x2, key=lambda nh: res_2x2[nh]["speedup"])
    print(f"Mejor speed-up 1x1: {res_1x1[mejor_1x1]['speedup']:.3f}x con {mejor_1x1} hilos")
    print(f"Mejor speed-up 2x2: {res_2x2[mejor_2x2]['speedup']:.3f}x con {mejor_2x2} hilos")
    print()
    print("NOTA: Python tiene el GIL (Global Interpreter Lock), por lo que")
    print("los hilos no logran paralelismo real en codigo CPU-bound. El")
    print("speed-up real se logra con multiprocessing o numpy/numba.")


# ─────────────────────────────────────────────
# Punto de entrada
# ─────────────────────────────────────────────

if __name__ == "__main__":
    # Cambia N a 500 si quieres matrices más grandes (tarda más)
    N = 200
    REPETICIONES = 3   # promedio de cuántas ejecuciones por medición

    t_seq, configs, res_1x1, res_2x2 = ejecutar_experimento(N, REPETICIONES)
    imprimir_resumen(t_seq, configs, res_1x1, res_2x2)
    graficar(N, t_seq, configs, res_1x1, res_2x2)
