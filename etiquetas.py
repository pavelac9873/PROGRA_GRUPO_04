"""
PRÁCTICA 2 
¿Qué etiquetas de 'etiquetas_juegos' concentran mayor volumen típico (mediana)
de reseñas globales y mejor porcentaje positivo (mediana)?

Entrada: datos/steam_datos.xlsx (pestañas fichas_juegos y etiquetas_juegos)
Salida:  tablas por consola (Top 10 ranking, Top 5 volumen, Top 5 valoración)
         y 2 gráficos PNG en graficos/ (3_etiquetas_barras.png y 3_etiquetas_dispersion.png)

Técnicas usadas:
    - Data loading: read_excel con sheet_name
    - Wrangling: dropna, merge, groupby + median/count, query, rank, sort_values
    - Gráficos: figure, subplot, df.plot (bar, scatter) con ax
"""
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
# Carpeta donde está este script: así funciona aunque se ejecute desde otra carpeta
CARPETA = Path(__file__).resolve().parent
FICHERO_DATOS = CARPETA / "datos" / "steam_datos.xlsx"
OUT = CARPETA / "graficos"
OUT.mkdir(exist_ok=True)
MIN_JUEGOS = 5

# 1. CARGA DE DATOS
fichas = pd.read_excel(FICHERO_DATOS, sheet_name="fichas_juegos")
etiquetas = pd.read_excel(FICHERO_DATOS, sheet_name="etiquetas_juegos")
print("Fichas cargadas:", len(fichas), "| Etiquetas cargadas:", len(etiquetas))
print("Fichas sin NaN:", len(fichas) == len(fichas.dropna()))
print("Etiquetas sin NaN:", len(etiquetas) == len(etiquetas.dropna()))
# 2. SELECCIÓN Y MERGE
fichas_sel = fichas[["appid", "pct_positivo_globales", "n_resenas_globales"]]
etq_sel = etiquetas[["appid", "etiqueta"]]
datos = pd.merge(etq_sel, fichas_sel, on="appid")

# 3. AGRUPACIÓN Y FILTRADO (solo mediana para evitar el sesgo de valores atípicos)
grouped = datos[["n_resenas_globales", "pct_positivo_globales"]].groupby(datos["etiqueta"])
resumen = grouped.median().rename(columns={
    "n_resenas_globales": "resenas_mediana",
    "pct_positivo_globales": "pct_positivo_mediana"
})
resumen["n_juegos"] = datos["appid"].groupby(datos["etiqueta"]).count()
resumen_f = resumen.query(f"n_juegos >= {MIN_JUEGOS}").copy()
print("Etiquetas totales:", len(resumen), "| con >=", MIN_JUEGOS, "juegos:", len(resumen_f))
# 4. RANKING  (suma de posiciones: menor puntuación es mejor)
resumen_f["pos_volumen"] = resumen_f["resenas_mediana"].rank(ascending=False)       #EJEMPLO : 1 RPG 2 2D  3 CO-OP 4 Fantasy
resumen_f["pos_positivo"] = resumen_f["pct_positivo_mediana"].rank(ascending=False) # 1 2D  2 CO-OP 3 Fantasy 4 RPG
resumen_f["puntuacion"] = resumen_f["pos_volumen"] + resumen_f["pos_positivo"]      # PUNTOS = RPG : 5 , 2D :3 , CO-OP:5 ,Fantasy:7 . El 2D es el mejor 1 y 2 puestos 
ranking = resumen_f.sort_values(["puntuacion", "resenas_mediana"], ascending=[True, False])
top10 = ranking.iloc[:10]

print("\n TOP 10 etiquetas (nº reseñas + % positivo)")
print(top10[["n_juegos", "resenas_mediana", "pct_positivo_mediana",
             "pos_volumen", "pos_positivo", "puntuacion"]].round(1))
print("\nTOP 5 mayor volumen de  reseñas ")
print(resumen_f.sort_values("resenas_mediana", ascending=False)
      .iloc[:5][["n_juegos", "resenas_mediana", "pct_positivo_mediana"]].round(1))
print("\nTOP 5 mayor % positivo ")
print(resumen_f.sort_values("pct_positivo_mediana", ascending=False)
      .iloc[:5][["n_juegos", "resenas_mediana", "pct_positivo_mediana"]].round(1))
# 5. GRÁFICOS
# Gráfico 1: dos subplots de barras con las etiquetas en el mismo orden
orden = resumen_f.sort_values("resenas_mediana", ascending=False)
orden.index = orden.index + " (n=" + orden["n_juegos"].map(str) + ")"

plt.figure(figsize=(16, 7))
ax1 = plt.subplot(1, 2, 1)
(orden["resenas_mediana"] / 1000).plot(kind="bar", ax=ax1, title="Volumen de reseñas")
plt.xlabel("Etiqueta (nº de juegos)")
plt.ylabel("Mediana de reseñas globales (miles)")
ax2 = plt.subplot(1, 2, 2)
orden["pct_positivo_mediana"].plot(kind="bar", ax=ax2, color="green", title="% de reseñas positivas")
plt.xlabel("Etiqueta (nº de juegos)")
plt.ylabel("Mediana del % positivo global")
plt.ylim(90, 100)  # zoom
plt.suptitle(f"Etiquetas con {MIN_JUEGOS} juegos o más")
plt.savefig(OUT / "3_etiquetas_barras.png", dpi=150, bbox_inches="tight")

# Gráfico 2: dispersión, con un color por cada etiqueta del Top 10
colores = ["red", "blue", "green", "orange", "purple",
           "brown", "magenta", "olive", "cyan", "black"]
puntos = resumen_f.copy()
puntos["resenas_miles"] = puntos["resenas_mediana"] / 1000

plt.figure(figsize=(12, 7))
ax = plt.gca()
resto = puntos.drop(top10.index)
resto.plot(kind="scatter", x="resenas_miles", y="pct_positivo_mediana",
           ax=ax, color="lightgray", label="Resto de etiquetas")
# leyenda por etiqueta 
for i in range(len(top10)):
    nombre = top10.index[i]
    puntos.loc[[nombre]].plot(kind="scatter", x="resenas_miles", y="pct_positivo_mediana",
                              ax=ax, color=colores[i],
                              label=f"{i + 1}. {nombre}")
plt.title("Mediana de reseñas y % positivo por etiqueta")
plt.xlabel("Mediana de reseñas globales (miles)")
plt.ylabel("Mediana del % positivo global")
plt.savefig(OUT / "3_etiquetas_dispersion.png", dpi=150, bbox_inches="tight")
