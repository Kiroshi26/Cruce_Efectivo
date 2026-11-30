from pathlib import Path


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
    )
}

def obtener_ruta_base(negocio="Actual"):
    return Path(RUTAS_NEGOCIO[negocio])

def obtener_anios_disponibles(
    negocio="Actual"
):
    ruta_base = obtener_ruta_base(negocio)

    anios = []

    for carpeta in ruta_base.iterdir():

        if (
            carpeta.is_dir()
            and carpeta.name.isdigit()
        ):
            anios.append(carpeta.name)

    anios.sort()

    return anios


def obtener_meses_disponibles(
    anio,
    negocio="Actual"
):
    ruta_anio = (
        obtener_ruta_base(negocio)
        / anio
    )

    meses = []

    for carpeta in ruta_anio.iterdir():

        if carpeta.is_dir():

            nombre = carpeta.name

            if (
                len(nombre) >= 2
                and nombre[:2].isdigit()
            ):
                meses.append(nombre)

    meses.sort(
        key=lambda x: int(x[:2])
    )

    return meses


def obtener_ruta_periodo(
    anio,
    periodo,
    negocio="Actual"
):
    return (
        obtener_ruta_base(
            negocio
        )
        / anio
        / periodo
    )


def buscar_pdfs(
    criterio,
    anio,
    periodo,
    negocio="Actual"
):

    ruta = obtener_ruta_periodo(
    anio,
    periodo,
    negocio
)

    print("\nCarpeta encontrada:")
    print(ruta)

    if not ruta.exists():

        raise FileNotFoundError(
            f"No existe la ruta:\n{ruta}"
        )

    pdfs = []

    criterio = criterio.strip()

    for archivo in ruta.glob("*.pdf"):

        nombre = archivo.stem.upper()

        if nombre.endswith(
            f"-{criterio}".upper()
        ):
            pdfs.append(archivo)

    return sorted(pdfs)