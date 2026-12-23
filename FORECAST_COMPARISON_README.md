# Comparación de modelos predictivos — investigación, no producción

Resultados calculados a partir de market_indices.csv del repositorio, publicación EMC de octubre de 2026. Las 17 series son C01–C16 y T01 (índices reales mensuales). El script y los resultados son reproducibles y no modifican el pipeline, el dashboard, requirements.txt ni GitHub Actions.

## Reproducción opcional (no necesaria para instalar el próximo componente)
En la raíz del proyecto, con el piloto anterior incorporado:

    python -m pip install --only-binary=:all: statsmodels==0.14.6
    python -m src.forecast_model_comparison
    python -m src.forecast_model_comparison --reduced --dest data/forecast_model_comparison_reduced

Verificado con Python 3.12, pandas 2.2.3, NumPy 2.3.5, SciPy 1.17.0 y statsmodels 0.14.6. Existe rueda binaria de statsmodels 0.14.6 para Windows AMD64/Python 3.14; el comportamiento con la instalación concreta de la usuaria aún debe comprobarse.

## Protocolo

- 8 bloques exteriores consecutivos y sin solapamiento de seis meses (noviembre 2022–octubre 2026); 48 predicciones por serie y método. Cada modelo se ajusta en el origen utilizando únicamente historia anterior al objetivo.
- Modelos: Seasonal Naive (base); ajuste estacional de tendencia y regresión log-estacional del piloto; Holt-Winters logarítmico aditivo con tendencia amortiguada y estacionalidad 12; SARIMA(0,1,1)(0,1,1,12) sobre log.
- La política conservadora elige según MAE de los cuatro bloques anteriores (24 meses), únicamente si el candidato tuvo ajustes exitosos y su MAE es más de 10% inferior a la base. Si falla el ajuste en el origen exterior, usa la base; los candidatos fijos también usan la base ante fallos, reportados por separado. El umbral es heurístico, no una prueba de significancia.
- MASE divide el error absoluto por la media de diferencias estacionales absolutas de cada conjunto de entrenamiento. El MAE global se expresa en puntos del índice y agrega todas las series/horizontes, no en pesos ni en porcentaje.
- La comparación reducida excluye regresión log-estacional y SARIMA tras examinar la comparación completa; por eso es exploratoria, no una evaluación independiente. La historia contiene revisiones del DANE. No interpretar los resultados como garantías futuras. No se han recalibrado intervalos para los nuevos modelos; se requiere validación antes de publicar pronósticos.

## Resultados de investigación

Se incluyen dos carpetas de resultados: comparación completa y reducida. Cada una contiene el informe JSON, métricas por serie, predicciones y errores reproducibles, decisiones de la política y fallos. La política reducida logra MAE 9,234 frente a 11,914 de la base (22,5% menos), MASE 0,840 y mejora en 12/17 series. El reemplazo de los modelos actuales todavía no está autorizado para producción.
