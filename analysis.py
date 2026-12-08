"""
ANÁLISIS DE RESEÑAS DE STEAM
Pregunta: ¿cuántas horas llevan jugadas las reseñas negativas frente a las positivas
y qué palabras se repiten más en cada grupo?

Entrada : datos/steam_datos.xlsx (generado por el scraper de la parte 1)
Salida  : tablas por consola y 4 gráficos PNG en la carpeta graficos/
Instalar: pip install pandas openpyxl matplotlib
"""
import re
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

# Carpeta donde está este script: así funciona aunque se ejecute desde otra carpeta
CARPETA = Path(__file__).resolve().parent
OUT = CARPETA / "graficos"
OUT.mkdir(exist_ok=True)

# Palabras vacías en inglés (las reseñas están en inglés) y típicas de Steam
STOPWORDS = set("""
i me my myself we our ours you your yours he him his she her hers it its they them their
what which who whom this that these those am is are was were be been being have has had
having do does did doing a an the and but if or because as until while of at by for with
about against between into through during before after above below to from up down in out
on off over under again further then once here there when where why how all any both each
few more most other some such no nor not only own same so than too very can will just
should now would could also get got really much even still one like ever every many
dont doesnt didnt cant wont isnt wasnt arent werent havent hasnt hadnt shouldnt wouldnt
couldnt thats theres im ive youre theyre youve its lets
game games play played playing player players spoiler review reviews steam recommend
time make makes made lot good well first
""".split())

#  1. CARGA
hojas = pd.read_excel(CARPETA / "datos" / "steam_datos.xlsx", sheet_name=None)
fichas = hojas["fichas_juegos"]
df = pd.concat([t for nombre, t in hojas.items() if nombre.startswith("resenas_")],
               ignore_index=True)
print("Reseñas cargadas:", len(df), "de", df["juego"].nunique(), "juegos")

# Reseñas repetidas (mismo juego y mismo texto): se dejan una sola vez
n_antes = len(df)
df = df.drop_duplicates(subset=["juego", "texto"])
print("Reseñas duplicadas eliminadas:", n_antes - len(df))

# 2. LIMPIEZA
df = df.dropna(subset=["recomendacion", "horas_jugadas", "texto"])   # quitar nulos
df = df.query("horas_jugadas >= 0")                                  # horas válidas

# Outliers: las horas por encima del percentil 99 pasan a NaN (where) y se eliminan
limite = df["horas_jugadas"].quantile(0.99)
df["horas_jugadas"] = df["horas_jugadas"].where(df["horas_jugadas"] <= limite)
df = df.dropna(subset=["horas_jugadas"])

df["sentimiento"] = df["recomendacion"].map({True: "Positiva", False: "Negativa"})
df = df.merge(fichas[["juego", "Tipo_Estudio"]], on="juego", how="left")   # AAA o Indie
print("Reseñas tras limpiar:", len(df), "| límite de horas:", round(limite, 1))

negativas = df.query("sentimiento == 'Negativa'")
positivas = df.query("sentimiento == 'Positiva'")

#  3. HORAS JUGADAS
print("\nHoras jugadas por grupo:")
print(df.groupby("sentimiento")["horas_jugadas"].agg(["count", "mean", "median"]).round(1))

print("\nMediana de horas por tipo de estudio:")
print(df.groupby(["Tipo_Estudio", "sentimiento"])["horas_jugadas"].median().round(1))

# Tramos de horas: % de reseñas de cada grupo que cae en cada tramo
tramos_horas = {"<2h": (0, 2), "2-10h": (2, 10), "10-50h": (10, 50),
                "50-100h": (50, 100), "100-500h": (100, 500), ">500h": (500, 10**6)}
cuentas = {}
for nombre, (desde, hasta) in tramos_horas.items():
    en_tramo = df.query(f"horas_jugadas >= {desde} and horas_jugadas < {hasta}")
    cuentas[nombre] = en_tramo.groupby("sentimiento").size()
tramos = pd.DataFrame(cuentas).T.fillna(0)
tramos = (tramos / df.groupby("sentimiento").size() * 100).round(1)
print("\n% de reseñas por tramo de horas:")
print(tramos)

# Gráficos de horas
plt.figure(figsize=(7, 5))
plt.boxplot([negativas["horas_jugadas"], positivas["horas_jugadas"]],
            tick_labels=["Negativa", "Positiva"], showfliers=False)
# CORRECCIÓN: Cambio de título y eje Y para no confundir con las horas exactas al escribir
plt.ylabel("Horas totales jugadas")
plt.title("Horas totales jugadas por los autores de las reseñas")
plt.savefig(OUT / "p4_boxplot_horas.png", dpi=150)  # Añadido prefijo p4_
plt.close()

tramos.plot(kind="bar", figsize=(8, 5))
plt.ylabel("% de reseñas del grupo")
# CORRECCIÓN: Cambio de título y eje X
plt.xlabel("Horas totales jugadas")
plt.title("Distribución de reseñas según horas totales jugadas")
plt.xticks(rotation=0)
plt.tight_layout()
plt.savefig(OUT / "p4_tramos_horas.png", dpi=150) # Añadido prefijo p4_
plt.close()


#  4. TEXTO
def limpiar(texto):
    """Minúsculas, solo letras (regex) y sin stopwords."""
    texto = str(texto).lower().replace("'", "")
    texto = re.sub(r"[^a-z\s]", " ", texto)
    return [p for p in texto.split() if len(p) > 2 and p not in STOPWORDS]


def contar(textos, n):
    """Cuenta palabras (n=1) o pares de palabras seguidas (n=2),
    una sola vez por reseña para que una reseña repetitiva no domine."""
    contador = Counter()
    for texto in textos:
        palabras = limpiar(texto)
        grupos = set()
        for i in range(len(palabras) - n + 1):
            grupos.add(" ".join(palabras[i:i + n]))
        contador.update(grupos)
    return contador.most_common(20)


top_palabras = {}
for nombre, grupo in [("Negativa", negativas), ("Positiva", positivas)]:
    palabras = contar(grupo["texto"], 1)
    bigramas = contar(grupo["texto"], 2)
    top_palabras[nombre] = [p for p, veces in palabras]
    print(f"\nPalabras más frecuentes ({nombre}):", [p for p, v in palabras[:10]])
    print(f"Bigramas más frecuentes ({nombre}):", [b for b, v in bigramas[:10]])

    plt.figure(figsize=(7, 6))
    plt.barh([p for p, v in palabras][::-1], [v for p, v in palabras][::-1],
             color="tab:red" if nombre == "Negativa" else "tab:green")
    plt.title(f"Palabras más frecuentes - reseñas {nombre.lower()}s")
    plt.tight_layout()
    plt.savefig(OUT / f"p4_top_palabras_{nombre.lower()}.png", dpi=150) # Añadido prefijo p4_
    plt.close()

# Quejas propias: están en el top de las negativas pero no en el de las positivas
quejas = [p for p in top_palabras["Negativa"] if p not in top_palabras["Positiva"]]
print("\nPalabras que solo destacan en las negativas:", quejas)
