"""
PRÁCTICA: Recolección de datos de videojuegos en Steam (Selenium).

Para cada juego se extrae:
  * Steam Store     -> ficha (precio normal sin descuento, precio actual, valoración, desarrolladora...)
                       y TODAS sus etiquetas (ventana flotante que se abre con el botón "+").
  * Steam Community -> muestra de reseñas de usuarios (servicio JSON de Steam; si falla,
                       scroll con el navegador), con las HORAS JUGADAS de cada autor.
  * SteamDB         -> precio mínimo histórico (Lowest Recorded Price en euros).

Uso:
  python steam_scraper.py                                  # los 20 juegos de la lista JUEGOS
  python steam_scraper.py --input steam_datos_new.xlsx     # los juegos de la hoja fichas_juegos
  python steam_scraper.py --tanda 7                        # de 7 en 7; repite hasta completar los 20
  python steam_scraper.py --juegos Terraria Valheim        # solo esos (rehace y fusiona)
Opciones: --max-resenas N, --out CARPETA, --headless, --sin-steamdb, --rehacer,
          --perfil CARPETA, --conectar PUERTO (Chrome ya abierto con --remote-debugging-port)

Salida (carpeta datos/): un CSV por recurso, resenas_todas.csv y steam_datos.xlsx con una
pestaña por recurso.
"""
import argparse
import json
import random
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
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
                                        TimeoutException)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

# ----------------------------------------------------------------------
# CONFIGURACIÓN
# ----------------------------------------------------------------------
# Lista por defecto (se usa cuando NO se pasa --input): los 20 juegos del proyecto.
# nombre -> appid de Steam
JUEGOS = {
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
# Clasificación manual AAA / Indie (columna Tipo_Estudio)
TIPO_ESTUDIO = {
    "Cyberpunk_2077": "AAA", "The_Witcher_3": "AAA", "Red_Dead_Redemption_2": "AAA",
    "Elden_Ring": "AAA", "Baldurs_Gate_3": "AAA", "Clair Obscur": "AAA", "NieR:Automata™": "AAA",
    "Brotato": "Indie", "Human Fall Flat": "Indie", "Euro Truck Simulator 2": "Indie",
    "PEAK": "Indie", "Valheim": "Indie", "OMORI": "Indie", "TCG Card Shop Simulator": "Indie",
    "The Farmer Was Replaced": "Indie", "Silksong": "Indie", "Slime Rancher": "Indie",
    "No Man's Sky": "Indie", "Terraria": "Indie", "OneShot": "Indie",
}
RESENAS_POR_JUEGO = 100
IDIOMA_RESENAS = "english"
PARAMS_TIENDA = "?l=english&cc=es"
FECHA_NACIMIENTO = {"day": "1", "month": "January", "year": "1990"}
OUT_DIR = Path("datos")
TIMEOUT = 20
HEADLESS = False
USAR_STEAMDB = True
PERFIL_CHROME = Path("chrome_perfil")
PUERTO_DEPURACION = None
ESPERA_CLOUDFLARE = 180

PRECIOS_FALLBACK_EUR = {
    "eurotrucksimulator2": (19.99, 19.99),
    "slimerancher": (18.99, 18.99),
}

COLUMNAS_FICHA = [
    "juego", "appid", "titulo", "fecha_lanzamiento", "desarrolladora", "Tipo_Estudio", "generos",
    "precio_normal_eur", "precio_actual_eur", "precio_minimo_historico_eur",
    "valoracion_recientes", "pct_positivo_recientes", "n_resenas_recientes",
    "valoracion_globales", "pct_positivo_globales", "n_resenas_globales",
]
COLUMNAS_RESENAS = [
    "juego", "appid", "recomendacion", "horas_jugadas", "fecha_publicacion",
    "votos_util", "votos_gracioso", "texto",
]


# ----------------------------------------------------------------------
# DRIVER Y UTILIDADES DE SELENIUM
# ----------------------------------------------------------------------
def crear_driver():
    opts = webdriver.ChromeOptions()
    if PUERTO_DEPURACION:
        opts.add_experimental_option("debuggerAddress", f"127.0.0.1:{PUERTO_DEPURACION}")
        return webdriver.Chrome(options=opts)
    if PERFIL_CHROME:
        opts.add_argument(f"--user-data-dir={Path(PERFIL_CHROME).resolve()}")
    opts.add_argument("--window-size=1400,1000")
    opts.add_argument("--lang=en-US")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--disable-search-engine-choice-screen")
    opts.add_argument("--disable-features=Translate,MediaRouter")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    if HEADLESS:
        opts.add_argument("--headless=new")
    return webdriver.Chrome(options=opts)


def pausa(a=2.5, b=5.0):
    time.sleep(random.uniform(a, b))


def es_ventana_perdida(e):
    if isinstance(e, (NoSuchWindowException, InvalidSessionIdException)):
        return True
    msg = str(e).lower()
    return any(m in msg for m in (
        "no such window", "web view not found", "invalid session id",
        "target window already closed", "disconnected", "chrome not reachable"
    ))


def asegurar_ventana(driver):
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
        pass


def pulsar(driver, el):
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        el.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", el)


def esperar_clicable(driver, selector, timeout=TIMEOUT):
    return WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
    )


