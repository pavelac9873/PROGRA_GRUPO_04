"""
PRÁCTICA: Recolección de datos de videojuegos en Steam (Selenium).

Temática: 20 videojuegos populares de Steam de perfiles distintos (grandes producciones,
indies, simuladores...). Para cada juego se extrae su ficha (precio, valoración,
desarrolladora...), sus etiquetas (ventana flotante que se abre con el botón "+") y una
muestra de reseñas de usuarios, positivas y negativas (que se cargan dinámicamente al
hacer scroll).

Interacción automatizada:
  * Verificación de edad: rellenar el formulario y pulsar "View Page".
  * Banner de cookies: pulsar "Accept all".
  * Etiquetas: pulsar el botón "+", leer la ventana flotante y cerrarla.
  * Reseñas: scroll y espera explícita a que se carguen más.

Salida (carpeta datos/): un CSV por recurso y steam_datos.xlsx con una pestaña por recurso.

Instalación:  pip install -r requirements.txt   (y tener Chrome instalado)
"""
import json
import random
import re
import ssl
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import certifi
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import (ElementClickInterceptedException,
                                        InvalidSessionIdException,
                                        NoSuchElementException,
                                        NoSuchWindowException,
                                        StaleElementReferenceException,
                                        TimeoutException, WebDriverException)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

# ----------------------------------------------------------------------
# CONFIGURACIÓN
# ----------------------------------------------------------------------
JUEGOS = {                       # nombre -> appid de Steam
    "Cyberpunk_2077": 1091500,
    "The_Witcher_3": 292030,
    "Red_Dead_Redemption_2": 1174180,
    "Elden_Ring": 1245620,
    "Baldurs_Gate_3": 1086940,
    "Clair Obscur": 1903340,
    "Brotato": 1942280,
    "Human Fall Flat": 477160,
    "Euro Truck Simulator 2": 227300,
    "PEAK": 3527290,
    "Valheim": 892970,
    "OMORI": 1150690,
    "TCG Card Shop Simulator": 3070070,
    "The Farmer Was Replaced": 2060160,
    "Silksong": 1030300,
    "Slime Rancher": 433340,
    "No Man's Sky": 275850,
    "Terraria": 105600,
    "NieR:Automata™": 524220,
    "OneShot": 420530,
}
# Tipo de estudio de cada juego (los que no están aquí son "Indie")
JUEGOS_AAA = {"Cyberpunk_2077", "The_Witcher_3", "Red_Dead_Redemption_2", "Elden_Ring",
              "Baldurs_Gate_3", "Clair Obscur", "NieR:Automata™"}
RESENAS_POR_JUEGO = 100          # reseñas a recoger por juego (sé amable con el servidor)
IDIOMA_RESENAS = "english"
METODO_RESENAS = "navegador"
PARAMS_TIENDA = "?l=english&cc=es"   # textos en inglés (parsers estables) y precios en euros
FECHA_NACIMIENTO = {"day": "1", "month": "January", "year": "1990"}   # para la verificación de edad
OUT_DIR = Path("datos")
TIMEOUT = 20
HEADLESS = False


# ----------------------------------------------------------------------
# DRIVER Y UTILIDADES DE SELENIUM
# ----------------------------------------------------------------------
def crear_driver():
    opts = webdriver.ChromeOptions()
    opts.add_argument("--window-size=1400,1000")
    opts.add_argument("--lang=en-US")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--disable-search-engine-choice-screen")
    opts.add_argument("--disable-features=Translate,MediaRouter")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    if HEADLESS:
        opts.add_argument("--headless=new")
    return webdriver.Chrome(options=opts)


def pausa(a=2.5, b=5.0):
    """Pausa aleatoria: Steam limita las peticiones a sus páginas de tienda."""
    time.sleep(random.uniform(a, b))


def es_ventana_perdida(e):
    """True si el error indica que Chrome/la pestaña se cerró (hay que reiniciar el driver)."""
    if isinstance(e, (NoSuchWindowException, InvalidSessionIdException)):
        return True
    msg = str(e).lower()
    return any(m in msg for m in ("no such window", "web view not found",
                                  "invalid session id", "target window already closed",
                                  "disconnected", "chrome not reachable"))


