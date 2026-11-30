import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from procesos.cuentas_bancarias import leer_archivo_ctasbanc
from procesos.exportador_excel import exportar_excel
from procesos.lector_carpetas import obtener_ruta_periodo
from procesos.proceso_principal import _extraer_datos_registro


def _extraer_criterio_de_nombre(nombre_archivo):
    """Extrae el criterio/sufijo a partir del nombre del archivo (ej: extracto-FID.pdf -> FID)."""
    stem = Path(nombre_archivo).stem
    if "-" in stem:
        criterio = stem.split("-")[-1].strip()
        if criterio:
            return criterio.upper()
    return "GENERAL"


def obtener_criterios(anio, periodo, negocio="Actual"):
    """Retorna la lista ordenada de criterios encontrados en la carpeta del periodo."""
    ruta = obtener_ruta_periodo(anio, periodo, negocio=negocio)
    if not ruta.exists():
        return []

    criterios = set()
    try:
        with os.scandir(str(ruta)) as it:
            for entry in it:
                if entry.is_file() and entry.name.lower().endswith(".pdf"):
                    crit = _extraer_criterio_de_nombre(entry.name)
                    criterios.add(crit)
    except Exception:
        for pdf in ruta.glob("*.pdf"):
            crit = _extraer_criterio_de_nombre(pdf.name)
            criterios.add(crit)

    return sorted(criterios, key=lambda x: (len(x), x))


def ejecutar_masivo(
    anio,
    periodo,
    archivo_ctasbanc=None,
    reportar_evento=None,
    carpeta_salida=None,
    negocio="Actual",
    max_workers=10,
):
    """
    Ejecución masiva optimizada:
    1. Carga el maestro de cuentas bancarias una sola vez en memoria.
    2. Escanea la ruta del negocio y periodo una sola vez.
    3. Procesa todos los PDFs en paralelo usando hilos concurrentes y Early Exit.
    4. Agrupa los registros por criterio en memoria.
    5. Exporta un archivo Excel por cada criterio dentro de la subcarpeta del negocio.
    """
    ruta_periodo = obtener_ruta_periodo(anio, periodo, negocio=negocio)

    if reportar_evento:
        reportar_evento(
            "INICIO",
            f"Iniciando procesamiento masivo para negocio '{negocio}', periodo {periodo} ({anio})...",
            5,
        )

    if not ruta_periodo.exists():
        msg = f"No existe la ruta del periodo para [{negocio}]: {ruta_periodo}"
        if reportar_evento:
            reportar_evento("ERROR", msg, 100)
        raise FileNotFoundError(msg)

    # 1. Cargar cuentas bancarias una única vez
    diccionario_cuentas = {}
    if archivo_ctasbanc:
        if reportar_evento:
            reportar_evento("CARGA", "Leyendo maestro de cuentas bancarias...", 10)
        try:
            diccionario_cuentas = leer_archivo_ctasbanc(archivo_ctasbanc)
        except Exception as e:
            print(f"Advertencia al leer cuentas bancarias en masivo: {e}")

    # 2. Escanear todos los PDFs de la carpeta una única vez
    if reportar_evento:
        reportar_evento("BUSQUEDA", f"Escaneando carpeta de extractos en {negocio}...", 15)

    todos_pdfs = []
    try:
        with os.scandir(str(ruta_periodo)) as it:
            for entry in it:
                if entry.is_file() and entry.name.lower().endswith(".pdf"):
                    todos_pdfs.append(Path(entry.path))
    except Exception:
        todos_pdfs = [p for p in ruta_periodo.glob("*.pdf") if p.is_file()]

    todos_pdfs.sort()
    total_pdfs = len(todos_pdfs)

    if total_pdfs == 0:
        msg = f"No se encontraron archivos PDF en la ruta de {negocio}."
        if reportar_evento:
            reportar_evento("AVISO", msg, 100)
        return []

    if reportar_evento:
        reportar_evento(
            "EXTRACCION",
            f"Se encontraron {total_pdfs} PDFs en total. Procesando concurrentemente...",
            20,
        )

    # 3. Procesar PDFs en paralelo
    num_hilos = min(max_workers, total_pdfs, 16)
    criterios_grupos = defaultdict(list)
    completados = 0

    with ThreadPoolExecutor(max_workers=num_hilos) as executor:
        futuros = {
            executor.submit(_extraer_datos_registro, pdf, diccionario_cuentas): pdf
            for pdf in todos_pdfs
        }

        for futuro in as_completed(futuros):
            pdf_orig = futuros[futuro]
            criterio = _extraer_criterio_de_nombre(pdf_orig.name)

            try:
                reg = futuro.result()
                criterios_grupos[criterio].append(reg)
            except Exception as e:
                print(f"Error procesando {pdf_orig.name}: {e}")
                criterios_grupos[criterio].append({
                    "Cuenta": "",
                    "Tipo Cuenta": "",
                    "Nombre Entidad": "",
                    "Moneda": "",
                    "Saldo Extracto": 0.0,
                    "Archivo": pdf_orig.name,
                })

            completados += 1
            if reportar_evento and total_pdfs > 0:
                progreso = int(20 + (completados / total_pdfs) * 60)
                reportar_evento(
                    "EXTRACCION",
                    f"Extrayendo PDF [{completados}/{total_pdfs}]: {pdf_orig.name}",
                    progreso,
                )

    # 4. Exportar cada criterio a Excel en la subcarpeta del negocio
    criterios_ordenados = sorted(criterios_grupos.keys(), key=lambda x: (len(x), x))
    total_criterios = len(criterios_ordenados)
    archivos_generados = []

    if reportar_evento:
        reportar_evento(
            "EXPORTACION",
            f"Exportando resultados para {total_criterios} criterios encontrados...",
            80,
        )

    for idx, crit in enumerate(criterios_ordenados, start=1):
        registros_crit = criterios_grupos[crit]
        registros_crit.sort(key=lambda r: (r["Cuenta"] or "ZZZ", r["Archivo"]))

        try:
            archivo = exportar_excel(
                registros_crit,
                crit,
                periodo,
                carpeta_salida=carpeta_salida,
                negocio=negocio,
            )
            if archivo:
                archivos_generados.append(str(archivo))
        except Exception as error:
            print(f"Error exportando criterio {crit}: {error}")
            if reportar_evento:
                reportar_evento(
                    "ERROR",
                    f"Error exportando criterio {crit}: {error}",
                    int(80 + (idx / total_criterios) * 18),
                )

        if reportar_evento:
            progreso_exp = int(80 + (idx / total_criterios) * 18)
            reportar_evento(
                "EXPORTACION",
                f"Exportado [{idx}/{total_criterios}] criterio '{crit}' ({len(registros_crit)} extractos)",
                progreso_exp,
            )

    if reportar_evento:
        reportar_evento(
            "FINALIZADO",
            f"Completado {negocio}: generados {len(archivos_generados)} archivos Excel.",
            100,
        )

    return archivos_generados
