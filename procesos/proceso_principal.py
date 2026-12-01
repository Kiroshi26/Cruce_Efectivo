import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from procesos.cuentas_bancarias import leer_archivo_ctasbanc
from procesos.exportador_excel import exportar_excel
from procesos.extractor_pdf import leer_pdf
from procesos.lector_carpetas import (
    buscar_pdfs,
    obtener_anios_disponibles,
    obtener_meses_disponibles,
)

MESES_CARPETA = {
    1: "01_ENE",
    2: "02_FEB",
    3: "03_MAR",
    4: "04_ABR",
    5: "05_MAY",
    6: "06_JUN",
    7: "07_JUL",
    8: "08_AGO",
    9: "09_SEP",
    10: "10_OCT",
    11: "11_NOV",
    12: "12_DIC",
}


def seleccionar_anio(negocio="Actual"):
    anios = obtener_anios_disponibles(negocio=negocio)
    print("\nAños disponibles:\n")
    for i, anio in enumerate(anios, start=1):
        print(f"{i}. {anio}")

    opcion = input(f"\nSeleccione año [Enter = {anios[-1]}]: ").strip()
    if not opcion:
        return anios[-1]
    return anios[int(opcion) - 1]


def seleccionar_mes(anio, negocio="Actual"):
    meses = obtener_meses_disponibles(anio, negocio=negocio)
    print("\nMeses disponibles:\n")
    for i, mes in enumerate(meses, start=1):
        print(f"{i}. {mes}")

    opcion = input(f"\nSeleccione período [Enter = {meses[-1]}]: ").strip()
    if not opcion:
        return meses[-1]
    return meses[int(opcion) - 1]


def _valor_limpio(valor):
    texto = str(valor or "").strip()
    return "" if texto.lower() in {"nan", "none", "nat"} else texto


def _extraer_datos_registro(pdf_path, diccionario_cuentas):
    """
    Procesa un único archivo PDF y retorna su registro con información cruzada.
    Si la cuenta no aparece en el maestro CTASBANC (o algún campo está vacío),
    completa Tipo Cuenta, Nombre Entidad y Moneda directamente desde el PDF.
    """
    resultado = leer_pdf(pdf_path)

    try:
        cuenta = str(int(float(resultado["cuenta"])))
    except Exception:
        cuenta = str(resultado.get("cuenta", "")).strip()

    datos_cta = diccionario_cuentas.get(cuenta, {})
    tipo_cuenta = ""
    nombre_entidad = ""
    moneda = ""

    if isinstance(datos_cta, dict):
        tipo_cuenta = _valor_limpio(datos_cta.get("tipo_cuenta", ""))
        nombre_entidad = _valor_limpio(datos_cta.get("nombre_entidad", ""))
        moneda = _valor_limpio(datos_cta.get("moneda", ""))

    # Completar con información extraída del PDF si no hubo coincidencia en insumos
    if not tipo_cuenta:
        tipo_cuenta = _valor_limpio(resultado.get("tipo_cuenta", ""))
    if not nombre_entidad:
        nombre_entidad = _valor_limpio(resultado.get("nombre_entidad", ""))
    if not moneda:
        moneda = _valor_limpio(resultado.get("moneda", ""))

    return {
        "Cuenta": cuenta,
        "Tipo Cuenta": tipo_cuenta,
        "Nombre Entidad": nombre_entidad,
        "Moneda": moneda,
        "Saldo Extracto": float(resultado.get("saldo", 0.0)),
        "Archivo": pdf_path.name,
    }


def ejecutar(
    criterio=None,
    anio=None,
    periodo=None,
    archivo_ctasbanc=None,
    reportar_evento=None,
    carpeta_salida=None,
    negocio="Actual",
    max_workers=10,
):
    if criterio is None:
        criterio = input("\nIngrese criterio: ").strip()

    if not criterio:
        print("Debe ingresar un criterio.")
        return None

    if not anio:
        anio = seleccionar_anio(negocio=negocio)

    if not periodo:
        periodo = seleccionar_mes(anio, negocio=negocio)

    diccionario_cuentas = {}
    if archivo_ctasbanc:
        try:
            if reportar_evento:
                reportar_evento("CARGA", "Leyendo maestro de cuentas bancarias...", 10)
            diccionario_cuentas = leer_archivo_ctasbanc(archivo_ctasbanc)
        except Exception as e:
            print(f"Advertencia al leer cuentas bancarias: {e}")

    if reportar_evento:
        reportar_evento(
            "BUSQUEDA",
            f"Buscando extractos PDF para criterio '{criterio}' en [{negocio}] {anio}/{periodo}...",
            20,
        )

    pdfs = buscar_pdfs(
        criterio,
        anio,
        periodo,
        negocio=negocio,
    )

    total_pdfs = len(pdfs)
    print(f"\nPDFs encontrados para {criterio} en {negocio}: {total_pdfs}")
    print("-" * 80)

    if reportar_evento:
        reportar_evento(
            "BUSQUEDA",
            f"Se encontraron {total_pdfs} archivos PDF en {negocio}.",
            25,
        )

    if total_pdfs == 0:
        if reportar_evento:
            reportar_evento("AVISO", f"No se encontraron PDFs para el criterio '{criterio}' en {negocio}.", 100)
        return None

    # Procesamiento concurrente optimizado
    registros = []
    num_hilos = min(max_workers, total_pdfs, 16)

    completados = 0
    if reportar_evento:
        reportar_evento("EXTRACCION", f"Iniciando extracción paralela ({num_hilos} hilos)...", 30)

    with ThreadPoolExecutor(max_workers=num_hilos) as executor:
        futuros = {
            executor.submit(_extraer_datos_registro, pdf, diccionario_cuentas): pdf
            for pdf in pdfs
        }

        for futuro in as_completed(futuros):
            pdf_orig = futuros[futuro]
            try:
                reg = futuro.result()
                registros.append(reg)
            except Exception as e:
                print(f"Error procesando {pdf_orig.name}: {e}")
                registros.append({
                    "Cuenta": "",
                    "Tipo Cuenta": "",
                    "Nombre Entidad": "",
                    "Moneda": "",
                    "Saldo Extracto": 0.0,
                    "Archivo": pdf_orig.name,
                })

            completados += 1
            if reportar_evento and total_pdfs > 0:
                progreso = int(30 + (completados / total_pdfs) * 55)
                reportar_evento(
                    "EXTRACCION",
                    f"Extrayendo PDF [{completados}/{total_pdfs}]: {pdf_orig.name}",
                    progreso,
                )

    # Ordenar registros por cuenta o archivo
    registros.sort(key=lambda r: (r["Cuenta"] or "ZZZ", r["Archivo"]))

    print(f"\nTOTAL REGISTROS PROCESADOS: {len(registros)}")

    if reportar_evento:
        reportar_evento(
            "EXPORTACION",
            f"Generando Excel para {negocio} con {len(registros)} registros...",
            90,
        )

    archivo = exportar_excel(
        registros,
        criterio,
        periodo,
        carpeta_salida=carpeta_salida,
        negocio=negocio,
    )

    if reportar_evento:
        reportar_evento(
            "FINALIZADO",
            f"Archivo generado en carpeta '{negocio}': {Path(archivo).name}",
            100,
        )

    print("\n" + "=" * 80)
    print("ARCHIVO GENERADO:")
    print(archivo)
    print("=" * 80)

    return archivo
