import json
import re
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

RUTA_SALIDA_DEFAULT = Path(
    r"\\sbbogscl0\vfinanci\gerencia contabilidad impuestos clientes"
    r"\Gerencia contabilidad e impuestos clientes\RAZONABILIDAD New"
    r"\PRUEBAS TRANSVERSALES NEW\Prueba_Efectivo"
)

NOMBRES_MESES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}

ABREV_A_NUM_MES = {
    "ENE": 1, "ENERO": 1, "JAN": 1,
    "FEB": 2, "FEBRERO": 2,
    "MAR": 3, "MARZO": 3,
    "ABR": 4, "ABRIL": 4, "APR": 4,
    "MAY": 5, "MAYO": 5,
    "JUN": 6, "JUNIO": 6,
    "JUL": 7, "JULIO": 7,
    "AGO": 8, "AGOSTO": 8, "AUG": 8,
    "SEP": 9, "SEPT": 9, "SEPTIEMBRE": 9, "SET": 9,
    "OCT": 10, "OCTUBRE": 10,
    "NOV": 11, "NOVIEMBRE": 11,
    "DIC": 12, "DICIEMBRE": 12, "DEC": 12,
}


def obtener_nombre_carpeta_mes(periodo):
    """
    Construye el nombre de carpeta '<NN>_<NombreMes>' (ej. '09_SEP' -> '09_Septiembre').
    Soporta formatos como '09_SEP', '09', '9', 'Septiembre' o '09_Septiembre'.
    """
    texto = str(periodo or "").strip()
    if not texto:
        return "00_Sin_Periodo"

    m_num = re.match(r"^(\d{1,2})(?:[_\-\s]+([A-Za-zÁÉÍÓÚáéíóúñÑ]+))?$", texto)
    if m_num:
        num = int(m_num.group(1))
        if 1 <= num <= 12:
            return f"{num:02d}_{NOMBRES_MESES[num]}"

    clave = texto.upper()
    if clave in ABREV_A_NUM_MES:
        num = ABREV_A_NUM_MES[clave]
        return f"{num:02d}_{NOMBRES_MESES[num]}"

    return re.sub(r'[<>:"/\\|?*]+', "_", texto)


def _obtener_ruta_salida_base():
    """Obtiene la ruta base de salida desde parametros.json o usa la predeterminada."""
    ruta_config = Path(__file__).resolve().parent.parent / "config" / "parametros.json"
    if ruta_config.exists():
        try:
            with open(ruta_config, "r", encoding="utf-8") as f:
                datos = json.load(f)
                if "ruta_salida" in datos and datos["ruta_salida"]:
                    return Path(datos["ruta_salida"])
        except Exception:
            pass
    return RUTA_SALIDA_DEFAULT


RUTA_SALIDA = RUTA_SALIDA_DEFAULT


def exportar_excel(
    registros,
    criterio,
    periodo,
    carpeta_salida=None,
    negocio="Actual"
):
    """
    Exporta los resultados a un archivo Excel formateado.
    Crea automáticamente la carpeta del mes (<NN>_<NombreMes>) y dentro de ella
    la subcarpeta de la ruta/negocio (<carpeta_salida>/<NN>_<NombreMes>/<negocio>/).
    """
    base_salida = Path(carpeta_salida) if carpeta_salida else _obtener_ruta_salida_base()
    carpeta_mes = obtener_nombre_carpeta_mes(periodo)

    # Carpeta del mes y subcarpeta para la ruta / negocio especificado
    salida_negocio = base_salida / carpeta_mes / str(negocio)
    salida_negocio.mkdir(
        parents=True,
        exist_ok=True
    )

    # Eliminar versiones anteriores del mismo criterio dentro de ese mes y negocio
    for archivo_existente in salida_negocio.glob(
        f"Cruce_Efectivo_{criterio}_*.xlsx"
    ):
        try:
            archivo_existente.unlink()
        except Exception:
            pass

    archivo_salida = (
        salida_negocio /
        f"Cruce_Efectivo_{criterio}_{periodo}.xlsx"
    )

    # -------------------------
    # DataFrames
    # -------------------------
    df = pd.DataFrame(registros)

    if not df.empty:
        if "Cuenta" in df.columns:
            df["Cuenta"] = df["Cuenta"].astype(str)

        if "Saldo Extracto" in df.columns:
            df["Saldo Extracto"] = (
                pd.to_numeric(
                    df["Saldo Extracto"],
                    errors="coerce"
                )
                .fillna(0)
                .round(2)
            )

    df_control = pd.DataFrame(
        {
            "Campo": [
                "Negocio / Ruta",
                "Filtro",
                "Periodo",
                "PDF encontrados",
                "PDF procesados"
            ],
            "Valor": [
                str(negocio),
                criterio,
                periodo,
                len(registros),
                len(registros)
            ]
        }
    )

    # -------------------------
    # Crear Excel
    # -------------------------
    with pd.ExcelWriter(
        archivo_salida,
        engine="openpyxl"
    ) as writer:
        df.to_excel(
            writer,
            sheet_name="Extractos",
            index=False
        )
        df_control.to_excel(
            writer,
            sheet_name="Control",
            index=False
        )

    # -------------------------
    # Formato
    # -------------------------
    wb = load_workbook(archivo_salida)

    color_encabezado = PatternFill(
        fill_type="solid",
        fgColor="1F4E78"
    )

    fuente_encabezado = Font(
        color="FFFFFF",
        bold=True
    )

    # ==================================
    # HOJA EXTRACTOS
    # ==================================
    if "Extractos" in wb.sheetnames:
        ws = wb["Extractos"]

        for fila in ws.iter_rows(
            min_row=1,
            max_row=1
        ):
            for celda in fila:
                celda.fill = color_encabezado
                celda.font = fuente_encabezado
                celda.alignment = Alignment(
                    horizontal="center"
                )

        # Formato de datos
        for fila in range(2, ws.max_row + 1):
            # Cuenta
            ws[f"A{fila}"].alignment = Alignment(horizontal="left")
            # Tipo Cuenta
            ws[f"B{fila}"].alignment = Alignment(horizontal="left")
            # Nombre Entidad
            ws[f"C{fila}"].alignment = Alignment(horizontal="left")
            # Moneda
            ws[f"D{fila}"].alignment = Alignment(horizontal="center")
            # Saldo Extracto
            ws[f"E{fila}"].number_format = "#,##0.00"
            ws[f"E{fila}"].alignment = Alignment(horizontal="right")
            # Archivo
            ws[f"F{fila}"].alignment = Alignment(horizontal="left")

        ws.auto_filter.ref = ws.dimensions

        # Anchos de columna
        ws.column_dimensions["A"].width = 18   # Cuenta
        ws.column_dimensions["B"].width = 35   # Tipo Cuenta
        ws.column_dimensions["C"].width = 45   # Nombre Entidad
        ws.column_dimensions["D"].width = 12   # Moneda
        ws.column_dimensions["E"].width = 30   # Saldo Extracto
        ws.column_dimensions["F"].width = 50   # Archivo

    # ==================================
    # HOJA CONTROL
    # ==================================
    if "Control" in wb.sheetnames:
        ws_control = wb["Control"]

        for fila in ws_control.iter_rows(
            min_row=1,
            max_row=1
        ):
            for celda in fila:
                celda.fill = color_encabezado
                celda.font = fuente_encabezado
                celda.alignment = Alignment(
                    horizontal="center"
                )

        ws_control.column_dimensions["A"].width = 25
        ws_control.column_dimensions["B"].width = 30

    wb.save(archivo_salida)
    return archivo_salida
