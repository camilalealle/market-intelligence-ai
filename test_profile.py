from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")

files = sorted(RAW_DIR.glob("*.xlsx"))

if not files:
    raise FileNotFoundError("No se encontraron archivos Excel.")

for file in files:

    print("\n" + "=" * 80)
    print(f"ARCHIVO: {file.name}")
    print("=" * 80)

    with pd.ExcelFile(file, engine="openpyxl") as excel:

        print(f"Cantidad de hojas: {len(excel.sheet_names)}")

        for sheet in excel.sheet_names:

            df = excel.parse(sheet, header=None)

            print(f"\nHoja: {sheet}")
            print(f"Filas: {df.shape[0]}")
            print(f"Columnas: {df.shape[1]}")

            print("Contenido inicial:")

            preview = (
                df.head(8)
                .dropna(axis=1, how="all")
                .iloc[:, :6]
            )

            print(preview.to_string(index=False, header=False))

print("\nInspección estructural completada.")