"""
PRÁCTICA 2
Pregunta: ¿Qué juegos ofrecen mayor relación calidad-precio frente a las horas jugadas?

Entrada: datos/steam_datos.xlsx (generado por el scraper de la parte 1)
Salida: tablas por consola y 3 gráficos en la carpeta graficos/

Técnicas usadas:
    - Data loading: read_excel con sheet_name = None
    - Wrangling: concat, drop_duplicates, groupby+agg, merge
    - Manipulation: columnas nuevas, rename, sort_values, rank
"""

import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# Carpeta donde está este script: así funciona aunque se ejecute desde otra carpeta
CARPETA = Path(__file__).resolve().parent
FICHERO_DATOS = CARPETA / "datos" / "steam_datos.xlsx"
CARPETA_GRAFICOS = CARPETA / "graficos"

#PASO 1: Cargar los datos (Data Loading)

hojas = pd.read_excel(FICHERO_DATOS, sheet_name=None)
fichas = hojas["fichas_juegos"]

#PASO 2: Juntar las 20 pestañas de reseñas en una sola tabla (concat)

lista_resenas = [df for nombre, df in hojas.items() if nombre.startswith("resenas_")]
resenas = pd.concat(lista_resenas, ignore_index=True)

#Comprobaciones

print("Pestañas de Excel:", len(hojas))
print("Fichas:", fichas.shape, "| Reseñas:",resenas.shape)

#Quitamos reseñas repetidas (mismo juego y mismo texto): son usuarios que publican la misma reseña desde varias cuentas y contarían doble
n_antes =len(resenas)
resenas = resenas.drop_duplicates(subset=["juego", "texto"])
print("Reseñas duplicadas eliminadas:",n_antes-len(resenas))


#PASO 3: Horas típicas de cada juego (groupby)
#Usamos la mediana y no la media porque hay valores extremos
#(p. ej. una reseña de OneShot con 68093 horas: media 692 h y mediana 7h).
#la media se calcula solo para poder enseñar esa diferencia
horas_por_juego = resenas.groupby("juego")["horas_jugadas"].agg(["median", "mean", "count"])

horas_por_juego = horas_por_juego.rename(columns={"median":"horas_mediana",
                                                  "mean":"horas_media",
                                                  "count":"n_resenas_muestra"})

print("\n--- Horas jugadas por juego---")
print(horas_por_juego.sort_values("horas_mediana", ascending=False).round(1).to_string())

#PASO 4: Unir las horas con la ficha de cada juego (merge)

columnas = ["juego", "titulo", "Tipo_Estudio", "precio_normal_eur",
            "precio_actual_eur", "descuento_pct", "pct_positivo_globales"]

#EN 'fichas' el juego es una columna (left_on); en 'horas_por_juego', tras el groupby, es el índice (right_index = True)
datos = pd.merge(fichas[columnas], horas_por_juego,
                 left_on="juego", right_index=True)


#PASO 5: Columnas nuevas: euros por hora de juego

#Precio normal: lo que cuesta habitualmente.
#Precio actual: el del día de la extracción (incluye las ofertas de ese día).
datos["eur_hora_normal"] = datos["precio_normal_eur"] / datos["horas_mediana"]
datos["eur_hora_actual"] = datos["precio_actual_eur"] / datos["horas_mediana"]

print("\n--- Euros por hora de juego---")
print(datos[["juego", "precio_normal_eur", "precio_actual_eur", "horas_mediana",
             "eur_hora_normal", "eur_hora_actual"]]
      .sort_values("eur_hora_actual").round(3).to_string(index=False))


#PASO 6: Ranking de calidad-precio
#Usamos el precio normal para que el ranking no dependa de las ofertas que había justo el día del scraping

#Puesto en euros/hora: el más barato está en el puesto 1
datos["rank_precio_hora"] = datos["eur_hora_normal"].rank()

#Puesto en valoración: el mejor valorado está en el puesto 1
datos["rank_valoracion"] = datos["pct_positivo_globales"].rank(ascending=False)

# Puntuación de calidad-precio: media de los dos puestos (más baja = mejor)
datos["puntuacion_cp"] = (datos["rank_precio_hora"] + datos["rank_valoracion"]) / 2

# Ranking final: el 1 = mejor relación calidad-precio
datos["ranking_cp"] = datos["puntuacion_cp"].rank(method="min")

print("\n--- Ranking de calidad-precio---")
print(datos[["juego", "eur_hora_normal", "pct_positivo_globales", "rank_precio_hora",
             "rank_valoracion", "puntuacion_cp", "ranking_cp"]]
      .sort_values("ranking_cp").round(3).to_string(index=False))


#PASO 7: Comparación AAA- Indie (groupby)
comparacion = datos.groupby("Tipo_Estudio")[["precio_normal_eur", "horas_mediana",
                                             "eur_hora_normal", "eur_hora_actual",
                                             "pct_positivo_globales"]].median()

print("\n--- AAA vs Indie(medianas)---")
print(comparacion.round(3).to_string())
# Cuántas veces más caros y más jugados son los AAA (para el título del gráfico 3)
veces_precio = comparacion.loc["AAA", "precio_normal_eur"] / comparacion.loc["Indie", "precio_normal_eur"]
veces_horas = comparacion.loc["AAA", "horas_mediana"] / comparacion.loc["Indie", "horas_mediana"]


#GRÁFICOS
CARPETA_GRAFICOS.mkdir(exist_ok=True)

#Gráfico 1: euros por hora, con precio normal y oferta
#barh dibuja la primera fila abajo: ordenado de mayor a menor, el más barato por hora queda arriba
orden = datos.sort_values("eur_hora_normal", ascending = False)
fig, ax = plt.subplots(figsize=(10,7))