def asegurar_ventana(driver):
    """Si la pestaña actual se cerró pero queda otra abierta, cambia a ella.
    Si no queda ninguna, lanza NoSuchWindowException (main reinicia el navegador)."""
    try:
        driver.current_url
        return
    except NoSuchWindowException:
        handles = driver.window_handles
        if not handles:
            raise
        driver.switch_to.window(handles[-1])


def nuevo_driver():
    d = crear_driver()
    fijar_cookies_comunidad(d)
    return d


def captura(driver, nombre_fichero):
    try:
        driver.save_screenshot(nombre_fichero)
    except Exception:
        pass                                          # el navegador ya no existe


def pulsar(driver, el):
    """Scroll hasta el elemento y clic; si algo lo tapa, clic por JavaScript."""
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        el.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", el)


def esperar_clicable(driver, selector, timeout=TIMEOUT):
    return WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))


def cerrar_cookies(driver, timeout=4):
    """Elemento flotante 1: banner de cookies (si aparece)."""
    for sel in ("#acceptAllButton", "#cookiePrefPopup .btn_green_steamui",
                "button[id*='accept']"):
        try:
            pulsar(driver, esperar_clicable(driver, sel, timeout))
            WebDriverWait(driver, timeout).until(
                EC.invisibility_of_element_located((By.CSS_SELECTOR, sel)))
            return True
        except (TimeoutException, StaleElementReferenceException):
            continue
    return False


def pasar_verificacion_edad(driver, timeout=3):
    """Si Steam muestra la verificación de edad, rellena la fecha y pulsa 'View Page'."""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#agegate_box, #ageYear")))
    except TimeoutException:
        return False                                  # este juego no tiene verificación
    for campo, valor in (("ageDay", FECHA_NACIMIENTO["day"]),
                         ("ageMonth", FECHA_NACIMIENTO["month"]),
                         ("ageYear", FECHA_NACIMIENTO["year"])):
        try:
            sel = Select(driver.find_element(By.ID, campo))
            try:
                sel.select_by_visible_text(valor)
            except NoSuchElementException:
                sel.select_by_value(valor)
        except NoSuchElementException:
            pass                                      # algunas versiones solo piden el año
    for sel in ("#view_product_page_btn", "a[onclick*='ViewProductPage']",
                "#agegate_box .btnv6_blue_hoverfade"):
        try:
            pulsar(driver, esperar_clicable(driver, sel, 5))
            break
        except TimeoutException:
            continue
    pausa(1.5, 3)
    asegurar_ventana(driver)
    return True


def fijar_cookies_comunidad(driver):
    """La comunidad de Steam (steamcommunity.com) es otro dominio y pide su propia
    verificación. Se fija la misma fecha de nacimiento mediante las cookies que usa Steam."""
    driver.get("https://steamcommunity.com/")
    for nombre, valor in (("birthtime", "631152001"),            # 1 enero 1990
                          ("lastagecheckage", "1-0-1990"),
                          ("mature_content", "1")):
        driver.add_cookie({"name": nombre, "value": valor, "path": "/"})


def pasar_puerta_contenido(driver, timeout=3):
    """Pantalla 'THIS GAME CONTAINS CONTENT YOU HAVE ASKED NOT TO SEE': pulsa 'Continue'."""
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: "contains content you have asked not to see"
            in d.find_element(By.TAG_NAME, "body").text.lower())
    except TimeoutException:
        return False                                   # no hay puerta
    for el in driver.find_elements(By.CSS_SELECTOR, "a, button, input[type='submit'], [role='button']"):
        try:
            texto = (el.text or el.get_attribute("value") or "").strip().lower()
            if texto in ("continue", "view page", "view community hub") and el.is_displayed():
                pulsar(driver, el)
                pausa(1.5, 3)
                return True
        except StaleElementReferenceException:
            continue
    return False


def preparar_pagina(driver, url, selector_listo):
    """Abre la URL, gestiona cookies/edad y espera a que aparezca el contenido."""
    asegurar_ventana(driver)
    driver.get(url)
    pasar_verificacion_edad(driver)
    pasar_puerta_contenido(driver)
    asegurar_ventana(driver)
    cerrar_cookies(driver)
    WebDriverWait(driver, TIMEOUT).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, selector_listo)))


