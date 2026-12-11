REPARTO DE TRABAJO Y ORGANIZACIÓN DEL PROYECTO (GRUPO 04)

Persona 1:
- Pregunta y código: 1. Calidad-precio y horas jugadas (¿Qué juegos ofrecen mayor relación calidad-precio frente a las horas jugadas?).
- Técnicas Pandas aplicadas: Carga de datos del Excel, agrupación con groupby('juego') sobre las reseñas para obtener la mediana/media de horas_jugadas, fusión (merge) con fichas_juegos y creación de columnas derivadas (eur_por_hora y ratio valoración/precio).
- Responsabilidad extra: Redacción de los apartados 1 y 2 del informe PDF (introducción de la temática, elección de la tienda oficial de Steam, explicación del proceso de scraping y ficheros generados) y elaboración del fichero README.txt (dependencias, versiones e instrucciones de ejecución).

Persona 2:
- Pregunta y código: 2. Evolución de reputación (¿Qué títulos están empeorando o mejorando en reputación actualmente?).
- Técnicas Pandas aplicadas: Limpieza y conversión de fecha_lanzamiento a formato datetime (pd.to_datetime), cálculo de variación de reputación (pct_positivo_recientes - pct_positivo_globales), filtrado por volumen mínimo de reseñas y ordenación (sort_values).
- Responsabilidad extra: Maquetación y unificación de las diapositivas en el informe PDF final, grabación del vídeo de respaldo de la ejecución del código y ensamblaje del paquete de entrega (practica_2_grupo_04.zip).

Persona 3:
- Pregunta y código: 3. Impacto de etiquetas (¿Qué etiquetas de 'etiquetas_juegos' concentran mayor volumen típico (mediana) de reseñas globales y mejor porcentaje positivo (mediana)?).
- Técnicas Pandas aplicadas: Unión (merge) entre etiquetas_juegos y fichas_juegos, y agrupación groupby('etiqueta').agg(...) filtrando etiquetas con un umbral mínimo de aparición para evitar sesgos.
- Responsabilidad extra: Redacción de las diapositivas finales de conclusiones globales del estudio y resumen de las decisiones metodológicas tomadas en el tratamiento de datos (como la extracción exclusiva desde Steam oficial y el descarte del mínimo histórico).

Persona 4:
- Pregunta y código: 4. Momento de reseña y análisis de texto (¿A cuántas horas jugadas se escriben las reseñas negativas frente a las positivas y qué palabras clave o quejas se repiten más?).
- Técnicas Pandas aplicadas: Filtrado booleano (recomendacion == False frente a True), limpieza de nulos y valores atípicos (outliers) en horas_jugadas, normalización de texto (str.lower(), expresiones regulares, eliminación de stopwords) y conteo de frecuencias/n-gramas por sentimiento.
- Responsabilidad extra: Elaboración de las diapositivas correspondientes a su pregunta dentro del informe PDF (sin carga adicional de documentación general debido a la mayor extensión de su módulo de análisis de texto).

----------------------------------------------------------------------
FECHAS CLAVE, ENTREGA Y ESTRUCTURA DE LA PRESENTACIÓN
----------------------------------------------------------------------

- Fecha límite de entrega en Moodle: Domingo, 13 de diciembre de 2026 (23:59).
- Formato de entrega: Un único fichero comprimido llamado practica_2_grupo_04.zip con el código fuente en Python, el informe en formato presentación PDF y este archivo README.txt.
- Fechas de exposición oral: 15 y 17 de diciembre de 2026.
- Tiempos de exposición (10 minutos totales + 5 minutos de preguntas):
  * Persona 1 (2,5 min): Introducción, resumen de la Parte 1 (scraping) y resultados de la Pregunta 1.
  * Persona 2 (2,5 min): Resultados de la Pregunta 2 (evolución de reputación) y demostración de ejecución del código (en vivo o mediante vídeo de respaldo).
  * Persona 3 (2,5 min): Resultados de la Pregunta 3 (impacto de etiquetas) y decisiones metodológicas.
  * Persona 4 (2,5 min): Resultados de la Pregunta 4 (horas y análisis de texto en reseñas) y conclusiones finales.
