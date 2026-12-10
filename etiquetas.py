"""
PRÁCTICA 2
Pregunta: ¿Qué etiquetas de 'etiquetas_juegos' concentran mayor volumen de
reseñas globales y mejor porcentaje positivo?
 
Entrada: datos/steam_datos.xlsx (generado por el scraper de la parte 1)
Salida: tablas por consola y 2 gráficos PNG en la carpeta graficos/
 
Técnicas usadas:
    - Data loading: read_excel con sheet_name
    - Wrangling: dropna, merge, groupby + median/count, query, rank, sort_values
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
             "pos_volumen", "pos_positivo", "puntuacion"]].round(1).to_string())
print("\nTOP 5 mayor volumen de  reseñas ")
print(resumen_f.sort_values("resenas_mediana", ascending=False)
      .iloc[:5][["n_juegos", "resenas_mediana", "pct_positivo_mediana"]].round(1))
print("\nTOP 5 mayor % positivo ")
print(resumen_f.sort_values("pct_positivo_mediana", ascending=False)
      .iloc[:5][["n_juegos", "resenas_mediana", "pct_positivo_mediana"]].round(1))
# 5. GRÁFICOS
# Gráfico 1 mejorado: Barras para volumen + Lollipop con zoom (90-100%) para % positivo
orden = resumen_f.sort_values("resenas_mediana", ascending=False)  # De mayor a menor, de izquierda a derecha
etiquetas_x = orden.index + " (n=" + orden["n_juegos"].astype(str) + ")"

# Los dos gráficos apilados en vertical, compartiendo el eje X (las etiquetas)
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10), sharex=True)

# Subplot 1 (arriba): Volumen (barras verticales)
ax1.bar(etiquetas_x, orden["resenas_mediana"] / 1000, color="steelblue")
ax1.set_title("Volumen de reseñas (mediana)")
ax1.set_ylabel("Reseñas globales (miles)")
ax1.grid(axis="y", linestyle="--", alpha=0.5)

# Subplot 2 (abajo): % Positivo (Lollipop vertical con eje acotado de 90 a 100)
valores_pos = orden["pct_positivo_mediana"]
mediana_global = valores_pos.median()

ax2.vlines(x=etiquetas_x, ymin=90, ymax=valores_pos, color="seagreen", alpha=0.6, linewidth=2)
ax2.scatter(etiquetas_x, valores_pos, color="darkgreen", s=60, zorder=3)
ax2.axhline(mediana_global, color="red", linestyle="--", linewidth=1.2,
            label=f"Mediana global ({mediana_global:.1f}%)")

ax2.set_ylim(90, 100)
ax2.set_title("% de reseñas positivas (zoom 90% - 100%)")
ax2.set_ylabel("Mediana del % positivo global")
ax2.grid(axis="y", linestyle="--", alpha=0.5)
ax2.legend(loc="upper right")
plt.setp(ax2.get_xticklabels(), rotation=45, ha="right")

plt.suptitle(f"Etiquetas con {MIN_JUEGOS} juegos o más", fontsize=14)
plt.tight_layout()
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
           ax=ax, color="lightgray", s=50, label="Resto de etiquetas")
# El tamaño va disminuyendo para que se vean los puntos que coinciden
for i in range(len(top10)):
    nombre = top10.index[i]
    puntos.loc[[nombre]].plot(kind="scatter", x="resenas_miles", y="pct_positivo_mediana",
                              ax=ax, color=colores[i], s=300 - 25 * i,
                              label=f"{i + 1}. {nombre}")
plt.title("Mediana de reseñas y % positivo por etiqueta")
plt.xlabel("Mediana de reseñas globales (miles)")
plt.ylabel("Mediana del % positivo global")
plt.savefig(OUT / "3_etiquetas_dispersion.png", dpi=150, bbox_inches="tight")