def cerrar_cookies(driver, timeout=4):
    for sel in ("#acceptAllButton", "#cookiePrefPopup .btn_green_steamui", "button[id*='accept']"):
        try:
            pulsar(driver, esperar_clicable(driver, sel, timeout))
            WebDriverWait(driver, timeout).until(
                EC.invisibility_of_element_located((By.CSS_SELECTOR, sel))
            )
            return True
        except (TimeoutException, StaleElementReferenceException):
            continue
    return False


def pasar_verificacion_edad(driver, timeout=3):
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "#agegate_box, #ageYear"))
        )
    except TimeoutException:
        return False
    for campo, valor in (
        ("ageDay", FECHA_NACIMIENTO["day"]),
        ("ageMonth", FECHA_NACIMIENTO["month"]),
        ("ageYear", FECHA_NACIMIENTO["year"]),
    ):
        try:
            sel = Select(driver.find_element(By.ID, campo))
            try:
                sel.select_by_visible_text(valor)
            except NoSuchElementException:
                sel.select_by_value(valor)
        except NoSuchElementException:
            pass
    for sel in (
        "#view_product_page_btn",
        "a[onclick*='ViewProductPage']",
        "#agegate_box .btnv6_blue_hoverfade",
    ):
        try:
            pulsar(driver, esperar_clicable(driver, sel, 5))
            break
        except TimeoutException:
            continue
    pausa(1.5, 3)
    asegurar_ventana(driver)
    return True


def fijar_cookies_comunidad(driver):
    driver.get("https://steamcommunity.com/")
    for nombre, valor in (
        ("birthtime", "631152001"),
        ("lastagecheckage", "1-0-1990"),
        ("mature_content", "1"),
        ("wants_mature_content", "1"),
        ("Steam_Language", "english"),
    ):
        try:
            driver.add_cookie({"name": nombre, "value": valor, "path": "/"})
        except Exception:
            pass


def pasar_puerta_contenido(driver, timeout=3):
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: "contains content you have asked not to see"
            in d.find_element(By.TAG_NAME, "body").text.lower()
        )
    except TimeoutException:
        return False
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
    asegurar_ventana(driver)
    driver.get(url)
    pasar_verificacion_edad(driver)
    pasar_puerta_contenido(driver)
    asegurar_ventana(driver)
    cerrar_cookies(driver)
    WebDriverWait(driver, TIMEOUT).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, selector_listo))
    )


def hay_verificacion(driver):
    try:
        titulo = driver.title.lower()
        if any(m in titulo for m in ("just a moment", "attention required", "un momento")):
            return True
        cuerpo = driver.find_element(By.TAG_NAME, "body").text.lower()[:600]
        return any(m in cuerpo for m in (
            "verify you are human", "performing security verification",
            "verifying you are human", "checking your browser"
        ))
    except Exception:
        return False


def esperar_cloudflare(driver, max_s=None):
    max_s = max_s or ESPERA_CLOUDFLARE
    t0, avisado = time.time(), False
    while time.time() - t0 < max_s:
        if not hay_verificacion(driver):
            if avisado:
                print("    verificación superada")
                pausa(1, 2)
            return True
        if not avisado:
            print(
                "    >>> Cloudflare pide verificación: resuélvela en la ventana de Chrome "
                f"(espero hasta {max_s} s)"
            )
            avisado = True
        time.sleep(2)
    return False


