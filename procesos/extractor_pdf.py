import re
import pdfplumber

RE_CUENTA_NUESTRO = re.compile(r"(\d{6,15})-\d+")
RE_CUENTA_FALLBACK = re.compile(r"(?:No\.?\s*de\s*Cuenta|Cuenta\s*No\.?|CTA\s*[:#]?)\s*[:]?\s*(\d{6,16})", re.IGNORECASE)
RE_BALANCE = re.compile(r"Balance:\s*([\d,]+\.\d{2})", re.IGNORECASE)
RE_BALANCE_FALLBACK = re.compile(r"SALDO\s+(?:FINAL|DISPONIBLE|AL\s+CORTE)?\s*[:$]?\s*([\d,]+\.\d{2})", re.IGNORECASE)


def extraer_cuenta(texto):
    r"""
    Busca la cuenta bancaria. Primero busca líneas con 'Nuestro' y patrón (\d{6,15})-\d+.
    Si no encuentra, prueba patrones alternativos de número de cuenta.
    """
    if not texto:
        return "", ""

    # Búsqueda prioritaria con 'Nuestro'
    for linea in texto.splitlines():
        if "Nuestro" in linea:
            match = RE_CUENTA_NUESTRO.search(linea)
            if match:
                return match.group(1), linea

    # Búsqueda secundaria si no hubo match en 'Nuestro'
    for linea in texto.splitlines():
        match = RE_CUENTA_NUESTRO.search(linea)
        if match:
            return match.group(1), linea
        match_fb = RE_CUENTA_FALLBACK.search(linea)
        if match_fb:
            return match_fb.group(1), linea

    return "", ""


def extraer_saldo_balance(texto):
    """
    Extrae el saldo desde:
    Balance: 6,921,690.39 C
    ignorando la naturaleza C/D.
    """
    if not texto:
        return 0.0

    match = RE_BALANCE.search(texto)
    if match:
        try:
            return float(match.group(1).replace(",", ""))
        except ValueError:
            pass

    match_fb = RE_BALANCE_FALLBACK.search(texto)
    if match_fb:
        try:
            return float(match_fb.group(1).replace(",", ""))
        except ValueError:
            pass

    return 0.0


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
    return {
        "cuenta": cuenta,
        "saldo": saldo,
        "linea": linea
    }


def leer_pdf(ruta_pdf):
    """
    Lectura ultrarrápida con Early Exit:
    1. Lee primero la página 1 (donde casi siempre están la cuenta y el balance).
    2. Si ambos se encuentran, termina de inmediato sin procesar las páginas restantes.
    3. Si falta el saldo, revisa la última página (común para saldos de corte) o página 2.
    4. Solo si aún faltan datos recorre las demás páginas.
    """
    try:
        with pdfplumber.open(ruta_pdf) as pdf:
            total_paginas = len(pdf.pages)
            if total_paginas == 0:
                return {"cuenta": "", "saldo": 0.0, "linea": ""}

            # 1. Página 1
            texto_p1 = pdf.pages[0].extract_text() or ""
            cuenta, linea = extraer_cuenta(texto_p1)
            saldo = extraer_saldo_balance(texto_p1)

            # Si ya tenemos cuenta y saldo > 0, terminamos de inmediato
            if cuenta and saldo != 0.0:
                return {
                    "cuenta": cuenta,
                    "saldo": saldo,
                    "linea": linea
                }

            # 2. Si falta saldo o cuenta y hay más páginas, probar la última página
            texto_acumulado = [texto_p1]
            if total_paginas > 1:
                texto_ult = pdf.pages[-1].extract_text() or ""
                texto_acumulado.append(texto_ult)

                if not cuenta:
                    cuenta, linea = extraer_cuenta(texto_ult)
                if saldo == 0.0:
                    saldo = extraer_saldo_balance(texto_ult)

                if cuenta and saldo != 0.0:
                    return {
                        "cuenta": cuenta,
                        "saldo": saldo,
                        "linea": linea
                    }

            # 3. Probar página 2 si existe y aún no tenemos ambos
            if total_paginas > 2:
                texto_p2 = pdf.pages[1].extract_text() or ""
                texto_acumulado.append(texto_p2)

                if not cuenta:
                    cuenta, linea = extraer_cuenta(texto_p2)
                if saldo == 0.0:
                    saldo = extraer_saldo_balance(texto_p2)

                if cuenta and saldo != 0.0:
                    return {
                        "cuenta": cuenta,
                        "saldo": saldo,
                        "linea": linea
                    }

            # 4. Solo si aún falta cuenta o saldo y hay páginas intermedias, iterar el resto
            if (not cuenta or saldo == 0.0) and total_paginas > 3:
                for idx in range(2, total_paginas - 1):
                    texto_pag = pdf.pages[idx].extract_text() or ""
                    if not cuenta:
                        cuenta, linea = extraer_cuenta(texto_pag)
                    if saldo == 0.0:
                        saldo = extraer_saldo_balance(texto_pag)
                    if cuenta and saldo != 0.0:
                        break

            return {
                "cuenta": cuenta,
                "saldo": saldo,
                "linea": linea
            }

    except Exception as e:
        # Si fallara pdfplumber en early-exit, intentar fallback completo
        try:
            texto = extraer_texto_pdf(ruta_pdf)
            return extraer_cuenta_y_saldo(texto)
        except Exception:
            return {"cuenta": "", "saldo": 0.0, "linea": "", "error": str(e)}
