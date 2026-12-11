======================================================================
 PRÁCTICA 2: VISUALIZACIÓN DE DATOS STEAM
======================================================================

Grupo 04: Naia Loriente, Aya El Hadari, Martina Vázquez y Pavel Alguiar.

1. CONTENIDO DEL ZIP
----------------------------------------------------------------------
practica_2_grupo_04/
|-- README.txt            Este fichero
|-- informe_grupo_04.pdf  Informe de la práctica completa (presentación)
|
|-- steam_scraper.py      Parte 1: versión final del scraper. Respecto a
|                         la primera entrega, añade la columna
|                         Tipo_Estudio y mejora la lectura de precios.
|-- calidad_precio.py     Parte 2, pregunta 1: calidad-precio
|-- reputacion.py         Parte 2, pregunta 2: evolución de la reputación
|-- etiquetas.py          Parte 2, pregunta 3: impacto de las etiquetas
|-- analysis.py           Parte 2, pregunta 4: horas y texto de las reseñas
|
|-- datos/
|   |-- steam_datos.xlsx  Excel con los 22 recursos de la parte 1.
|                         Es la ENTRADA de todos los scripts de la parte 2. 
|                         Nueva extracción: 2 de diciembre de 2026 (tras modificar el scraper).


2. DESCRIPCIÓN DE LOS SCRIPTS
----------------------------------------------------------------------

steam_scraper.py  (PARTE 1)
  Recorre con Selenium la tienda y la comunidad de Steam: rellena la
  verificación de edad, acepta las cookies, pulsa el botón "+" para
  abrir la ventana de etiquetas y hace scroll en las reseñas hasta
  tener 50 positivas y 50 negativas por juego.
  Entrada: ninguna (la lista de los 20 juegos está al inicio del script)
  Salida:  carpeta datos/ (un CSV por recurso y steam_datos.xlsx)

calidad_precio.py  (PREGUNTA 1)
  Junta las reseñas (concat), elimina duplicados, calcula la mediana de
  horas jugadas por juego (groupby), la une con las fichas (merge),
  calcula los euros por hora de juego, un ranking de calidad-precio
  (rank) y compara juegos AAA e indies.
  Entrada: datos/steam_datos.xlsx
  Salida:  graficos/1_euros_por_hora.png, 2_mapa_calidad_precio.png
           y 3_aaa_vs_indie.png

reputacion.py  (PREGUNTA 2)
  Convierte la fecha de lanzamiento a fecha (to_datetime), calcula la
  variación de reputación (% positivo reciente - % positivo global),
  descarta los juegos con menos de 1.000 reseñas recientes y los
  ordena (sort_values).
  Entrada: datos/steam_datos.xlsx (pestaña fichas_juegos)
  Salida:  graficos/4_reputacion.png

etiquetas.py  (PREGUNTA 3)
  Comprueba valores nulos (dropna), une etiquetas y fichas (merge), agrupa por
  etiqueta (groupby) calculando la mediana de reseñas globales y de % positivo,
  filtra las que aparecen en al menos 5 juegos (query) y construye un ranking
  ordenado por puntuación y volumen (rank, sort_values).
  Entrada: datos/steam_datos.xlsx (pestañas fichas_juegos y etiquetas_juegos)
  Salida:  tablas resumen por consola (Top 10 global, Top 5 volumen y Top 5 % positivo)
           y gráficos 3_etiquetas_barras.png y 3_etiquetas_dispersion.png

analysis.py  (PREGUNTA 4)
  Junta las reseñas, elimina nulos, duplicados y valores atípicos de
  horas (por encima del percentil 99), compara las horas de reseñas
  positivas y negativas (groupby y tramos de horas) y analiza el texto:
  minúsculas, expresiones regulares, eliminación de stopwords y conteo
  de palabras y bigramas.
  Entrada: datos/steam_datos.xlsx
  Salida:  graficos/p4_boxplot_horas.png, p4_tramos_horas.png,
           p4_top_palabras_negativa.png y p4_top_palabras_positiva.png


3. DEPENDENCIAS
----------------------------------------------------------------------
Python 3.9 o superior.

Librerías (versión mínima requerida):
  pandas          >= 2.0     todos los scripts
  openpyxl        >= 3.1     lectura y escritura del Excel
  matplotlib      >= 3.9     gráficos de la parte 2
  selenium        >= 4.10    solo steam_scraper.py
  beautifulsoup4  >= 4.12    solo steam_scraper.py
  lxml            >= 4.9     solo steam_scraper.py
  certifi         >= 2023.7  solo steam_scraper.py

Para steam_scraper.py hace falta además tener Google Chrome instalado
(Selenium descarga automáticamente el driver correspondiente).

Instalación de todas las dependencias:
  pip install pandas openpyxl matplotlib selenium beautifulsoup4 lxml certifi

Para ejecutar solo la parte 2 basta con:
  pip install pandas openpyxl matplotlib
  
  
4. EJECUCIÓN
----------------------------------------------------------------------
Abrir una terminal en la carpeta practica_2_grupo_04/ y ejecutar:

PARTE 2 (cada script es independiente y usa datos/steam_datos.xlsx):
  python calidad_precio.py
  python reputacion.py
  python etiquetas.py
  python analysis.py

Cada script muestra sus tablas por consola y guarda sus gráficos en la
carpeta graficos/, que se crea automáticamente. calidad_precio.py y
reputacion.py además abren los gráficos en una ventana: hay que
cerrar cada ventana para que el programa continúe.

PARTE 1 (opcional, no es necesaria para ejecutar la parte 2):
  python steam_scraper.py

Tarda unos 40 minutos y abre una ventana de Chrome. Atención: vuelve a
generar la carpeta datos/ con los datos del día en que se ejecuta, por
lo que los precios, ofertas y valoraciones (y por tanto los resultados
de la parte 2) pueden cambiar respecto a los del informe.
