🌐 Idioma: [English](README.md) | **Español**

# Market Intelligence AI | Colombia

**Inteligencia de mercados automatizada · Python · Forecasting · IA**

[**Explorar el dashboard en vivo**](https://camilalealle.github.io/market-intelligence-ai/) | [Informe ejecutivo](https://camilalealle.github.io/market-intelligence-ai/report.html) | [Historial de automatizaciones](https://github.com/camilalealle/market-intelligence-ai/actions/workflows/update_market_data.yml)

Este proyecto convierte datos económicos públicos en una plataforma de inteligencia de mercados para seguir el comercio minorista colombiano y la confianza del consumidor. No es un dashboard que se construye una vez y queda estático: todo el proceso, desde la obtención de los datos hasta su publicación, está diseñado para ejecutarse automáticamente.

Cuando hay nuevos datos disponibles, el pipeline los descarga y valida, recalcula indicadores, actualiza los pronósticos de seis meses y vuelve a generar el dashboard y los informes ejecutivos. Funciona en la nube con datos públicos, librerías de código abierto y servicios en sus planes gratuitos, sin pagar una licencia de BI ni dejar un computador encendido.

## ¿Qué se puede consultar?

- **Panorama del mercado:** crecimiento, tendencias, estacionalidad y comportamiento de 16 categorías del comercio.
- **Confianza del consumidor:** cómo perciben los hogares su situación económica actual y sus expectativas.
- **Pronósticos:** cómo podrían comportarse los próximos seis meses de datos, con rangos de incertidumbre.
- **Asistente de IA:** permite hacer preguntas sobre el comercio en lenguaje natural. La IA interpreta la pregunta; los datos validados y los cálculos predefinidos proporcionan la respuesta.
- **Informe ejecutivo:** un resumen de dónde crece el mercado, qué merece atención y qué conviene vigilar, con alertas automáticas de seguimiento.

[<img src="images/dashboard-preview.jpg" alt="Dashboard publicado: indicadores, asistente de IA y confianza del consumidor" width="680">](https://camilalealle.github.io/market-intelligence-ai/)

*Vista del dashboard en el lanzamiento (diciembre de 2026). Consulta la versión en vivo para ver los últimos datos validados. El dashboard y los informes están disponibles en español e inglés.*

## ¿Cómo se actualiza?

```text
DANE (Excel) + Fedesarrollo (PDF)
                 ↓
     Python: extracción y validación
                 ↓
 Indicadores, alertas y pronósticos estadísticos
                 ↓
     GitHub Pages: dashboard e informes
                 └──→ datos validados → asistente de IA
```

**GitHub Actions** coordina todo el pipeline y comprueba diariamente a las 8:17 a. m. de Colombia si hay nuevas publicaciones mensuales o revisiones. No es necesario descargar archivos, recalcular pronósticos ni actualizar el dashboard manualmente. Si falla una validación obligatoria, se detiene la publicación en lugar de reemplazar datos válidos por resultados dudosos.

El flujo se ha ejecutado correctamente de forma manual; está pendiente observar la primera actualización programada con una nueva publicación.

## Resultados al lanzamiento — diciembre de 2026

| Evidencia | Resultado |
|---|---:|
| Datos de comercio (ene. 2013–oct. 2026) | 6.640 observaciones |
| Contrastes con cifras comparables del DANE | 96 superados |
| Histórico de confianza (nov. 2001–nov. 2026) | 301 meses |
| Pronósticos | 17 series reales × 6 meses |
| Evaluaciones históricas de pronósticos | 816 |
| Reducción del MAE frente al referente estacional | 22,5% |
| Pruebas automatizadas | 21 Python + 5 JavaScript superadas |

En la evaluación retrospectiva, la política de selección de modelos redujo el error absoluto medio de **11,91 a 9,23 puntos de índice**. Es evidencia del desempeño histórico, no una garantía sobre la precisión futura.

## Herramientas y fuentes

| Herramienta | Propósito |
|---|---|
| Python, pandas, openpyxl, pypdf | Extracción, transformación y validación de datos |
| statsmodels | Pronósticos estadísticos de series temporales |
| JavaScript, Plotly | Dashboard interactivo bilingüe |
| GitHub Actions y Pages | Ejecución programada y publicación web |
| Cloudflare Workers AI (Llama 3.3) | Consultas en lenguaje natural con herramientas controladas |

Datos: [DANE — Encuesta Mensual de Comercio (EMC)](https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc) y [Fedesarrollo — Encuesta de Opinión del Consumidor (EOC)](https://www.fedesarrollo.org.co/series/encuesta-opinion-del-consumidor).

## Documentación técnica

- [Metodología y validación de pronósticos](FORECAST_README.md)
- [Experimentos de comparación de modelos](FORECAST_COMPARISON_README.md)
- [Asistente de IA: arquitectura, herramientas y pruebas](ASSISTANT_README.md)
- [Datos procesados y archivos de validación](data/processed)
- [Flujo automatizado](.github/workflows/update_market_data.yml)

<details>
<summary>Metodología, controles de calidad y limitaciones</summary>

- Los índices de comercio tienen base 2019 = 100. El agregado principal T01 excluye otros vehículos. El crecimiento real no representa ventas en pesos, participación de mercado ni demanda de marcas específicas.
- El pipeline calcula crecimiento interanual real y nominal, mensual sin ajuste estacional, acumulado anual, últimos 12 meses y media móvil trimestral del crecimiento interanual. La aceleración compara esa media con la de los tres meses anteriores.
- Las señales usan umbrales históricos de aceleración absoluta (percentil 75, mínimo 1 punto porcentual) y puntuación z robusta frente a los 36 meses anteriores (|z| ≥ 3,5). Son reglas de seguimiento, no pruebas de significancia ni de causalidad. La estacionalidad descriptiva utiliza medianas de cocientes respecto a una media móvil centrada de 12 meses, normalizadas a media 100. Se excluye el crecimiento implícito de precios de C16; C01/C10 y T01/T03 se excluyen de los contrastes directos con el anexo oficial por diferencias de alcance. C16 se contrasta por separado.
- Se comparan modelos Seasonal Naive, deriva estacional y Holt-Winters. La selección y las bandas empíricas de incertidumbre se basan en validación histórica móvil. Los periodos retrospectivos fueron examinados durante el desarrollo y los datos pueden sufrir revisiones; no es una validación prospectiva independiente. Al lanzamiento, 12 de 17 series superaron el referente estacional en MAE; el MASE medio fue 0,84.
- La EOC de Fedesarrollo aporta los balances ICC, IEC e ICE. Se valida continuidad, límites, cifra publicada y consistencia con la ponderación 60% IEC + 40% ICE, permitiendo redondeos. La extracción se verificó con tres anexos consecutivos de 2026 (septiembre–noviembre). La encuesta cubre cinco ciudades desde noviembre de 2013; no es un censo nacional. Sus balances no son crecimiento de ventas. Aportan contexto, no se usan para predecir ventas ni inferir causalidad.
- Cada fuente tiene su propio periodo de publicación. Si falla la actualización de la EOC, se conserva el último dato validado con aviso (o se informa que no está disponible). Si falla una validación obligatoria del DANE o de los pronósticos, se detiene la publicación.
- El asistente es de solo lectura y responde sobre comercio DANE mediante siete herramientas permitidas. Puede interpretar incorrectamente una pregunta; se muestran la consulta elegida, fuente y periodo para verificarla. Los informes y alertas se generan mediante cálculos validados, no mediante texto inventado por el modelo. Las alertas se publican en la web; no se envían por correo ni notificaciones push.
- La operación actual usa los recursos gratuitos de repositorios públicos y el plan Workers Free. Cambios en las fuentes, cuotas y disponibilidad de servicios pueden requerir mantenimiento. GitHub puede desactivar ejecuciones programadas tras 60 días de inactividad del repositorio. Si las fechas de los datos dejan de avanzar, conviene revisar el historial de Actions.

</details>

<details>
<summary>Ejecutar localmente</summary>

Python 3.14 y Node.js, desde la raíz del repositorio y con un entorno virtual activo:

```bash
python -m pip install -r requirements.txt
python main.py
python -m src.consumer
python -m src.forecast
python -m unittest discover -s tests
python dashboard/build.py
node --test assistant/worker.test.mjs
python -m http.server 8000 --directory site
```

Abrir http://localhost:8000. Se necesita conexión para las fuentes en vivo, Plotly y el endpoint de IA publicado. La documentación del asistente explica su despliegue inicial. Para procesar DANE sin conexión, colocar los Excel correspondientes en `data/raw` y ejecutar `python main.py --local --period YYYY-MM`. Se reprocesa el histórico para incorporar revisiones y se reutilizan pronósticos cuando no cambian los insumos validados. Los datos de confianza pueden conservarse desde el JSON validado.

</details>

---

**Camila Leal Ledesma** — Ingeniera de Producción | Analista de Datos
