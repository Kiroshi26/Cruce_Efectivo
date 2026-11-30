import json
import os
from pathlib import Path

# Rutas por defecto según commit corporativo (con soporte IP \\10.8.45.50 para FCP, FIC, ME, Portafolios)
RUTAS_NEGOCIO = {
    "Actual": (
        r"\\sbmdebns03\VP SERV CORP\VP_SERV_CLIE\DIR_SERV_FINAN"
        r"\GCIA_SERV_CONT\Info Actual\02_Conc_Bancaria"
        r"\09_Nego_Fidu\01_Soporte Mensual"
    ),
    "FCP": (
        r"\\10.8.45.50\vp serv corp\VP_SERV_CLIE\DIR_SERV_FINAN"
        r"\GCIA_SERV_CONT\Info Actual\02_Conc_Bancaria"
        r"\12_Fiduciaria\01_Soporte Mensual\FCP"
    ),
    "FIC": (
        r"\\10.8.45.50\vp serv corp\VP_SERV_CLIE\DIR_SERV_FINAN"
        r"\GCIA_SERV_CONT\Info Actual\02_Conc_Bancaria"
        r"\12_Fiduciaria\01_Soporte Mensual\FIC"
    ),
    "ME": (
        r"\\10.8.45.50\vp serv corp\VP_SERV_CLIE\DIR_SERV_FINAN"
        r"\GCIA_SERV_CONT\Info Actual\02_Conc_Bancaria"
        r"\12_Fiduciaria\01_Soporte Mensual\ME"
    ),
    "Portafolios": (
        r"\\10.8.45.50\vp serv corp\VP_SERV_CLIE\DIR_SERV_FINAN"
        r"\GCIA_SERV_CONT\Info Actual\02_Conc_Bancaria"
        r"\12_Fiduciaria\01_Soporte Mensual\Portafolios"
    ),
}

RUTAS_NEGOCIOS_DEFAULT = RUTAS_NEGOCIO
RUTA_BASE = RUTAS_NEGOCIO["Actual"]


def _cargar_rutas_config():
    """Carga el diccionario de rutas desde config/parametros.json si existe."""
    ruta_config = Path(__file__).resolve().parent.parent / "config" / "parametros.json"
    if ruta_config.exists():
        try:
            with open(ruta_config, "r", encoding="utf-8") as f:
                datos = json.load(f)
                rutas = datos.get("rutas_negocios", {})
                if rutas:
                    return rutas
                if "ruta_base" in datos:
                    copia = dict(RUTAS_NEGOCIOS_DEFAULT)
                    copia["Actual"] = datos["ruta_base"]
                    return copia
        except Exception:
            pass
    return RUTAS_NEGOCIOS_DEFAULT


def obtener_ruta_base(negocio="Actual"):
    """Retorna el objeto Path de la ruta base para el negocio especificado."""
    rutas = _cargar_rutas_config()
    ruta_str = rutas.get(negocio) or rutas.get("Actual") or RUTAS_NEGOCIOS_DEFAULT.get("Actual")
    return Path(ruta_str)


def obtener_anios_disponibles(negocio="Actual"):
    ruta_base = obtener_ruta_base(negocio)
    anios = []

    try:
        if ruta_base.exists():
            for carpeta in ruta_base.iterdir():
                if carpeta.is_dir() and carpeta.name.isdigit():
                    anios.append(carpeta.name)
    except Exception:
        pass

    if not anios:
        anios = ["2024", "2025", "2026"]

    anios.sort()
    return anios


def obtener_meses_disponibles(anio, negocio="Actual"):
    ruta_anio = obtener_ruta_base(negocio) / str(anio)
    meses = []

    try:
        if ruta_anio.exists():
            for carpeta in ruta_anio.iterdir():
                if carpeta.is_dir():
                    nombre = carpeta.name
                    if len(nombre) >= 2 and nombre[:2].isdigit():
                        meses.append(nombre)
    except Exception:
        pass

    if not meses:
        meses = [
            "01_ENE", "02_FEB", "03_MAR", "04_ABR",
            "05_MAY", "06_JUN", "07_JUL", "08_AGO",
            "09_SEP", "10_OCT", "11_NOV", "12_DIC"
        ]

    meses.sort(
        key=lambda x: int(x[:2]) if x[:2].isdigit() else 99
    )
    return meses


def obtener_ruta_periodo(anio, periodo, negocio="Actual"):
    return obtener_ruta_base(negocio) / str(anio) / str(periodo)


def buscar_pdfs(criterio, anio, periodo, negocio="Actual"):
    ruta = obtener_ruta_periodo(anio, periodo, negocio=negocio)

    print(f"\nCarpeta buscada ({negocio}):")
    print(ruta)

    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe la ruta para el negocio '{negocio}':\n{ruta}"
        )

    pdfs = []
    criterio_limpio = (criterio or "").strip().upper()
    filtro_sufijo = f"-{criterio_limpio}" if criterio_limpio and criterio_limpio != "ALL" and criterio_limpio != "*" else None

    try:
        with os.scandir(str(ruta)) as it:
            for entry in it:
                if entry.is_file() and entry.name.lower().endswith(".pdf"):
                    if filtro_sufijo is None:
                        pdfs.append(Path(entry.path))
                    else:
                        stem = Path(entry.name).stem.upper()
                        if stem.endswith(filtro_sufijo):
                            pdfs.append(Path(entry.path))
    except Exception as e:
        # Fallback a Path.iterdir si os.scandir fallara con tipos especiales
        for archivo in ruta.iterdir():
            if archivo.is_file() and archivo.suffix.lower() == ".pdf":
                if filtro_sufijo is None:
                    pdfs.append(archivo)
                else:
                    if archivo.stem.upper().endswith(filtro_sufijo):
                        pdfs.append(archivo)

    return sorted(pdfs)
