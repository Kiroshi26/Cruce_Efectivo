import re
import pdfplumber

RE_CUENTA_NUESTRO = re.compile(r"(\d{6,15})-\d+")
RE_CUENTA_FALLBACK = re.compile(
    r"(?:No\.?\s*de\s*Cuenta|Cuenta\s*No\.?|CTA\s*[:#]?)\s*[:]?\s*(\d{6,16})",
    re.IGNORECASE,
)

# Líneas de tabla física inferior en reportes Corona:
# Nuestro: 111510001555-116 COP FDBCCOBM Nuestro 273 / 2 30/09/2026 1,554,112,676.35 D
# Suyo   : 34760            COP PRSHUS33 Suyo    273 / 1 30/09/2026 1,554,112,676.35 C
RE_LINEA_NUESTRO = re.compile(
    r"(\d{6,15})-\d+\s+([A-Z]{3})(?:\s+([A-Z0-9\-]{3,15}))?\s+Nuestro\b"
)
RE_LINEA_SUYO = re.compile(
    r"(?:^|\s)([A-Za-z0-9\-/]+)\s+([A-Z]{3})(?:\s+([A-Z0-9\-]{3,15}))?\s+Suyo\b"
)
RE_MONEDA_SUYO = re.compile(r"\b([A-Z]{3})\s+Suyo\b")

# Saldos
RE_BALANCE = re.compile(r"Balance:\s*([\d,]+\.\d{2})", re.IGNORECASE)
RE_BALANCE_FALLBACK = re.compile(
    r"SALDO\s+(?:FINAL|DISPONIBLE|AL\s+CORTE)?\s*[:$]?\s*([\d,]+\.\d{2})",
    re.IGNORECASE,
)
RE_BALANCE_FINAL_FILA_SUYO = re.compile(
    r"\bSuyo\b.*?\b\d{2}/\d{2}/\d{4}\s+([\d,]+\.\d{2})\b"
)
RE_BALANCE_FINAL_FILA_NUESTRO = re.compile(
    r"\bNuestro\b.*?\b\d{2}/\d{2}/\d{4}\s+([\d,]+\.\d{2})\b"
)

# Encabezado superior Corona:
# Fic's Fiduciaria 00000034760-S F.I.C. RENTA BALANCEA COP Balance: 1,554,112,676.35 C ...
RE_HEADER_BALANCE = re.compile(
    r"^(?P<prefijo>.*?)\s*\b(?P<moneda>[A-Z]{3})\s+[Bb][Aa][Ll][Aa][Nn][Cc][Ee]:"
)
RE_CODIGO_CUENTA_HEADER = re.compile(
    r"(?P<codigo>(?=[A-Za-z0-9\-]*\d{4,})\d[A-Za-z0-9\-]{3,})"
)


def _limpiar_espacios(texto):
    return re.sub(r"\s+", " ", (texto or "")).strip()


def _parsear_prefijo_header(prefijo):
    """Separa Área de acceso y descripción de Cuenta a partir del prefijo del encabezado."""
    prefijo_limpio = _limpiar_espacios(prefijo)
    if not prefijo_limpio:
        return "", ""

    match_cod = RE_CODIGO_CUENTA_HEADER.search(prefijo_limpio)
    if match_cod:
        area = _limpiar_espacios(prefijo_limpio[: match_cod.start()])
        desc = _limpiar_espacios(prefijo_limpio[match_cod.end() :])
        return area, desc

    return "", prefijo_limpio


def extraer_cuenta(texto):
    r"""
    Busca la cuenta bancaria. Primero busca líneas con 'Nuestro' y patrón (\d{6,15})-\d+.
    Si no encuentra, prueba patrones alternativos de número de cuenta.
    """
    if not texto:
        return "", ""

    for linea in texto.splitlines():
        if "Nuestro" in linea:
            match = RE_CUENTA_NUESTRO.search(linea)
            if match:
                return match.group(1), linea

    for linea in texto.splitlines():
        match = RE_CUENTA_NUESTRO.search(linea)
        if match:
            return match.group(1), linea
        match_fb = RE_CUENTA_FALLBACK.search(linea)
        if match_fb:
            return match_fb.group(1), linea

    return "", ""


def _extraer_saldo_con_bandera(texto):
    """Retorna (saldo_float, encontrado_bool) desde Balance: o fallbacks."""
    if not texto:
        return 0.0, False

    for regex in (
        RE_BALANCE,
        RE_BALANCE_FALLBACK,
        RE_BALANCE_FINAL_FILA_SUYO,
        RE_BALANCE_FINAL_FILA_NUESTRO,
    ):
        match = regex.search(texto)
        if match:
            try:
                return float(match.group(1).replace(",", "")), True
            except ValueError:
                pass

    return 0.0, False