#Barra gris (precio normal) y encima la azul (precio con oferta): lo gris que sobresale es lo que se ahorra con la oferta
ax.barh(orden["titulo"], orden["eur_hora_normal"], color="lightgray",
        label="Precio normal")
ax.barh(orden["titulo"], orden["eur_hora_actual"], color="tab:blue",
        label="Precio el día de la extracción (con ofertas)")

ax.set_xlabel("Euros por hora de juego (mediana de horas)")
ax.set_title("¿Cuánto cuesta cada hora de juego?")
ax.legend(loc="upper right")

plt.tight_layout()
plt.savefig(CARPETA_GRAFICOS / "1_euros_por_hora.png", dpi=150)
plt.show()

# Gráfico 2: mapa calidad-precio (€/hora frente a valoración)
# Nombres cortos para las etiquetas
datos["nombre_corto"] = datos["juego"].str.replace("_", " ")

fig, ax = plt.subplots(figsize=(11, 7))

# Un scatter (nube de puntos) por cada tipo de estudio, para que salgan en la leyenda
colores_tipo = {"AAA": "tab:red", "Indie": "tab:green"}
for tipo, grupo in datos.groupby("Tipo_Estudio"):
    ax.scatter(grupo["eur_hora_normal"], grupo["pct_positivo_globales"],
               s=80, color=colores_tipo[tipo], label=tipo)

# Nombre de cada juego junto a su punto.
# Algunos se solapan con otros, así que los movemos un poco (en píxeles).
desplazamientos = {"Baldurs Gate 3": (-80, -13), "TCG Card Shop Simulator": (-30, -14),
                   "Terraria": (5, -13), "Slime Rancher": (-75, 4),
                   "The Farmer Was Replaced": (-60, -14), "Human Fall Flat": (-25, 7)}
for _, fila in datos.iterrows():
    dx, dy = desplazamientos.get(fila["nombre_corto"], (5, 4))   # por defecto: arriba a la derecha
    ax.annotate(fila["nombre_corto"],
                (fila["eur_hora_normal"], fila["pct_positivo_globales"]),
                xytext=(dx, dy), textcoords="offset points", fontsize=8)

# Líneas de la mediana: dividen el gráfico en 4 zonas
ax.axvline(datos["eur_hora_normal"].median(), color="gray", linestyle="--", linewidth=1)
ax.axhline(datos["pct_positivo_globales"].median(), color="gray", linestyle="--", linewidth=1)

# Escala logarítmica: los valores van de 0,02 € a 1,4 € por hora
ax.set_xscale("log")
marcas = [0.02, 0.05, 0.1, 0.2, 0.5, 1, 2]
ax.set_xticks(marcas)
ax.set_xticklabels([f"{m} €" for m in marcas])
ax.set_xlim(0.012, 2.5)

# Textos de las esquinas (transform=ax.transAxes: posición en % del gráfico, de 0 a 1)
ax.text(0.02, 0.97, "BARATO POR HORA\nY MUY VALORADO", transform=ax.transAxes,
        va="top", fontsize=9, color="green", fontweight="bold")
ax.text(0.98, 0.03, "CARO POR HORA\nY PEOR VALORADO", transform=ax.transAxes,
        ha="right", fontsize=9, color="darkred", fontweight="bold")

ax.set_xlabel("Euros por hora de juego (precio normal, escala logarítmica)")
ax.set_ylabel("Reseñas positivas en Steam (%)")
ax.set_title("Mapa calidad-precio: cuanto más arriba a la izquierda, mejor")
ax.legend(title="Tipo de estudio", loc="lower left")

plt.tight_layout()
plt.savefig(CARPETA_GRAFICOS / "2_mapa_calidad_precio.png", dpi=150)
plt.show()


#Gráfico 3: AAA frente a Indie
# (mediana de precio, horas y euros/hora de cada tipo de estudio).

# 1 fila y 3 columnas de gráficos: ax1, ax2 y ax3
fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13, 4.5))
colores = [colores_tipo[t] for t in comparacion.index]
tipos = comparacion.index              # ["AAA", "Indie"]

# Gráfico de la izquierda: precio
ax1.bar(tipos, comparacion["precio_normal_eur"], color=colores)
ax1.set_title("Precio normal (€)")

# Gráfico del centro: horas jugadas
ax2.bar(tipos, comparacion["horas_mediana"], color=colores)
ax2.set_title("Horas jugadas (mediana)")

# Gráfico de la derecha: euros/hora, con dos barras por tipo (normal y con oferta)
x = range(len(tipos))     # posiciones 0 y 1
ancho = 0.38
ax3.bar([i - ancho/2 for i in x], comparacion["eur_hora_normal"], ancho,
        color="lightgray", label="Precio normal")
ax3.bar([i + ancho/2 for i in x], comparacion["eur_hora_actual"], ancho,
        color=colores, label="Con ofertas")
ax3.set_xticks(list(x))
ax3.set_xticklabels(tipos)
ax3.set_title("Euros por hora de juego")
ax3.set_ylim(0, comparacion["eur_hora_normal"].max() * 1.4)
ax3.legend(loc="upper left")

# Escribimos el valor encima de cada barra de los tres gráficos
for ax in (ax1, ax2, ax3):
    for barra in ax.patches:
        ax.annotate(f"{barra.get_height():.2f}",
                    (barra.get_x() + barra.get_width() / 2, barra.get_height()),
                    ha="center", va="bottom", fontsize=9)

fig.suptitle(f"AAA frente a Indie: los AAA cuestan {veces_precio:.1f} veces más, "
             f"pero se juegan {veces_horas:.1f} veces más horas", fontsize=12)
plt.tight_layout()
plt.savefig(CARPETA_GRAFICOS / "3_aaa_vs_indie.png", dpi=150)
plt.show()