def abrir_etiquetas(driver):
    """Pulsa el botón '+' de las etiquetas, lee la ventana flotante y la cierra."""
    try:
        boton = esperar_clicable(driver, ".app_tag.add_button", timeout=8)
    except TimeoutException:
        return ""                                     # no hay botón: las etiquetas ya son todas
    pulsar(driver, boton)
    modal = WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, ".newmodal")))
    html = modal.get_attribute("outerHTML")
    try:
        pulsar(driver, esperar_clicable(driver, ".newmodal_close", timeout=5))
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.CSS_SELECTOR, ".newmodal")))
    except TimeoutException:
        driver.execute_script("document.querySelectorAll('.newmodal, .newmodal_background')"
                              ".forEach(e => e.remove());")
    return html


def pulsar_ver_mas(driver):
    """Botón 'See More Content' que Steam muestra a veces en lugar de cargar al hacer scroll."""
    for el in driver.find_elements(By.CSS_SELECTOR, "#GetMoreContentBtn a, #GetMoreContentBtn"):
        try:
            if el.is_displayed():
                pulsar(driver, el)
                return True
        except StaleElementReferenceException:
            continue
    return False


def cargar_resenas(driver, objetivo, intentos=3):
    """Scroll (y botón 'ver más' si aparece) hasta tener 'objetivo' reseñas.
    Tras cada scroll, espera (WebDriverWait) a que el número de tarjetas aumente."""
    css = ".apphub_Card"
    fallos = 0
    while fallos < intentos:
        n = len(driver.find_elements(By.CSS_SELECTOR, css))
        if n >= objetivo:
            break
        driver.execute_script("window.scrollBy(0, -400);")           # pequeño scroll hacia arriba
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        pulsar_ver_mas(driver)
        try:
            WebDriverWait(driver, 10).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, css)) > n)
            fallos = 0
        except TimeoutException:
            fallos += 1
        pausa(0.5, 1.5)
    return driver.page_source


