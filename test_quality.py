from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("data/raw")

files = list(
    RAW_DIR.glob("anex-EMC-SeriesIndiceEmpalmados-*.xlsx")
)

if len(files) != 1:
    raise RuntimeError(
        f"Se esperaba un archivo histórico. Encontrados: {len(files)}"
    )

file = files[0]

MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12
}

for sheet in ["1.1", "1.2"]:

    print("\n" + "=" * 70)
    print(f"VALIDACIÓN DE LA HOJA {sheet}")
    print("=" * 70)

    raw = pd.read_excel(
        file,
        sheet_name=sheet,
        header=None,
        engine="openpyxl"
    )

    # Identificar dinámicamente la fila de encabezados
    header_row = next(
        i for i, row in raw.iterrows()
        if {"Año", "Mes"}.issubset(
            set(row.dropna().astype(str).str.strip())
        )
    )

    df = raw.iloc[header_row + 1:].copy()

    
    df.columns = raw.iloc[header_row].astype(str).str.strip()

    # Eliminar columnas sin encabezado
    valid_columns = (
        df.columns.notna()
        & ~df.columns.isin(["", "nan", "NaN", "None"])
    )

    df = df.loc[:, valid_columns].copy()

    # Conservar exclusivamente filas mensuales
    df["Mes"] = (
        df["Mes"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    df = df[df["Mes"].isin(MONTHS)].copy()

    # Completar años provenientes de celdas combinadas
    df["Año"] = pd.to_numeric(
        df["Año"],
        errors="coerce"
    ).ffill()

    df["fecha"] = pd.to_datetime({
        "year": df["Año"],
        "month": df["Mes"].map(MONTHS),
        "day": 1
    })

    df = df.sort_values("fecha")

    # Identificar columnas de indicadores
    indicators = [
        col for col in df.columns
        if col not in ["Año", "Mes", "fecha"]
    ]

    values = df[indicators].apply(
        pd.to_numeric,
        errors="coerce"
    )

    expected_dates = pd.date_range(
        start="2013-01-01",
        end=df["fecha"].max(),
        freq="MS"
    )

    missing_dates = expected_dates.difference(df["fecha"])

    print("Primera fecha:", df["fecha"].min())
    print("Última fecha:", df["fecha"].max())
    print("Periodos encontrados:", len(df))
    print("Periodos esperados:", len(expected_dates))
    print("Indicadores:", len(indicators))
    print("Fechas duplicadas:", df["fecha"].duplicated().sum())
    print("Meses faltantes:", len(missing_dates))
    print("Valores faltantes o no numéricos:", values.isna().sum().sum())
    print("Valores negativos o cero:", (values <= 0).sum().sum())
    print("Valores infinitos:", np.isinf(values.to_numpy()).sum())

    print("\nINDICADORES DISPONIBLES:")

    for i, indicator in enumerate(indicators, start=1):
        print(f"{i}. {indicator}")

    print("\nVALORES FALTANTES POR INDICADOR:")
    print(values.isna().sum().to_string())

print("\nValidación completada.")