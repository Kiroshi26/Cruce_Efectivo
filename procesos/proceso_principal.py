from procesos.lector_carpetas import (
    buscar_pdfs,
    obtener_anios_disponibles,
    obtener_meses_disponibles
)

from procesos.cuentas_bancarias import (
    leer_archivo_ctasbanc
)

from procesos.extractor_pdf import leer_pdf
from procesos.exportador_excel import exportar_excel

from datetime import datetime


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

    anios = obtener_anios_disponibles(
        negocio
    )

    print("\nAños disponibles:\n")

    for i, anio in enumerate(
        anios,
        start=1
    ):
        print(f"{i}. {anio}")

    opcion = input(
        f"\nSeleccione año [Enter = {anios[-1]}]: "
    ).strip()

    if not opcion:
        return anios[-1]

    return anios[int(opcion) - 1]


def seleccionar_mes(
    anio,
    negocio="Actual"
):

    meses = obtener_meses_disponibles(
        anio,
        negocio
    )

    print("\nMeses disponibles:\n")

    for i, mes in enumerate(
        meses,
        start=1
    ):
        print(f"{i}. {mes}")

    opcion = input(
        f"\nSeleccione período [Enter = {meses[-1]}]: "
    ).strip()

    if not opcion:
        return meses[-1]

    return meses[int(opcion) - 1]


def ejecutar(
    criterio=None,
    anio=None,
    periodo=None,
    archivo_ctasbanc=None,
    reportar_evento=None,
    negocio="Actual"
):

    if criterio is None:

        criterio = input(
            "\nIngrese criterio: "
        ).strip()

    if not criterio:

        print(
            "Debe ingresar un criterio."
        )

        return

    if not anio:
       anio = seleccionar_anio(negocio)

    if not periodo:
       periodo = seleccionar_mes(
       anio,
       negocio
    )

    diccionario_cuentas = {}

    if archivo_ctasbanc:

        diccionario_cuentas = (
            leer_archivo_ctasbanc(
                archivo_ctasbanc
            )
        )

    pdfs = buscar_pdfs(
    criterio,
    anio,
    periodo,
    negocio
  )

    print("\nPDF encontrados:")
    print("-" * 80)

    registros = []

    for pdf in pdfs:

        resultado = leer_pdf(pdf)

        try:

            cuenta = str(
                int(float(resultado["cuenta"]))
            )

        except Exception:

            cuenta = str(
                resultado["cuenta"]
            ).strip()

        datos_cta = diccionario_cuentas.get(
            cuenta,
            {}
        )

        tipo_cuenta = ""

        nombre_entidad = ""

        moneda = ""

        if isinstance(datos_cta, dict):

            tipo_cuenta = datos_cta.get(
                "tipo_cuenta",
                ""
            )

            nombre_entidad = datos_cta.get(
                "nombre_entidad",
                ""
            )

            moneda = datos_cta.get(
                "moneda",
                ""
            )

        print(
            "\n[CRUCE] CUENTA PDF:",
            repr(cuenta)
        )

        print(
            "[CRUCE] TIPO ENCONTRADO:",
            repr(tipo_cuenta)
        )

        registros.append(
            {
                "Cuenta": cuenta,
                "Tipo Cuenta": tipo_cuenta,
                "Nombre Entidad": nombre_entidad,
                "Moneda": moneda,
                "Saldo Extracto": float(
                    resultado["saldo"]
                ),
                "Archivo": pdf.name
            }
        )

        print(
            f"Archivo : {pdf.name}"
        )

        print(
            f"Cuenta  : {cuenta}"
        )

        print(
            f"Saldo   : {resultado['saldo']}"
        )

        print("-" * 80)

    print(
        "\nTOTAL REGISTROS:",
        len(registros)
    )

    archivo = exportar_excel(
        registros,
        criterio,
        periodo
    )

    print("\n" + "=" * 80)
    print("ARCHIVO GENERADO")
    print(archivo)
    print("=" * 80)

    return archivo