def extraer_saldo_balance(texto):
    """
    Extrae el saldo desde:
    Balance: 6,921,690.39 C
    ignorando la naturaleza C/D.
    """
    saldo, _ = _extraer_saldo_con_bandera(texto)
    return saldo


def extraer_metadatos_pdf(texto):
    """
    Extrae desde el contenido del PDF la información complementaria cuando
    la cuenta no aparece en el archivo de insumos CTASBANC:
    - tipo_cuenta (descripción en encabezado Cuenta o Área de acceso)
    - nombre_entidad (Banco de origen Suyo, o Nuestro como respaldo)
    - moneda (Div. en encabezado o tabla física)
    """
    if not texto:
        return {
            "tipo_cuenta": "",
            "nombre_entidad": "",
            "moneda": "",
            "area_acceso": "",
            "banco_nuestro": "",
            "banco_suyo": "",
        }

    tipo_cuenta = ""
    area_acceso = ""
    moneda_header = ""
    moneda_nuestro = ""
    moneda_suyo = ""
    banco_nuestro = ""
    banco_suyo = ""

    lineas = texto.splitlines()

    for idx, linea in enumerate(lineas):
        # 1. Encabezado superior con Div. + Balance:
        if not moneda_header or not tipo_cuenta:
            m_hdr = RE_HEADER_BALANCE.search(linea)
            if m_hdr:
                moneda_header = moneda_header or m_hdr.group("moneda").strip()
                prefijo = m_hdr.group("prefijo")
                if not _limpiar_espacios(prefijo) and idx > 0:
                    linea_ant = lineas[idx - 1]
                    if "Área de acceso" not in linea_ant and "Cuenta" not in linea_ant:
                        prefijo = linea_ant
                area, desc = _parsear_prefijo_header(prefijo)
                if area and not area_acceso:
                    area_acceso = area
                if not tipo_cuenta:
                    tipo_cuenta = desc or area

        # 2. Línea Nuestro en tabla Cta. física
        if "Nuestro" in linea:
            m_nuestro = RE_LINEA_NUESTRO.search(linea)
            if m_nuestro:
                moneda_nuestro = moneda_nuestro or (m_nuestro.group(2) or "").strip()
                banco_nuestro = banco_nuestro or (m_nuestro.group(3) or "").strip()

        # 3. Línea Suyo en tabla Cta. física
        if "Suyo" in linea:
            m_suyo = RE_LINEA_SUYO.search(linea)
            if m_suyo:
                moneda_suyo = moneda_suyo or (m_suyo.group(2) or "").strip()
                banco_suyo = banco_suyo or (m_suyo.group(3) or "").strip()
            elif not moneda_suyo:
                m_mon_suyo = RE_MONEDA_SUYO.search(linea)
                if m_mon_suyo:
                    moneda_suyo = m_mon_suyo.group(1).strip()

    moneda = moneda_nuestro or moneda_suyo or moneda_header
    nombre_entidad = banco_suyo or banco_nuestro
    tipo_cuenta = tipo_cuenta or area_acceso

    return {
        "tipo_cuenta": tipo_cuenta,
        "nombre_entidad": nombre_entidad,
        "moneda": moneda,
        "area_acceso": area_acceso,
        "banco_nuestro": banco_nuestro,
        "banco_suyo": banco_suyo,
    }


def extraer_texto_pdf(ruta_pdf):
    """Extrae todo el texto del PDF (retrocompatible)."""
    paginas = []
    with pdfplumber.open(ruta_pdf) as pdf:
        for pagina in pdf.pages:
            texto = pagina.extract_text()
            if texto:
                paginas.append(texto)
    return "\n".join(paginas)


def extraer_cuenta_y_saldo(texto):
    cuenta, linea = extraer_cuenta(texto)
    saldo = extraer_saldo_balance(texto)
    meta = extraer_metadatos_pdf(texto)
    return {
        "cuenta": cuenta,
        "saldo": saldo,
        "linea": linea,
        "tipo_cuenta": meta["tipo_cuenta"],
        "nombre_entidad": meta["nombre_entidad"],
        "moneda": meta["moneda"],
    }


