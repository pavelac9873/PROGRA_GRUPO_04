"""
PRÁCTICA 2
Pregunta: ¿Qué títulos están empeorando o mejorando en reputación actualmente?

Entrada: datos/steam_datos.xlsx (generado por el scraper de la parte 1)
Salida: tabla por consola y 1 gráfico en la carpeta graficos/

Técnicas usadas:
    - Data loading: read_excel con sheet_name = None
    - Wrangling: to_datetime, columnas nuevas, filtrado, sort_values
"""

import pandas as pd
import matplotlib
matplotlib.use("Agg")          # guarda el gráfico sin abrir ventana
import matplotlib.pyplot as plt
from pathlib import Path

# Carpeta donde está este script: así funciona aunque se ejecute desde otra carpeta
CARPETA = Path(__file__).resolve().parent
FICHERO_DATOS = CARPETA / "datos" / "steam_datos.xlsx"
CARPETA_GRAFICOS = CARPETA / "graficos"

# Mínimo de reseñas recientes para fiarnos del % reciente
MIN_RESENAS_RECIENTES = 1000

# PASO 1: Cargar los datos (Data Loading)
hojas = pd.read_excel(FICHERO_DATOS, sheet_name=None)
fichas = hojas["fichas_juegos"]
print("Fichas:", fichas.shape)

# PASO 2: Limpiar la fecha de lanzamiento (texto -> fecha real)
fichas["fecha_lanzamiento"] = pd.to_datetime(fichas["fecha_lanzamiento"], errors="coerce")
fichas["anio_lanzamiento"] = fichas["fecha_lanzamiento"].dt.year
print("Fechas no reconocidas:", fichas["fecha_lanzamiento"].isna().sum())

# PASO 3: Variación de reputación = % positivo reciente - % positivo global
fichas["variacion"] = fichas["pct_positivo_recientes"] - fichas["pct_positivo_globales"]

# PASO 4: Filtrar por volumen mínimo de reseñas recientes
n_antes = len(fichas)
datos = fichas.dropna(subset=["variacion"])
datos = datos[datos["n_resenas_recientes"] >= MIN_RESENAS_RECIENTES]
print(f"Juegos descartados por tener menos de {MIN_RESENAS_RECIENTES} reseñas recientes:",
      n_antes - len(datos))

# PASO 5: Ordenar (el que más empeora arriba, el que más mejora abajo)
datos = datos.sort_values("variacion").reset_index(drop=True)

def tendencia(v):
    if v > 0:
        return "Mejora"
    if v < 0:
        return "Empeora"
    return "Estable"

datos["tendencia"] = datos["variacion"].apply(tendencia)

print("\n--- Evolución de reputación (recientes - globales) ---")
print(datos[["titulo", "anio_lanzamiento", "pct_positivo_globales",
             "pct_positivo_recientes", "variacion", "tendencia"]].to_string(index=False))

print("\n--- Resumen ---")
print(datos["tendencia"].value_counts().to_string())

# GRÁFICO: barras horizontales de la variación
CARPETA_GRAFICOS.mkdir(exist_ok=True)

orden = datos.sort_values("variacion", ascending=False)   # barh dibuja la 1.ª fila abajo
colores = ["tab:green" if v > 0 else "tab:red" if v < 0 else "tab:gray" for v in orden["variacion"]]

fig, ax = plt.subplots(figsize=(10, 7))
ax.barh(orden["titulo"], orden["variacion"], color=colores)
ax.axvline(0, color="black", linewidth=0.8)

for i, v in enumerate(orden["variacion"]):
    ax.annotate(f"{v:+d}", (v, i), xytext=(4 if v >= 0 else -4, 0),
                textcoords="offset points", ha="left" if v >= 0 else "right",
                va="center", fontsize=8)

ax.set_xlabel("Variación del % de reseñas positivas (puntos): recientes − globales")
ax.set_title("¿Qué juegos mejoran (verde) o empeoran (rojo) en reputación?")
ax.margins(x=0.1)

plt.tight_layout()
plt.savefig(CARPETA_GRAFICOS / "4_reputacion.png", dpi=150)
plt.show()
