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
import matplotlib
matplotlib.use("Agg")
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
# Gráfico 1: Barras horizontales 
orden = resumen_f.sort_values("resenas_mediana")
plt.figure(figsize=(10, 7))
plt.barh(orden.index, orden["resenas_mediana"] / 1000, color="tab:blue")

for i in range(len(orden)):
    valor_x = orden["resenas_mediana"].iloc[i] / 1000
    pct = orden["pct_positivo_mediana"].iloc[i]
    n = orden["n_juegos"].iloc[i]
    plt.text(valor_x + 3, i, f"{pct:.1f}% (n={n})", va="center", fontsize=8)

plt.xlabel("Mediana de reseñas globales (en miles)")
plt.title(f"Volumen de reseñas y % positivo por etiqueta (≥ {MIN_JUEGOS} juegos)")
plt.margins(x=0.2)
plt.tight_layout()
plt.savefig(OUT / "3_etiquetas_barras.png", dpi=150)
plt.close()
# Gráfico 2: Dispersión
plt.figure(figsize=(10, 6))
plt.scatter(resumen_f["resenas_mediana"] / 1000,
            resumen_f["pct_positivo_mediana"],
            color="tab:gray", alpha=0.5, label="Resto de etiquetas")
plt.scatter(top10["resenas_mediana"] / 1000,
            top10["pct_positivo_mediana"],
            color="tab:red", s=70, label="Top 10")
for i in range(len(top10)):
    x = top10["resenas_mediana"].iloc[i] / 1000
    y = top10["pct_positivo_mediana"].iloc[i]
    dy = 0.08 if i % 2 == 0 else -0.14
    alineacion = "right" if top10.index[i] == "Character Customization" else "left"
    plt.text(x, y + dy, top10.index[i], fontsize=8, ha=alineacion)
plt.xlabel("Mayor nº de reseñas globales(en miles)")
plt.ylabel("Mayor % positivo global")
plt.title("Mayor volumen de reseñas y % positivo")
plt.margins(x=0.18, y=0.15)
plt.legend()
plt.tight_layout()
plt.savefig(OUT / "3_etiquetas_dispersion.png", dpi=150)
plt.close()