def cerrar_cookies_generico(driver):
    for xp in (
        "//button[contains(translate(., 'ACEPTAR', 'aceptar'), 'accept')]",
        "//button[contains(translate(., 'AGREE', 'agree'), 'agree')]",
        "//button[contains(translate(., 'CONSENT', 'consent'), 'consent')]",
        "//a[contains(translate(., 'ACCEPT', 'accept'), 'accept all')]",
    ):
        try:
            for el in driver.find_elements(By.XPATH, xp):
                if el.is_displayed():
                    pulsar(driver, el)
                    pausa(0.5, 1)
                    return True
        except Exception:
            continue
    return False


def abrir_etiquetas(driver):
    try:
        boton = esperar_clicable(driver, ".app_tag.add_button", timeout=8)
    except TimeoutException:
        return ""
    pulsar(driver, boton)
    modal = WebDriverWait(driver, TIMEOUT).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, ".newmodal"))
    )
    html = modal.get_attribute("outerHTML")
    try:
        pulsar(driver, esperar_clicable(driver, ".newmodal_close", timeout=5))
        WebDriverWait(driver, 5).until(
            EC.invisibility_of_element_located((By.CSS_SELECTOR, ".newmodal"))
        )
    except TimeoutException:
        driver.execute_script(
            "document.querySelectorAll('.newmodal, .newmodal_background').forEach(e => e.remove());"
        )
    return html


def cargar_resenas(driver, objetivo, intentos=3):
    css = ".apphub_Card"
    fallos = 0
    while fallos < intentos:
        n = len(driver.find_elements(By.CSS_SELECTOR, css))
        if n >= objetivo:
            break
        driver.execute_script("window.scrollBy(0, -400);")
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        try:
            WebDriverWait(driver, 10).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, css)) > n
            )
            fallos = 0
        except TimeoutException:
            fallos += 1
    return driver.page_source


def recoger_resenas(driver, nombre, appid, objetivo):
    url = (
        f"https://steamcommunity.com/app/{appid}/reviews/"
        f"?browsefilter=toprated&snr=1_5_100010_&filterLanguage={IDIOMA_RESENAS}"
    )
    preparar_pagina(driver, url, ".apphub_Card")
    html = cargar_resenas(driver, objetivo)
    return parsear_resenas(html, nombre, appid, objetivo)


# ----------------------------------------------------------------------
# PARSERS
# ----------------------------------------------------------------------
def a_numero(texto):
    if not texto:
        return None
    t = re.sub(r"[^\d,.\-]", "", texto)
    if not t:
        return None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        if re.fullmatch(r"-?\d{1,3}(,\d{3})+", t):
            t = t.replace(",", "")
        else:
            t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def precio_a_eur(texto):
    if not texto:
        return None
    if re.search(r"free|gratis", texto, re.I):
        return 0.0
    m = re.search(r"\d[\d.,]*\d|\d", texto)
    return a_numero(m.group()) if m else None


def _txt(el):
    return el.get_text(" ", strip=True) if el else None


def _clave(nombre):
    return re.sub(r"[^a-z0-9]", "", str(nombre).lower())


def _extraer_precios_steam(s):
    area = s.select_one("#game_area_purchase") or s
    for cont in (
        area.select_one(".game_purchase_action"),
        area.select_one(".game_area_purchase_game"),
        area,
    ):
        if not cont:
            continue
        orig_el = cont.select_one(".discount_original_price")
        final_el = cont.select_one(".discount_final_price")
        base_el = cont.select_one(".game_purchase_price.price, .game_purchase_price")

        if orig_el and final_el:
            p_normal = precio_a_eur(_txt(orig_el))
            p_actual = precio_a_eur(_txt(final_el))
            if p_normal is not None and p_actual is not None:
                return p_normal, p_actual

        if base_el:
            p_base = precio_a_eur(_txt(base_el))
            if p_base is not None:
                return p_base, p_base

        if final_el:
            p_actual = precio_a_eur(_txt(final_el))
            if p_actual is not None:
                return p_actual, p_actual

    return None, None


