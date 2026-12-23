# Inteligencia predictiva — motor de operación

El módulo genera perspectivas de seis meses para 16 categorías comparables del DANE EMC y T01 (comercio minorista excluyendo otros vehículos). Variable: índice de ventas reales, base 2019=100; no ventas monetarias, unidades ni demanda de una empresa.

## Ejecución

Desde la raíz del proyecto y con el entorno virtual activo:

    python -m src.forecast
    python -m unittest discover -s tests
    python dashboard/build.py

La primera ejecución calcula los pronósticos y su backtest. En ejecuciones posteriores reutiliza resultados solo si coinciden los hashes del histórico, código, versiones de dependencias y los tres CSV generados. `python -m src.forecast --force` recalcula. El workflow existente ejecuta el motor después de validar datos y pruebas y antes de generar/publicar el sitio. Un error detiene la publicación.

## Modelo y evaluación

- Candidatos fijos: Seasonal Naive, ajuste de tendencia estacional (mitad de la mediana del último cambio logarítmico interanual) y Holt-Winters (serie en log, tendencia aditiva amortiguada, estacionalidad aditiva de 12 meses). Los métodos anteriores se conservan como helpers para reproducir auditorías; el CLI ya ejecuta este motor.
- Selección en cada origen: MAE sobre los cuatro bloques previos completos y disjuntos de seis meses; solo se selecciona un candidato alternativo si reduce el MAE más del 10% respecto a la base. Modelos que fallan en algún ajuste de selección no son elegibles. Ante un fallo de ajuste final, se utiliza Seasonal Naive.
- Intervalos empíricos por horizonte: magnitud del error absoluto del procedimiento de selección dividida por la mediana de los 12 meses previos a su origen. Se obtienen 31 residuos con objetivos completamente observados, dentro de los 36 meses previos. Se usa el rango ordenado ceil((n+1)*nivel), limitado a n, para las bandas nominales 80% y 95%. Se escala por la mediana previa al origen actual y el límite inferior se restringe a cero. Esta escala evita que observaciones cercanas a cero produzcan bandas logarítmicas explosivas. No se suprimen impactos extremos. Las ventanas de calibración se solapan; no se garantiza cobertura probabilística exacta.
- Evaluación histórica: últimos 48 meses publicados, ocho bloques de seis meses sin solapamiento; 48 pronósticos por serie, 816 en total. En cada origen, selección y calibración usan únicamente objetivos anteriores al origen; el backtest simula la política completa. MAE/RMSE y sesgo en puntos del índice; MASE usa diferencias absolutas estacionales del entrenamiento de cada origen; cobertura indica proporción de datos observados dentro de las bandas. El benchmark en los mismos objetivos es Seasonal Naive.
- Los resultados son retrospectivos y exploratorios: los datos del DANE pueden revisarse, los periodos ya se examinaron al seleccionar candidatos y la calibración comparte observaciones entre orígenes. Las métricas no son garantía de desempeño prospectivo. Las bandas pueden ser amplias para series con cambios estructurales. La cobertura observada de cada serie se muestra junto al pronóstico.

## Artefactos y controles

- forecasts.csv: 102 filas, 17 series x 6 meses, modelo, índice, bandas e intervalo de crecimiento interanual.
- model_performance.csv: 17 filas, desempeño histórico de la política frente al modelo base y modelo actualmente seleccionado (no deben confundirse).
- forecast_backtest.csv: 816 filas, predicciones y valores observados con origen/horizonte, bandas y cobertura.
- forecast_report.json: metodología, métricas agregadas y por horizonte/serie, firma de origen y hashes de artefactos.

Los datos son los últimos disponibles, no necesariamente los meses inmediatamente posteriores a la fecha calendario de consulta. Por ejemplo, con último dato en octubre de 2026 se proyecta noviembre de 2026 a abril de 2027. Los pronósticos no representan participaciones de mercado ni recomendaciones automáticas de inventario.

La comparación de cinco modelos y la comparación reducida se mantienen como investigaciones reproducibles en `data/forecast_model_comparison*`. Ver `FORECAST_COMPARISON_README.md`. La auditoría del piloto histórico no evalúa este motor. El historial de Git conservará las sucesivas actualizaciones publicadas; una evaluación prospectiva con datos tal como fueron publicados queda pendiente.
