# Market Intelligence AI — fase 1
Extraer este ZIP dentro de la carpeta existente. No reemplaza data/raw ni .venv.
Ejecutar desde la raíz: python main.py
Prueba sin red con el histórico de octubre: python main.py --local --period 2026-10
Salida: data/processed/market_indices.csv. Incluye etiquetas originales y claves estables.
El CSV se sustituye de forma atómica tras validar las dos hojas históricas. La descarga en línea también obtiene el anexo minorista, pero aún no lo integra. Cada ejecución descarga y reprocesa; la detección de cambios y GitHub Actions quedan para la fase siguiente. Los cambios de etiquetas detienen el proceso para revisión. No incluye dashboard ni IA.