def parsear_ficha(html, nombre, appid):
    s = BeautifulSoup(html, "lxml")
    enlaces_genero = (
        s.select("#genresAndManufacturer a[href*='/genre/']")
        or s.select("a[href*='/genre/']")
    )
    generos = list(dict.fromkeys(
        a.get_text(strip=True) for a in enlaces_genero if a.get_text(strip=True)
    ))
    ficha = {
        "juego": nombre,
        "appid": appid,
        "titulo": _txt(s.select_one("#appHubAppName")),
        "fecha_lanzamiento": _txt(s.select_one(".release_date .date")),
        "desarrolladora": _txt(s.select_one("#developers_list a")),
        "generos": ", ".join(generos) or None,
    }

    p_normal, p_actual = _extraer_precios_steam(s)
    if (p_normal is None or p_actual is None) and _clave(nombre) in PRECIOS_FALLBACK_EUR:
        fb_normal, fb_actual = PRECIOS_FALLBACK_EUR[_clave(nombre)]
        p_normal = p_normal if p_normal is not None else fb_normal
        p_actual = p_actual if p_actual is not None else fb_actual

    ficha["precio_normal_eur"] = p_normal
    ficha["precio_actual_eur"] = p_actual

    filas = s.select("#userReviews .user_reviews_summary_row")
    for etiqueta, fila in zip(("recientes", "globales"), filas):
        resumen = _txt(fila.select_one(".game_review_summary"))
        tooltip = fila.get("data-tooltip-html", "")
        m = re.search(r"(\d+)%\s+of the\s+([\d,\.]+)", tooltip)
        ficha[f"valoracion_{etiqueta}"] = resumen
        ficha[f"pct_positivo_{etiqueta}"] = int(m.group(1)) if m else None
        ficha[f"n_resenas_{etiqueta}"] = int(a_numero(m.group(2))) if m else None
    return ficha


def parsear_etiquetas(html_visible, html_modal, nombre, appid):
    etiquetas = []
    for h in (html_modal, html_visible):
        if not h:
            continue
        s = BeautifulSoup(h, "lxml")
        for a in s.select("a.app_tag"):
            t = a.get_text(strip=True)
            if t and t != "+" and t not in etiquetas:
                etiquetas.append(t)
    return [
        {"juego": nombre, "appid": appid, "posicion": i + 1, "etiqueta": t}
        for i, t in enumerate(etiquetas)
    ]


def limpiar_texto(t):
    return re.sub(r"\s+", " ", t).strip() if t else None


def parsear_resenas(html, nombre, appid, maximo):
    s = BeautifulSoup(html, "lxml")
    filas = []
    for card in s.select(".apphub_Card")[:maximo]:
        ayuda = _txt(card.select_one(".found_helpful")) or ""
        util = re.search(r"([\d,]+)\s+people? found this review helpful", ayuda)
        gracioso = re.search(r"([\d,]+)\s+people? found this review funny", ayuda)
        contenido = card.select_one(".apphub_CardTextContent")
        fecha = card.select_one(".date_posted")
        texto = None
        if contenido:
            if fecha:
                fecha.extract()
            texto = limpiar_texto(contenido.get_text(" ", strip=True))
        horas = a_numero((_txt(card.select_one(".hours")) or "").split(" hrs")[0])
        filas.append({
            "juego": nombre,
            "appid": appid,
            "recomendacion": (_txt(card.select_one(".title")) or "").lower().startswith("recommended"),
            "horas_jugadas": horas,
            "fecha_publicacion": limpiar_texto(_txt(fecha).replace("Posted:", "")) if fecha else None,
            "votos_util": int(a_numero(util.group(1))) if util else 0,
            "votos_gracioso": int(a_numero(gracioso.group(1))) if gracioso else 0,
            "texto": texto,
        })
    return pd.DataFrame(filas, columns=COLUMNAS_RESENAS)