def _combinar_resultados(base, extra):
    """Completa en `base` cualquier campo vacío con lo hallado en `extra`."""
    if not base["cuenta"] and extra["cuenta"]:
        base["cuenta"] = extra["cuenta"]
        base["linea"] = extra["linea"]
    if not base["saldo_encontrado"] and extra["saldo_encontrado"]:
        base["saldo"] = extra["saldo"]
        base["saldo_encontrado"] = True
    if not base["tipo_cuenta"] and extra["tipo_cuenta"]:
        base["tipo_cuenta"] = extra["tipo_cuenta"]
    if not base["nombre_entidad"] and extra["nombre_entidad"]:
        base["nombre_entidad"] = extra["nombre_entidad"]
    if not base["moneda"] and extra["moneda"]:
        base["moneda"] = extra["moneda"]


def _extraer_de_texto_pagina(texto):
    cuenta, linea = extraer_cuenta(texto)
    saldo, saldo_ok = _extraer_saldo_con_bandera(texto)
    meta = extraer_metadatos_pdf(texto)
    return {
        "cuenta": cuenta,
        "linea": linea,
        "saldo": saldo,
        "saldo_encontrado": saldo_ok,
        "tipo_cuenta": meta["tipo_cuenta"],
        "nombre_entidad": meta["nombre_entidad"],
        "moneda": meta["moneda"],
    }


def leer_pdf(ruta_pdf):
    """
    Lectura ultrarrápida con Early Exit:
    1. Lee primero la página 1 (encabezado y/o resumen físico).
    2. Si faltan campos (ej. tabla Cta. física Nuestro/Suyo al final en reportes multipágina),
       consulta la última página y luego página 2.
    3. Solo escanea páginas intermedias si aún falta cuenta o saldo.
    """
    try:
        with pdfplumber.open(ruta_pdf) as pdf:
            total_paginas = len(pdf.pages)
            if total_paginas == 0:
                return {
                    "cuenta": "",
                    "saldo": 0.0,
                    "linea": "",
                    "tipo_cuenta": "",
                    "nombre_entidad": "",
                    "moneda": "",
                }

            # 1. Página 1
            texto_p1 = pdf.pages[0].extract_text() or ""
            res = _extraer_de_texto_pagina(texto_p1)

            completo = (
                res["cuenta"]
                and res["saldo_encontrado"]
                and res["tipo_cuenta"]
                and res["nombre_entidad"]
                and res["moneda"]
            )
            if completo:
                return {
                    "cuenta": res["cuenta"],
                    "saldo": res["saldo"],
                    "linea": res["linea"],
                    "tipo_cuenta": res["tipo_cuenta"],
                    "nombre_entidad": res["nombre_entidad"],
                    "moneda": res["moneda"],
                }

            # 2. Última página (en reportes multipágina aquí está la tabla Cta. física Nuestro/Suyo)
            if total_paginas > 1:
                texto_ult = pdf.pages[-1].extract_text() or ""
                _combinar_resultados(res, _extraer_de_texto_pagina(texto_ult))

                completo = (
                    res["cuenta"]
                    and res["saldo_encontrado"]
                    and res["tipo_cuenta"]
                    and res["nombre_entidad"]
                    and res["moneda"]
                )
                if completo or (
                    res["cuenta"]
                    and res["saldo_encontrado"]
                    and res["nombre_entidad"]
                    and res["moneda"]
                ):
                    return {
                        "cuenta": res["cuenta"],
                        "saldo": res["saldo"],
                        "linea": res["linea"],
                        "tipo_cuenta": res["tipo_cuenta"],
                        "nombre_entidad": res["nombre_entidad"],
                        "moneda": res["moneda"],
                    }

            # 3. Página 2 si existe
            if total_paginas > 2:
                texto_p2 = pdf.pages[1].extract_text() or ""
                _combinar_resultados(res, _extraer_de_texto_pagina(texto_p2))

            # 4. Páginas intermedias solo si aún falta cuenta o saldo
            if (not res["cuenta"] or not res["saldo_encontrado"]) and total_paginas > 3:
                for idx in range(2, total_paginas - 1):
                    texto_pag = pdf.pages[idx].extract_text() or ""
                    _combinar_resultados(res, _extraer_de_texto_pagina(texto_pag))
                    if res["cuenta"] and res["saldo_encontrado"]:
                        break

            return {
                "cuenta": res["cuenta"],
                "saldo": res["saldo"],
                "linea": res["linea"],
                "tipo_cuenta": res["tipo_cuenta"],
                "nombre_entidad": res["nombre_entidad"],
                "moneda": res["moneda"],
            }

    except Exception as e:
        try:
            texto = extraer_texto_pdf(ruta_pdf)
            return extraer_cuenta_y_saldo(texto)
        except Exception:
            return {
                "cuenta": "",
                "saldo": 0.0,
                "linea": "",
                "tipo_cuenta": "",
                "nombre_entidad": "",
                "moneda": "",
                "error": str(e),
            }