def recoger_resenas(driver, nombre, appid, objetivo):
    """Reseñas con el navegador, en la comunidad de Steam: la mitad de las reseñas
    positivas mejor valoradas y la mitad de las negativas mejor valoradas (si solo se
    cogen las más valoradas, casi todas son positivas y no se pueden comparar).
    l=english fuerza la interfaz en inglés: si no, Steam usa el idioma del navegador
    ('Recomendado', 'Publicada:'...) y los parsers no reconocen los textos."""
    partes = []
    for pagina in ("positivereviews", "negativereviews"):
        url = (f"https://steamcommunity.com/app/{appid}/{pagina}/"
               f"?browsefilter=toprated&filterLanguage={IDIOMA_RESENAS}&l=english")
        preparar_pagina(driver, url, ".apphub_Card")
        html = cargar_resenas(driver, objetivo // 2)
        partes.append(parsear_resenas(html, nombre, appid, objetivo // 2))
        pausa()
    return pd.concat(partes, ignore_index=True)

# ----------------------------------------------------------------------
# PARSERS (reciben HTML; no dependen de Selenium, por eso son fáciles de probar)
# ----------------------------------------------------------------------
def a_numero(texto):
    """'1,234.5' -> 1234.5 ; '4,567' -> 4567 ; '29,99€' -> 29.99 ; None si no hay número."""
    if not texto:
        return None
    t = texto.replace("--", "00")                     # Steam escribe '4,--€' si no hay céntimos
    t = re.sub(r"[^\d,.\-]", "", t)
    if not t:
        return None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):               # 1.234,56 (formato europeo)
            t = t.replace(".", "").replace(",", ".")
        else:                                         # 1,234.56
            t = t.replace(",", "")
    elif "," in t:
        if re.fullmatch(r"-?\d{1,3}(,\d{3})+", t):    # 4,567 -> miles
            t = t.replace(",", "")
        else:                                         # 29,99 -> decimal
            t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def _txt(el):
    return el.get_text(" ", strip=True) if el else None

def a_fecha(texto):
    """Fechas de Steam en inglés -> 'AAAA-MM-DD' (None si no se reconoce).
    Admite '9 Dec, 2020', 'Dec 9, 2020', '19 January, 2023', 'January 19, 2023'
    y las de este año, que Steam escribe sin año ('October 20', '20 October')."""
    if not texto:
        return None
    t = re.sub(r"\s+", " ", texto.replace("Posted:", "")).strip().rstrip(".")
    t = re.sub(r"\s*,\s*", ", ", t)
    hoy = datetime.now()
    if t.lower() in ("today", "yesterday"):                # reseñas muy recientes
        dia = hoy if t.lower() == "today" else hoy - timedelta(days=1)
        return dia.strftime("%Y-%m-%d")
    for fmt in ("%d %b, %Y", "%b %d, %Y", "%d %B, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(t, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    for fmt in ("%B %d", "%d %B", "%b %d", "%d %b"):     # sin año -> año actual
        try:
            return datetime.strptime(f"{t} {hoy.year}", fmt + " %Y").strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def nombre_seguro(nombre):
    """Nombre válido para ficheros y pestañas de Excel: "No Man's Sky" -> "No_Man_s_Sky"."""
    return re.sub(r"[^A-Za-z0-9]+", "_", nombre).strip("_")


def parsear_precio(compra):
    """Precios de un bloque de compra -> (precio normal, precio actual, % de descuento).
    Con rebaja, el precio normal es el tachado (.discount_original_price) y el actual el
    destacado (.discount_final_price). Sin rebaja, los dos son iguales y el descuento 0."""
    final = compra.select_one(".discount_final_price") or compra.select_one(".game_purchase_price")
    texto = _txt(final) or ""
    actual = 0.0 if "free" in texto.lower() else a_numero(texto)
    normal = a_numero(_txt(compra.select_one(".discount_original_price")))
    pct = a_numero(_txt(compra.select_one(".discount_pct")))
    pct = abs(pct) if pct else 0.0                    # "-70%" -> 70.0
    if normal is None:                                # no hay precio tachado
        if pct and actual is not None and pct < 100:  # hay rebaja: se calcula (aproximado)
            normal = round(actual / (1 - pct / 100), 2)
        else:
            normal = actual
    elif not pct and actual is not None and normal > actual:
        pct = float(round((1 - actual / normal) * 100))
    return normal, actual, pct


def parsear_ficha(html, nombre, appid):
    s = BeautifulSoup(html, "lxml")
    fecha_txt = _txt(s.select_one(".release_date .date"))
    ficha = {"juego": nombre, "appid": appid,
             "titulo": _txt(s.select_one("#appHubAppName")),
             "fecha_lanzamiento": a_fecha(fecha_txt) or fecha_txt,
             "desarrolladora": _txt(s.select_one("#developers_list a")),
             "Tipo_Estudio": "AAA" if nombre in JUEGOS_AAA else "Indie",
             # solo los géneros de la ficha (no las migas de pan "RPG Games > ...")
             "generos": ", ".join(a.get_text(strip=True)
                                  for a in s.select("#genresAndManufacturer a[href*='/genre/']")) or None}
    # Precio del juego base. Se saltan los bloques sin precio (p. ej. "Download demo") y los
    # packs: se busca el bloque "Buy <título del juego>"; si no existe, el primero que no sea
    # un pack. (El título de cada bloque es un <h1> o <h2>; los packs van dentro de un
    # contenedor con el atributo data-ds-bundleid.)
    bloques = [b for b in s.select(".game_area_purchase_game")
               if b.select_one(".discount_final_price, .game_purchase_price")]
    titulo = (ficha["titulo"] or "").lower()
    compra = (next((b for b in bloques if (limpiar_texto(_txt(b.select_one("h1, h2"))) or "").lower()
                    in (f"buy {titulo}", f"play {titulo}")), None)
              or next((b for b in bloques if not b.has_attr("data-ds-bundleid")
                       and not b.find_parent(attrs={"data-ds-bundleid": True})), None)
              or (bloques[0] if bloques else s))
    print(f"[{nombre}] precio leído del bloque: {_txt(compra.select_one('h1, h2'))}")
    (ficha["precio_normal_eur"], ficha["precio_actual_eur"],
     ficha["descuento_pct"]) = parsear_precio(compra)
    # Valoración: primera fila = reseñas recientes, segunda = todas
    filas = s.select("#userReviews .user_reviews_summary_row")
    for etiqueta, fila in zip(("recientes", "globales"), filas):
        resumen = _txt(fila.select_one(".game_review_summary"))
        tooltip = fila.get("data-tooltip-html", "")
        m = re.search(r"(\d+)%\s+of the\s+([\d,\.]+)", tooltip)
        ficha[f"valoracion_{etiqueta}"] = resumen
        ficha[f"pct_positivo_{etiqueta}"] = int(m.group(1)) if m else None   # siempre 0-100
        ficha[f"n_resenas_{etiqueta}"] = int(a_numero(m.group(2))) if m else None
    return ficha

def parsear_etiquetas(html_visible, html_modal, nombre, appid):
    """Etiquetas de la página + las de la ventana flotante (sin duplicados, con su orden)."""
    etiquetas = []
    for h in (html_modal, html_visible):
        if not h:
            continue
        s = BeautifulSoup(h, "lxml")
        for a in s.select("a.app_tag"):
            t = a.get_text(strip=True)
            if t and t != "+" and t not in etiquetas:
                etiquetas.append(t)
    return [{"juego": nombre, "appid": appid, "posicion": i + 1, "etiqueta": t}
            for i, t in enumerate(etiquetas)]


def limpiar_texto(t):
    return re.sub(r"\s+", " ", t).strip() if t else None


def parsear_resenas(html, nombre, appid, maximo):
    s = BeautifulSoup(html, "lxml")
    filas = []
    for card in s.select(".apphub_Card")[:maximo]:
        ayuda = _txt(card.select_one(".found_helpful")) or ""
        util = re.search(r"([\d,]+)\s+(?:people|person) found this review helpful", ayuda)
        gracioso = re.search(r"([\d,]+)\s+(?:people|person) found this review funny", ayuda)
        contenido = card.select_one(".apphub_CardTextContent")
        fecha = card.select_one(".date_posted")
        texto_fecha = _txt(fecha)
        texto = None
        if contenido:
            # quitar del texto la fecha y avisos como "Product received for free"
            for extra in contenido.select(".date_posted, .received_compensation, .early_access_review"):
                extra.extract()
            texto = limpiar_texto(contenido.get_text(" ", strip=True))
        horas = a_numero((_txt(card.select_one(".hours")) or "").split(" hrs")[0])
        filas.append({
            "juego": nombre, "appid": appid,
            "recomendacion": (_txt(card.select_one(".title")) or "").lower().startswith("recommended"),
            "horas_jugadas": horas,
            "fecha_publicacion": a_fecha(texto_fecha),
            "votos_util": int(a_numero(util.group(1))) if util else 0,
            "votos_gracioso": int(a_numero(gracioso.group(1))) if gracioso else 0,
            "texto": texto,
        })
    return pd.DataFrame(filas)

def resenas_api(appid, nombre, objetivo, idioma=IDIOMA_RESENAS):
    """Respaldo: reseñas desde el servicio JSON que usa la propia web de Steam (hasta 100
    por petición, paginando con el cursor). Igual que con el navegador: mitad positivas
    y mitad negativas, las más útiles primero."""
    filas = []
    for tipo in ("positive", "negative"):
        cursor, vistos, n_tipo = "*", set(), 0
        while n_tipo < objetivo // 2:
            url = (f"https://store.steampowered.com/appreviews/{appid}?json=1&filter=all"
                   f"&language={idioma}&review_type={tipo}&purchase_type=all&num_per_page=100"
                   f"&cursor={urllib.parse.quote(cursor)}")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            ctx = ssl.create_default_context(cafile=certifi.where())   # evita fallos de certificados
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                datos = json.loads(r.read().decode("utf-8"))
            reviews = datos.get("reviews", [])
            nuevo_cursor = datos.get("cursor")
            if not reviews or not nuevo_cursor or nuevo_cursor in vistos:
                break
            vistos.add(nuevo_cursor)
            cursor = nuevo_cursor
            for rv in reviews[:objetivo // 2 - n_tipo]:
                autor = rv.get("author", {})
                filas.append({
                    "juego": nombre, "appid": appid,
                    "recomendacion": bool(rv.get("voted_up")),
                    "horas_jugadas": round(autor.get("playtime_forever", 0) / 60, 1),
                    "fecha_publicacion": datetime.fromtimestamp(
                        rv.get("timestamp_created", 0)).strftime("%Y-%m-%d"),
                    "votos_util": int(rv.get("votes_up", 0)),
                    "votos_gracioso": int(rv.get("votes_funny", 0)),
                    "texto": limpiar_texto(rv.get("review")),
                })
                n_tipo += 1
            pausa(1, 2)
    return pd.DataFrame(filas)


# ----------------------------------------------------------------------
# PROGRAMA PRINCIPAL
# ----------------------------------------------------------------------
def main():
    OUT_DIR.mkdir(exist_ok=True)
    driver = nuevo_driver()
    fichas, etiquetas, resenas = [], [], {}
    try:
        for nombre, appid in JUEGOS.items():
            print(f"[{nombre}] ficha y etiquetas...")
            for intento in (1, 2):                        # 2.º intento con navegador nuevo
                try:
                    preparar_pagina(driver, f"https://store.steampowered.com/app/{appid}/{PARAMS_TIENDA}",
                                    "#appHubAppName")
                    html_modal = abrir_etiquetas(driver)          # botón "+" y ventana flotante
                    html_pagina = driver.page_source
                    fichas.append(parsear_ficha(html_pagina, nombre, appid))
                    tags = parsear_etiquetas(html_pagina, html_modal, nombre, appid)
                    etiquetas += tags
                    print(f"[{nombre}] ficha OK, {len(tags)} etiquetas")
                    break
                except Exception as e:
                    print(f"[{nombre}] ERROR en la ficha (intento {intento}): {type(e).__name__}: {e}"[:300])
                    if es_ventana_perdida(e) and intento == 1:
                        print(f"[{nombre}] el navegador se cerró; lo reinicio y reintento")
                        try:
                            driver.quit()
                        except Exception:
                            pass
                        driver = nuevo_driver()
                        continue
                    captura(driver, f"error_ficha_{nombre_seguro(nombre)}.png")
                    break
            pausa()

            print(f"[{nombre}] reseñas...")
            df, origen = None, ""
            metodos = ["navegador", "api"] if METODO_RESENAS == "navegador" else ["api", "navegador"]
            for metodo in metodos:                        # el segundo método solo si falla el primero
                try:
                    if metodo == "navegador":
                        if not _driver_vivo(driver):
                            driver = nuevo_driver()
                        df = recoger_resenas(driver, nombre, appid, RESENAS_POR_JUEGO)
                        origen = "navegador (scroll + esperas)"
                    else:
                        df = resenas_api(appid, nombre, RESENAS_POR_JUEGO)
                        origen = "servicio JSON de Steam"
                    if df.empty:
                        raise ValueError("no se obtuvo ninguna reseña")
                    break
                except Exception as e:
                    print(f"[{nombre}] reseñas por {metodo} fallaron: {type(e).__name__}: {e}"[:300])
                    if metodo == "navegador":
                        captura(driver, f"error_resenas_{nombre_seguro(nombre)}.png")
                    df = None
            if df is not None:
                resenas[nombre] = df
                print(f"[{nombre}] {len(df)} reseñas ({origen})")
            if not _driver_vivo(driver):
                driver = nuevo_driver()
            pausa()
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    recursos = {"fichas_juegos": pd.DataFrame(fichas),
                "etiquetas_juegos": pd.DataFrame(etiquetas)}
    recursos.update({f"resenas_{nombre_seguro(n)}": df for n, df in resenas.items()})
    recursos = {k: v for k, v in recursos.items() if not v.empty}
    for nombre, df in recursos.items():
        df.to_csv(OUT_DIR / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(OUT_DIR / "steam_datos.xlsx") as writer:
        for nombre, df in recursos.items():
            df.to_excel(writer, sheet_name=nombre[:31], index=False)
    print(f"Listo: {len(recursos)} recursos en la carpeta {OUT_DIR}/")


def _driver_vivo(driver):
    try:
        driver.current_url
        return True
    except Exception:
        return False


if __name__ == "__main__":
    main()