def resenas_api(appid, nombre, objetivo, idioma=IDIOMA_RESENAS):
    filas, cursor, vistos = [], "*", set()
    while len(filas) < objetivo:
        url = (
            f"https://store.steampowered.com/appreviews/{appid}?json=1&filter=all"
            f"&language={idioma}&review_type=all&purchase_type=all&num_per_page=100"
            f"&cursor={urllib.parse.quote(cursor)}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        ctx = ssl.create_default_context(cafile=certifi.where())
        with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
            datos = json.loads(r.read().decode("utf-8"))
        reviews = datos.get("reviews", [])
        nuevo_cursor = datos.get("cursor")
        if not reviews or not nuevo_cursor or nuevo_cursor in vistos:
            break
        vistos.add(nuevo_cursor)
        cursor = nuevo_cursor
        for rv in reviews:
            autor = rv.get("author", {})
            filas.append({
                "juego": nombre,
                "appid": appid,
                "recomendacion": bool(rv.get("voted_up")),
                "horas_jugadas": round(autor.get("playtime_forever", 0) / 60, 1),
                "fecha_publicacion": datetime.fromtimestamp(
                    rv.get("timestamp_created", 0)
                ).strftime("%Y-%m-%d"),
                "votos_util": int(rv.get("votes_up", 0)),
                "votos_gracioso": int(rv.get("votes_funny", 0)),
                "texto": limpiar_texto(rv.get("review")),
            })
        pausa(1, 2)
    return pd.DataFrame(filas[:objetivo], columns=COLUMNAS_RESENAS)


_RE_PRECIO_EUR = re.compile(r"(\d[\d.,]*)\s*€|€\s*(\d[\d.,]*)")
_RE_PCT = re.compile(r"-?\s*\d+(?:[.,]\d+)?\s*%")
def parsear_steamdb_precio(celdas):
    """Extrae el precio mínimo histórico en euros ignorando el porcentaje (ej. '-70% 17,99€' -> 17.99)."""
    for celda in reversed(celdas or ()):
        if m_eur := _RE_PRECIO_EUR.search(celda):
            if (val := a_numero(m_eur.group(1) or m_eur.group(2))) is not None:
                return val
        if (val := precio_a_eur(_RE_PCT.sub("", celda))) is not None:
            return val
    return None

# ----------------------------------------------------------------------
# FUENTE EXTERNA (SteamDB - Lowest Recorded Price)
# ----------------------------------------------------------------------
def scrape_steamdb(driver, appid):
    driver.get(f"https://steamdb.info/app/{appid}/")
    if not esperar_cloudflare(driver):
        raise TimeoutException("SteamDB: Cloudflare no se resolvió (prueba sin --headless)")
    cerrar_cookies_generico(driver)
    WebDriverWait(driver, TIMEOUT).until(EC.presence_of_element_located((By.TAG_NAME, "table")))

    for cc in ("es", "eu"):
        filas = driver.find_elements(By.CSS_SELECTOR, f'tr[data-cc="{cc}"]')
        if filas:
            celdas = [
                td.get_attribute("textContent").strip()
                for td in filas[0].find_elements(By.TAG_NAME, "td")
            ]
            return {"precio_minimo_historico_eur": parsear_steamdb_precio(celdas)}

    for tr in driver.find_elements(By.CSS_SELECTOR, "table tr"):
        txt_fila = tr.get_attribute("textContent") or ""
        if "Euro" in txt_fila and "€" in txt_fila:
            celdas = [
                td.get_attribute("textContent").strip()
                for td in tr.find_elements(By.TAG_NAME, "td")
            ]
            val = parsear_steamdb_precio(celdas)
            if val is not None:
                return {"precio_minimo_historico_eur": val}

    return {"precio_minimo_historico_eur": None}


def intentar(driver, nombre, fn, *args):
    try:
        return fn(driver, *args), driver
    except Exception as e:
        print(f"    [!] {nombre} falló: {type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
        if es_ventana_perdida(e) or not _driver_vivo(driver):
            try:
                driver.quit()
            except Exception:
                pass
            driver = nuevo_driver()
        return None, driver


# ----------------------------------------------------------------------
# PROGRAMA PRINCIPAL
# ----------------------------------------------------------------------
def slug_hoja(juego):
    s = re.sub(r"[^A-Za-z0-9_]+", "_", juego).strip("_")
    return ("resenas_" + s)[:31]


def leer_juegos(ruta, filtro):
    tipos = {}
    if ruta:
        df = pd.read_excel(ruta, sheet_name="fichas_juegos")
        juegos = {str(r["juego"]): int(r["appid"]) for _, r in df.iterrows()}
        if "Tipo_Estudio" in df.columns:
            tipos = {str(r["juego"]): r["Tipo_Estudio"] for _, r in df.iterrows()}
    else:
        juegos = dict(JUEGOS)
        tipos = dict(TIPO_ESTUDIO)
    orden = list(juegos)
    if filtro:
        pats = [p.lower() for p in filtro]
        juegos = {n: a for n, a in juegos.items() if any(p in n.lower() for p in pats)}
    return juegos, tipos, orden


def _limpia(v):
    return None if pd.isna(v) else v


def cargar_previo(ruta):
    if ruta.exists():
        try:
            return pd.read_excel(ruta, sheet_name=None)
        except Exception as e:
            print(f"[!] No pude leer {ruta.name} ({type(e).__name__}); empiezo de cero", file=sys.stderr)
    return {}


def guardar(previo, fichas, etiquetas, resenas, orden):
    filas = {}
    if "fichas_juegos" in previo:
        for r in previo["fichas_juegos"].to_dict("records"):
            filas[r["juego"]] = {
                k: _limpia(v) for k, v in r.items() if k in COLUMNAS_FICHA
            }
    for f in fichas:
        base = filas.get(f["juego"], {})
        base.update({k: v for k, v in f.items() if k in COLUMNAS_FICHA and v is not None})
        if (base.get("precio_normal_eur") is None or base.get("precio_actual_eur") is None) and _clave(f["juego"]) in PRECIOS_FALLBACK_EUR:
            fb_normal, fb_actual = PRECIOS_FALLBACK_EUR[_clave(f["juego"])]
            base["precio_normal_eur"] = base.get("precio_normal_eur") or fb_normal
            base["precio_actual_eur"] = base.get("precio_actual_eur") or fb_actual
        filas[f["juego"]] = base

    pos = {n: i for i, n in enumerate(orden)}
    df_fichas = pd.DataFrame(list(filas.values())).reindex(columns=COLUMNAS_FICHA)
    df_fichas = df_fichas.sort_values(
        "juego", key=lambda c: c.map(lambda n: pos.get(n, 9999)), kind="stable"
    )

    cols_tag = ["juego", "appid", "posicion", "etiqueta"]
    con_tags = {t["juego"] for t in etiquetas}
    prev_tags = previo.get("etiquetas_juegos", pd.DataFrame(columns=cols_tag))
    prev_tags = prev_tags[~prev_tags["juego"].isin(con_tags)] if not prev_tags.empty else prev_tags
    df_tags = pd.concat([prev_tags, pd.DataFrame(etiquetas, columns=cols_tag)], ignore_index=True)
    df_tags = df_tags.sort_values(
        "juego", key=lambda c: c.map(lambda n: pos.get(n, 9999)), kind="stable"
    )

    recursos = {"fichas_juegos": df_fichas, "etiquetas_juegos": df_tags}
    for hoja, df in previo.items():
        if hoja.startswith("resenas_"):
            recursos[hoja] = df
    recursos.update({slug_hoja(n): df for n, df in resenas.items()})
    recursos = {k: v for k, v in recursos.items() if not v.empty}

    for nombre, df in recursos.items():
        df.to_csv(OUT_DIR / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    res = [df for k, df in recursos.items() if k.startswith("resenas_")]
    if res:
        pd.concat(res, ignore_index=True).to_csv(
            OUT_DIR / "resenas_todas.csv", index=False, encoding="utf-8-sig"
        )
    try:
        with pd.ExcelWriter(OUT_DIR / "steam_datos.xlsx") as writer:
            for nombre, df in recursos.items():
                df.to_excel(writer, sheet_name=nombre[:31], index=False)
    except PermissionError:
        print(
            "[!] No puedo escribir steam_datos.xlsx: ¿lo tienes abierto en Excel? Ciérralo. "
            "Los CSV sí se han guardado.",
            file=sys.stderr,
        )


def main():
    global HEADLESS, USAR_STEAMDB, RESENAS_POR_JUEGO, OUT_DIR, PERFIL_CHROME, PUERTO_DEPURACION
    ap = argparse.ArgumentParser(description="Scraper de juegos de Steam (Steam + SteamDB)")
    ap.add_argument("--input", help="Excel con hoja fichas_juegos (juego, appid[, Tipo_Estudio]).")
    ap.add_argument("--juegos", nargs="*", help="Filtrar por nombre (subcadena).")
    ap.add_argument("--max-resenas", type=int, default=RESENAS_POR_JUEGO)
    ap.add_argument("--out", default=str(OUT_DIR))
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--sin-steamdb", action="store_true")
    ap.add_argument("--tanda", type=int, metavar="N")
    ap.add_argument("--rehacer", action="store_true")
    ap.add_argument("--perfil", default=str(PERFIL_CHROME))
    ap.add_argument("--conectar", type=int, metavar="PUERTO")
    args = ap.parse_args()

    HEADLESS = HEADLESS or args.headless
    USAR_STEAMDB = USAR_STEAMDB and not args.sin_steamdb
    RESENAS_POR_JUEGO = args.max_resenas
    OUT_DIR = Path(args.out)
    PERFIL_CHROME = Path(args.perfil) if args.perfil else None
    PUERTO_DEPURACION = args.conectar

    juegos, tipos, orden = leer_juegos(args.input, args.juegos)
    if not juegos:
        sys.exit("Ningún juego coincide con --juegos")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    origen_lista = args.input or "la lista JUEGOS del script"
    print(f"Lista: {len(orden)} juegos (de {origen_lista}); a procesar ahora: {len(juegos)}")
    previo = cargar_previo(OUT_DIR / "steam_datos.xlsx")

    if args.tanda:
        hechos = set()
        if not args.rehacer and "fichas_juegos" in previo:
            f = previo["fichas_juegos"]
            hechos = set(f.loc[f["titulo"].notna(), "juego"]) if "titulo" in f else set()
        pendientes = {n: a for n, a in juegos.items() if n not in hechos}
        print(f"Hechos: {len(juegos) - len(pendientes)}/{len(juegos)}; pendientes: {len(pendientes)}")
        if not pendientes:
            sys.exit("Todos los juegos ya están en el Excel (usa --rehacer o --juegos para repetir alguno)")
        juegos = dict(list(pendientes.items())[:args.tanda])
        print(f"Esta tanda: {', '.join(juegos)}")

    driver = nuevo_driver()
    fichas, etiquetas, resenas = [], [], {}
    try:
        for nombre, appid in juegos.items():
            ficha = {"juego": nombre, "appid": appid}
            if nombre in tipos:
                ficha["Tipo_Estudio"] = tipos[nombre]

            print(f"[{nombre}] ficha y etiquetas...")
            for intento in (1, 2):
                try:
                    preparar_pagina(
                        driver,
                        f"https://store.steampowered.com/app/{appid}/{PARAMS_TIENDA}",
                        "#appHubAppName",
                    )
                    html_modal = abrir_etiquetas(driver)
                    html_pagina = driver.page_source
                    ficha.update(parsear_ficha(html_pagina, nombre, appid))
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
                    captura(driver, f"error_ficha_{nombre}.png")
                    break
            pausa()

            print(f"[{nombre}] reseñas...")
            df, origen = None, ""
            try:
                df = resenas_api(appid, nombre, RESENAS_POR_JUEGO)
                origen = "servicio JSON de Steam"
                if df.empty:
                    raise ValueError("el servicio no devolvió reseñas")
            except Exception as e:
                print(f"[{nombre}] el servicio JSON falló ({type(e).__name__}); uso el navegador")
                try:
                    if es_ventana_perdida(e) or not _driver_vivo(driver):
                        driver = nuevo_driver()
                    df = recoger_resenas(driver, nombre, appid, RESENAS_POR_JUEGO)
                    origen = "navegador (scroll)"
                except Exception as e2:
                    print(f"[{nombre}] ERROR en las reseñas: {type(e2).__name__}: {e2}"[:300])
                    captura(driver, f"error_resenas_{nombre}.png")
                    df = None
            if df is not None:
                resenas[nombre] = df
                print(f"[{nombre}] {len(df)} reseñas ({origen})")
            if not _driver_vivo(driver):
                driver = nuevo_driver()
            pausa()

            if USAR_STEAMDB:
                print(f"[{nombre}] SteamDB...")
                datos, driver = intentar(driver, "SteamDB", scrape_steamdb, appid)
                ficha.update(datos or {})
                pausa()

            fichas.append(ficha)
            guardar(previo, fichas, etiquetas, resenas, orden)
            print(f"[{nombre}] guardado en {OUT_DIR}/steam_datos.xlsx")
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    print(f"Listo: {len(fichas)} juego(s) procesados; resultados en {OUT_DIR}/")


def _driver_vivo(driver):
    try:
        driver.current_url
        return True
    except Exception:
        return False


if __name__ == "__main__":
    main()