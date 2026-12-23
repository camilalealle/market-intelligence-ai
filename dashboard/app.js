'use strict';
const D=window.MARKET_DATA;let en=false;const $=id=>document.getElementById(id);const tr=(a,b)=>en?b:a;
const names=['Alimentos y bebidas sin alcohol','Alcohol y tabaco','Vestuario y textiles','Calzado y cuero','Farmacéuticos','Aseo personal y cosméticos','Electrodomésticos y muebles','Utensilios domésticos','Aseo del hogar','Informática y telecomunicaciones','Libros y papelería','Ferretería y pinturas','Otras mercancías','Repuestos de vehículos','Combustibles','Vehículos y motocicletas de uso personal'];
const english=['Food and non-alcoholic beverages','Alcohol and tobacco','Clothing and textiles','Footwear and leather','Pharmaceuticals','Personal care and cosmetics','Appliances and furniture','Household utensils','Household cleaning','IT and telecommunications','Books and stationery','Hardware and paints','Other merchandise','Vehicle parts','Motor fuels','Personal-use vehicles and motorcycles'];
const totals=[['Total sin otros vehículos','Total excluding other vehicles'],['Total sin vehículos','Total excluding vehicles'],['Total sin otros vehículos ni combustibles','Total excluding other vehicles and fuels'],['Total sin vehículos ni combustibles','Total excluding vehicles and fuels']];
const name=id=>id.startsWith('C')?(en?english:names)[Number(id.slice(1))-1]:totals[Number(id.slice(1))-1][en?1:0];
const fmt=(v,s='%')=>v==null?'—':new Intl.NumberFormat(en?'en-US':'es-CO',{minimumFractionDigits:1,maximumFractionDigits:1}).format(v)+s;
const signal=s=>({insufficient_history:tr('Historial insuficiente','Insufficient history'),stable_momentum:tr('Impulso estable','Stable momentum'),accelerating_expansion:tr('Expansión acelerada','Accelerating expansion'),slowing_expansion:tr('Expansión desacelerada','Slowing expansion'),easing_contraction:tr('Contracción moderándose','Easing contraction'),deepening_contraction:tr('Contracción intensificada','Deepening contraction'),neutral:tr('Neutral','Neutral')})[s]||s;
const layout={font:{family:'system-ui, sans-serif',color:'#34495e',size:12},paper_bgcolor:'white',plot_bgcolor:'white',margin:{l:55,r:20,t:35,b:50},hoverlabel:{namelength:-1}};
// Mobile layouts use the same data as desktop, with more room for labels.
const compactViewport=window.matchMedia('(max-width: 700px)');
function wrapChartText(value,limit){
 const lines=[];
 for(const word of value.split(' ')){
  if(lines.length&&lines.at(-1).length+word.length+1<=limit)lines[lines.length-1]+=' '+word;
  else lines.push(word);
 }
 return lines.join('<br>');
}
function plot(id,data,extra={}){
 const el=$(id);
 if(!window.Plotly){el.textContent=tr('No se pudo cargar Plotly. Revisa tu conexión.','Plotly could not load. Check your connection.');return;}
 const options={...layout,...extra};
 const compact=compactViewport.matches;
 if(compact){
  options.font={...layout.font,size:11};
  options.margin={l:44,r:12,t:18,b:42,...(id==='matrix'?{l:54,t:54,b:78}:{}),...(id==='forecastChart'?{l:56,b:82}:{}),...(id==='trend'?{b:68}:{})};
  if(extra.title){
   const title=wrapChartText(typeof extra.title==='string'?extra.title:extra.title.text,29);
   options.title={text:title,font:{size:13},x:.5,xanchor:'center'};
   options.margin.t=title.includes('<br>')?60:40;
  }
  options.xaxis={...extra.xaxis,automargin:true,nticks:id==='season'?12:4,tickfont:{size:10}};
  options.yaxis={...extra.yaxis,automargin:true,tickfont:{size:10}};
  if(id==='season')options.xaxis.tickangle=-45;
  if(extra.legend)options.legend={...extra.legend,orientation:'h',x:0,yanchor:'top',y:-.18,font:{size:10}};
  if(id==='matrix'&&extra.annotations)options.annotations=extra.annotations.map(a=>({...a,text:wrapChartText(a.text,17),align:a.x?'right':'left',font:{...a.font,size:9}}));
 }
 return Plotly.react(id,data,options,{responsive:true,displaylogo:false,displayModeBar:compact?false:'hover',scrollZoom:false});
}
// The narrow ranking uses labels above the bars, so even long category names
// remain legible. All bars share one linear scale and a common zero baseline.
function drawRanking(cats){
 const el=$('ranking');
 if(!compactViewport.matches){
  if(el.classList.contains('mobile-ranking')){el.replaceChildren();el.classList.remove('mobile-ranking');}
  plot('ranking',[{x:cats.map(r=>r.yoy_pct),y:cats.map(r=>name(r.series_id)),type:'bar',orientation:'h',marker:{color:cats.map(r=>r.yoy_pct>=0?'#087c80':'#b54747')},text:cats.map(r=>fmt(r.yoy_pct)),textposition:'outside',cliponaxis:false,hovertemplate:'%{x:.2f}%<extra></extra>'}],{margin:{l:10,r:65,t:10,b:40},yaxis:{autorange:'reversed',automargin:true},xaxis:{ticksuffix:'%'}});
  return;
 }
 if(!el.classList.contains('mobile-ranking')){
  if(window.Plotly&&el.classList.contains('js-plotly-plot'))Plotly.purge(el);
  el.classList.add('mobile-ranking');
 }
 const values=cats.map(r=>r.yoy_pct).filter(Number.isFinite);
 const lo=Math.min(0,...values),hi=Math.max(0,...values),span=hi-lo||1;
 const zero=-lo/span*100;
 el.replaceChildren(...cats.map(r=>{
  const row=document.createElement('div');row.className='ranking-row';
  const label=document.createElement('div');label.className='ranking-label';
  const title=document.createElement('span');title.textContent=name(r.series_id);
  const value=document.createElement('strong');value.textContent=fmt(r.yoy_pct);
  value.className=r.yoy_pct>=0?'positive':'negative';
  label.append(title,value);
  const track=document.createElement('div');track.className='ranking-track';track.setAttribute('aria-hidden','true');
  const baseline=document.createElement('i');baseline.className='ranking-zero';baseline.style.left=zero+'%';
  const bar=document.createElement('i');bar.className='ranking-bar '+(r.yoy_pct<0?'negative':'positive');
  const position=Number.isFinite(r.yoy_pct)?(r.yoy_pct-lo)/span*100:zero;
  bar.style.left=Math.min(zero,position)+'%';bar.style.width=Math.abs(position-zero)+'%';
  track.append(baseline,bar);row.append(label,track);return row;
 }));
}
function trends(){const id=$('series').value;const rows=D.market_kpis.filter(r=>r.series_id===id);const n=Number($('range').value);const traces=['real','nominal'].map((k,i)=>{const a=rows.filter(r=>r.index_type===k).slice(-n);return {x:a.map(r=>r.date),y:a.map(r=>r.yoy_pct),name:k==='real'?tr('Real','Real'):tr('Nominal','Nominal'),type:'scatter',mode:'lines',line:{color:i?'#7186a0':'#087c80',width:2}}});plot('trend',traces,{title:tr('Crecimiento interanual (%)','Year-over-year growth (%)'),legend:{orientation:'h'},yaxis:{ticksuffix:'%',zeroline:true}});const s=D.seasonality.filter(r=>r.series_id===id);plot('season',[{x:s.map(r=>new Intl.DateTimeFormat(en?'en':'es',{month:'short',timeZone:'UTC'}).format(new Date(Date.UTC(2020,r.month-1,1)))),y:s.map(r=>r.seasonal_index),type:'bar',marker:{color:'#557c9b'},customdata:s.map(r=>r.observations),hovertemplate:'%{y:.1f} · n=%{customdata}<extra></extra>'}],{title:tr('Estacionalidad descriptiva (media mensual = 100)','Descriptive seasonality (monthly mean = 100)'),yaxis:{rangemode:'tozero'},shapes:[{type:'line',xref:'paper',x0:0,x1:1,y0:100,y1:100,line:{dash:'dot',color:'#52677b'}}]});}
function render(){if(document.documentElement.lang!==(en?'en':'es'))document.documentElement.lang=en?'en':'es';$('lang').textContent=en?'Español':'English';$('title').textContent=tr('Inteligencia de mercados','Market intelligence');$('subtitle').textContent=tr('Comercio colombiano · DANE y Fedesarrollo','Colombian retail · DANE and Fedesarrollo');$('meta').textContent=tr('Último periodo: ','Latest period: ')+D.snapshot.period+ ' · DANE EMC · '+tr('Datos sujetos a revisión','Data subject to revision');const real=D.snapshot.market.find(r=>r.index_type==='real'),nom=D.snapshot.market.find(r=>r.index_type==='nominal');const prev=D.market_kpis.filter(r=>r.series_id==='T01'&&r.date.slice(0,7)<D.snapshot.period);const pr=prev.filter(r=>r.index_type==='real').at(-1),pn=prev.filter(r=>r.index_type==='nominal').at(-1);const cards=[[tr('Crecimiento real interanual','Real YoY growth'),real.yoy_pct,pr?.yoy_pct],[tr('Crecimiento nominal interanual','Nominal YoY growth'),nom.yoy_pct,pn?.yoy_pct],[tr('Real acumulado anual','Real year to date'),real.ytd_pct,pr?.ytd_pct],[tr('Real últimos 12 meses','Real rolling 12 months'),real.rolling12_pct,pr?.rolling12_pct]];$('cards').replaceChildren(...cards.map(([label,v,prior])=>{const e=document.createElement('div');e.className='card';const a=document.createElement('small');a.textContent=label;const b=document.createElement('strong');b.textContent=fmt(v);b.className=v>=0?'positive':'negative';const c=document.createElement('small');c.textContent=name('T01');const delta=document.createElement('span');delta.className='delta';delta.textContent=prior==null||v==null?'—':(v-prior>0?'+':'')+fmt(v-prior,' pp')+tr(' vs. mes anterior',' vs. prior month');e.append(a,b,c,delta);return e;}));const cats=[...D.snapshot.categories].sort((a,b)=>b.yoy_pct-a.yoy_pct);$('rankingTitle').textContent=tr('Ranking de categorías','Category ranking');$('rankingNote').textContent=tr('Variación real interanual; no representa participación de mercado.','Real year-over-year growth; not market share.');drawRanking(cats);$('trendTitle').textContent=tr('Tendencias y estacionalidad','Trends and seasonality');$('seriesLabel').textContent=tr('Serie','Series');$('rangeLabel').textContent=tr('Meses','Months');const selected=$('series').value||'T01';$('series').replaceChildren(...['T01','T02','T03','T04',...cats.map(r=>r.series_id).sort()].map(id=>new Option(name(id),id)));$('series').value=selected;trends();$('matrixTitle').textContent=tr('Matriz de dinamismo','Momentum matrix');$('matrixNote').textContent=tr('Eje X: crecimiento interanual medio de 3 meses. Eje Y: cambio frente a los 3 meses anteriores (pp).','X: mean YoY growth over 3 months. Y: change versus preceding 3 months (pp).');plot('matrix',[{x:cats.map(r=>r.trend3_pct),y:cats.map(r=>r.acceleration_pp),mode:'markers',text:cats.map(r=>name(r.series_id)),customdata:cats.map(r=>name(r.series_id)),hovertemplate:'%{customdata}<br>%{x:.2f}% · %{y:.2f} pp<extra></extra>',marker:{size:12,color:cats.map(r=>r.trend3_pct<0?'#b54747':r.acceleration_pp<0?'#b7791f':'#087c80')},type:'scatter'}],{xaxis:{title:tr('Tendencia (%)','Trend (%)'),zeroline:true},yaxis:{title:tr('Aceleración (pp)','Acceleration (pp)'),zeroline:true},annotations:[[0,1,tr('Recuperación','Recovery')],[1,1,tr('Expansión acelerada','Accelerating expansion')],[0,0,tr('Contracción intensificada','Deepening contraction')],[1,0,tr('Expansión desacelerada','Slowing expansion')]].map(([x,y,text])=>({xref:'paper',yref:'paper',x,y,text,showarrow:false,xanchor:x?'right':'left',yanchor:y?'bottom':'top',font:{size:10,color:'#52677b'}})),margin:{l:65,r:25,t:45,b:65}});$('signalsTitle').textContent=tr('Señales comerciales','Market signals');const heads=[tr('Categoría','Category'),tr('Real interanual','Real YoY'),tr('Tendencia 3m','3m trend'),tr('Aceleración','Acceleration'),tr('Señal','Signal'),tr('Anomalía','Anomaly')];$('thead').innerHTML='';const hr=document.createElement('tr');heads.forEach(h=>{const e=document.createElement('th');e.textContent=h;hr.append(e)});$('thead').append(hr);$('signals').replaceChildren(...cats.map(r=>{const row=document.createElement('tr');[name(r.series_id),fmt(r.yoy_pct),fmt(r.trend3_pct),fmt(r.acceleration_pp,' pp'),signal(r.signal),r.anomaly==null?'—':r.anomaly?tr('Sí','Yes'):tr('No','No')].forEach(v=>{const e=document.createElement('td');e.textContent=v;if(v===signal(r.signal)){e.className='badge '+r.signal;e.title=tr('Umbral histórico: ','Historical threshold: ')+fmt(r.threshold_pp,' pp')}row.append(e)});return row}));executive(cats,real,nom);renderConsumer();renderForecast();$('methodTitle').textContent=tr('Metodología y calidad','Methodology and quality');$('method').textContent=tr('Índices base 2019=100. T01 excluye otros vehículos. C16 corresponde a vehículos automotores y motocicletas principalmente de uso de los hogares (DANE). Las señales usan umbrales históricos y MAD; no son pruebas de significancia ni recomendaciones de inversión. Estacionalidad descriptiva ajustada por tendencia.','Indices base 2019=100. T01 excludes other vehicles. C16 covers motor vehicles and motorcycles mainly for household use (DANE). Signals use historical thresholds and MAD; not significance tests or investment recommendations. Descriptive detrended seasonality.');$('quality').textContent=tr('Comparaciones oficiales superadas: ','Official comparisons passed: ')+D.validation.checks+' · '+tr('Series excluidas de contraste: ','Series excluded from cross-check: ')+D.validation.excluded_series.join(', ');}
$('lang').onclick=()=>{en=!en;render()};$('series').onchange=trends;$('range').onchange=trends;$('forecastSeries').onchange=drawForecast;render();
// Redraw only when crossing the layout breakpoint; Plotly handles ordinary resize.
compactViewport.addEventListener('change',render);

function executive(cats,real,nom){
 const pos=cats.filter(r=>r.yoy_pct>0),neg=cats.filter(r=>r.yoy_pct<0),top=cats[0],slow=[...cats].filter(r=>r.signal==='slowing_expansion'||r.signal==='deepening_contraction').sort((a,b)=>a.acceleration_pp-b.acceleration_pp)[0];
 $('execTitle').textContent=tr('Panorama ejecutivo','Executive overview');
 $('reportLink').textContent=tr('Abrir informe ejecutivo','Open executive briefing');$('reportLink').href=en?'report-en.html':'report.html';
 const lines=[tr(`El mercado registra ${fmt(real.yoy_pct)} de variación real interanual y ${fmt(nom.yoy_pct)} nominal.`,`The market records ${fmt(real.yoy_pct)} real and ${fmt(nom.yoy_pct)} nominal YoY growth.`),tr(`${pos.length} de ${cats.length} categorías crecen y ${neg.length} se contraen. Lidera ${name(top.series_id)} (${fmt(top.yoy_pct)}).`,`${pos.length} of ${cats.length} categories grow and ${neg.length} contract. ${name(top.series_id)} leads (${fmt(top.yoy_pct)}).`)];
 if(slow)lines.push(tr(`Seguimiento: ${name(slow.series_id)} registra una tendencia de ${fmt(slow.trend3_pct)} y un cambio de ${fmt(slow.acceleration_pp,' pp')} frente al trimestre móvil anterior.`,`Watch: ${name(slow.series_id)} records a ${fmt(slow.trend3_pct)} trend and a ${fmt(slow.acceleration_pp,' pp')} change versus the preceding three months.`));
 $('exec').replaceChildren(...lines.map(t=>{const p=document.createElement('p');p.textContent=t;return p}));
 $('signalNote').textContent=tr('La señal combina la tendencia media de tres meses y su aceleración. Una anomalía evalúa solo el crecimiento del último mes frente a los 36 meses anteriores (|z robusto| ≥ 3,5). No son pruebas de significancia.','Signals combine the three-month mean trend and its acceleration. An anomaly evaluates only the latest monthly YoY rate against the prior 36 months (|robust z| ≥ 3.5). These are not significance tests.');
 $('nav').replaceChildren(...[['overview','Resumen','Overview'],['assistant','Consultar IA','Ask AI'],['consumer','Consumidores','Consumers'],['categories','Categorías','Categories'],['history','Tendencias','Trends'],['predictive','Pronóstico','Forecast'],['momentum','Dinamismo','Momentum'],['alerts','Señales','Signals'],['about','Metodología','Methodology']].map(([id,a,b])=>{const el=document.createElement('a');el.href='#'+id;el.textContent=tr(a,b);return el}));
 $('aboutTitle').textContent=tr('Sobre esta plataforma','About this platform');$('aboutText').textContent=tr('Proyecto de portafolio de Camila Leal Ledesma. Integra estadísticas oficiales y una encuesta de confianza, validación reproducible y análisis comercial en un flujo diseñado para reducir trabajo manual.','Portfolio project by Camila Leal Ledesma. Integrates official statistics and a confidence survey, reproducible validation and commercial analytics in a workflow designed to reduce manual work.');$('flow').textContent=tr('DANE + Fedesarrollo → Python → Validación → Indicadores y pronósticos → GitHub Actions → Dashboard','DANE + Fedesarrollo → Python → Validation → KPIs and forecasts → GitHub Actions → Dashboard');
}


function forecastModel(model){
 const names={seasonal_naive:tr('Estacional ingenuo','Seasonal naive'),seasonal_drift:tr('Estacional con ajuste de tendencia','Seasonal drift'),holt_winters:'Holt-Winters'};
 return names[model]||model;
}
function renderForecast(){
 const select=$('forecastSeries'), selected=select.value||'T01';
 select.replaceChildren(...['T01',...D.snapshot.categories.map(c=>c.series_id).sort()].map(id=>new Option(name(id),id)));
 select.value=selected;
 $('forecastTitle').textContent=tr('Inteligencia predictiva','Predictive intelligence');
 $('forecastIntro').textContent=tr('Perspectivas de ventas reales: seis meses después del último dato publicado. No son pronósticos de ventas en pesos.','Real sales outlook: six months after the latest published observation. These are not monetary sales forecasts.');
 $('forecastSelectorLabel').textContent=tr('Mercado o categoría','Market or category');
 $('forecastMethodTitle').textContent=tr('Metodología, validación y datos descargables','Methodology, validation and downloadable data');
 $('forecastMethod').textContent=tr('Selección mensual entre Seasonal Naive, ajuste de tendencia y Holt-Winters: un modelo alternativo debe reducir el MAE en más del 10% en los cuatro bloques previos de seis meses. Bandas empíricas con errores absolutos normalizados por la mediana de los 12 meses anteriores, usando 31 orígenes previos por horizonte. Evaluación retrospectiva de 8 bloques de 6 meses por serie, sobre datos revisados del DANE; no es una evaluación prospectiva ni garantiza cobertura futura. MAE en puntos del índice; MASE escala los errores por la variación estacional absoluta de entrenamiento.','Monthly selection among Seasonal Naive, seasonal drift and Holt-Winters: an alternative must reduce MAE by more than 10% across four previous six-month blocks. Empirical bands use absolute errors scaled by the preceding 12-month median, from 31 prior origins per horizon. Retrospective evaluation of eight six-month blocks per series on revised DANE data; not prospective validation or guaranteed future coverage. MAE in index points; MASE scales errors by the training seasonal absolute difference.');
 $('forecastDownload').textContent=tr('Pronósticos (CSV)','Forecasts (CSV)');
 $('performanceDownload').textContent=tr('Métricas por serie (CSV)','Metrics by series (CSV)');
 $('backtestDownload').textContent=tr('Backtesting (CSV)','Backtesting (CSV)');
 drawForecast();
}
function drawForecast(){
 const id=$('forecastSeries').value;
 const f=D.forecasts.filter(r=>r.series_id===id).sort((a,b)=>a.horizon-b.horizon);
 const m=D.forecast_report.series.find(r=>r.series_id===id);
 const hist=D.market_kpis.filter(r=>r.series_id===id&&r.index_type==='real').sort((a,b)=>a.date.localeCompare(b.date)).slice(-36);
 const last=hist.at(-1),x=[last.date,...f.map(r=>r.date)];
 const labels=[
  [tr('Modelo para este pronóstico','Current forecast model'),forecastModel(m.model),m.model!==m.selected_model?tr('Respaldo por fallo del modelo seleccionado','Fallback after selected model failure'):''],
  [tr('MAE histórico de la política','Historical policy MAE'),fmt(m.mae,' pts'),tr('Referencia: ','Baseline: ')+fmt(m.baseline_mae,' pts')],
  [tr('Cobertura observada 80% / 95%','Observed 80% / 95% coverage'),fmt(100*m.coverage80)+' / '+fmt(100*m.coverage95),tr('48 pronósticos históricos por serie','48 historical predictions per series')]
 ];
 $('forecastMetrics').replaceChildren(...labels.map(([label,value,note])=>{
  const e=document.createElement('div');e.className='forecast-metric';
  const a=document.createElement('small');a.textContent=label;
  const b=document.createElement('strong');b.textContent=value;
  const c=document.createElement('small');c.textContent=note;
  e.append(a,b,c);return e;
 }));
 const bound=(key)=>[last.index_value,...f.map(r=>r[key])];
 const traces=[
 {x,y:bound('lower95'),mode:'lines',line:{width:0},showlegend:false,hoverinfo:'skip',type:'scatter'},
 {x,y:bound('upper95'),mode:'lines',line:{width:0},fill:'tonexty',fillcolor:'rgba(8,124,128,.13)',name:tr('Banda 95%','95% band'),hoverinfo:'skip',type:'scatter'},
 {x,y:bound('lower80'),mode:'lines',line:{width:0},showlegend:false,hoverinfo:'skip',type:'scatter'},
 {x,y:bound('upper80'),mode:'lines',line:{width:0},fill:'tonexty',fillcolor:'rgba(8,124,128,.24)',name:tr('Banda 80%','80% band'),hoverinfo:'skip',type:'scatter'},
 {x:hist.map(r=>r.date),y:hist.map(r=>r.index_value),name:tr('Observado','Observed'),type:'scatter',mode:'lines',line:{color:'#24415a',width:2.5},hovertemplate:'%{y:.1f}<extra></extra>'},
 {x,y:[last.index_value,...f.map(r=>r.forecast)],name:tr('Pronóstico','Forecast'),type:'scatter',mode:'lines+markers',line:{color:'#087c80',width:2.5,dash:'dash'},marker:{size:6},hovertemplate:'%{y:.1f}<extra></extra>'}
 ];
 plot('forecastChart',traces,{margin:{l:60,r:18,t:20,b:72},legend:{orientation:'h',x:0,y:-.24},hovermode:'x unified',xaxis:{type:'date'},yaxis:{title:tr('Índice real (2019 = 100)','Real index (2019 = 100)'),rangemode:'normal'},shapes:[{type:'line',xref:'x',yref:'paper',x0:last.date,x1:last.date,y0:0,y1:1,line:{dash:'dot',color:'#7186a0',width:1}}]});
 $('forecastNote').textContent=tr('Las bandas expresan incertidumbre histórica, no garantías. La cobertura mostrada evalúa la política de selección, no solamente el modelo elegido hoy. Los meses pronosticados pueden haber transcurrido sin que el DANE haya publicado todavía sus datos.','Bands express historical uncertainty, not guarantees. Displayed coverage assesses the selection policy, not just the model chosen today. Forecast months may already have elapsed while DANE data remain unpublished.');
 const cols=[tr('Mes','Month'),tr('Índice real previsto','Forecast real index'),tr('Variación interanual prevista','Forecast YoY growth'),tr('Rango 95% de crecimiento (%)','95% growth range (%)')];
 const hr=document.createElement('tr');
 cols.forEach(c=>{const th=document.createElement('th');th.textContent=c;hr.append(th)});
 $('forecastHead').replaceChildren(hr);
 $('forecastRows').replaceChildren(...f.map(r=>{
  const row=document.createElement('tr');
  const month=new Intl.DateTimeFormat(en?'en-US':'es-CO',{month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(r.date+'T00:00:00Z'));
  [month,fmt(r.forecast,''),fmt(r.yoy_pct),fmt(r.yoy_lower95_pct)+' a '+fmt(r.yoy_upper95_pct)].forEach((v,i)=>{const e=document.createElement('td');e.textContent=i===3&&en?v.replace(' a ',' to '):v;row.append(e)});
  return row;
 }));
}

function renderConsumer(){
 const c=D.consumer||{status:'unavailable'};
 $('consumerTitle').textContent=tr('Confianza del consumidor','Consumer confidence');
 const hasData=Boolean(c.history?.length);
 $('consumerMetrics').hidden=!hasData;$('consumerChart').hidden=!hasData;
 $('consumerReading').hidden=!hasData;$('consumerNote').hidden=!hasData;
 $('consumerSource').hidden=!hasData;$('consumerDownload').hidden=!hasData;
 if(!hasData){$('consumerStatus').textContent=tr('Fuente complementaria temporalmente no disponible. El análisis del comercio sigue disponible.','Complementary source temporarily unavailable. Retail analysis remains available.');return;}
 const h=c.history,latest=h.at(-1),prior=h.at(-2),change=latest.icc-prior.icc;
 const signed=(v,s='%')=>(v>0?'+':'')+fmt(v,s);
 $('consumerStatus').textContent=tr('Fedesarrollo · Encuesta de Opinión del Consumidor · ','Fedesarrollo · Consumer Opinion Survey · ')+c.period+(c.status==='retained'?tr(' · Actualización no verificada; último dato validado',' · Refresh not verified; last validated data'):'');
 const metrics=[[tr('Confianza (ICC)','Confidence (CCI)'),latest.icc,signed(change,' pp')+tr(' vs. mes anterior',' vs. prior month')],[tr('Expectativas (IEC)','Expectations'),latest.iec,tr('Perspectivas de los hogares','Household expectations')],[tr('Condiciones actuales (ICE)','Current conditions'),latest.ice,tr('Percepción de la situación actual','Perceived current situation')]];
 $('consumerMetrics').replaceChildren(...metrics.map(([label,v,detail])=>{const card=document.createElement('div');card.className='card';const a=document.createElement('small');a.textContent=label;const b=document.createElement('strong');b.className=v>=0?'positive':'negative';b.textContent=signed(v);const d=document.createElement('small');d.textContent=detail;card.append(a,b,d);return card;}));
 const aligned=h.find(r=>r.period===D.snapshot.period);
 const real=D.snapshot.market.find(r=>r.index_type==='real');
 $('consumerReading').textContent=aligned?tr(`En ${D.snapshot.period}, el comercio real varió ${signed(real.yoy_pct)} interanual y el balance de confianza fue ${signed(aligned.icc)}. Son indicadores distintos: no demuestran causalidad.`,`In ${D.snapshot.period}, real retail changed ${signed(real.yoy_pct)} YoY and consumer confidence recorded a ${signed(aligned.icc)} balance. These are different indicators, not causal evidence.`):tr('No hay dato de confianza para el último mes de comercio publicado.','No confidence observation is available for the latest published retail month.');
 const recent=h.slice(-24);
 plot('consumerChart',[{x:recent.map(r=>r.period+'-01'),y:recent.map(r=>r.icc),type:'scatter',mode:'lines+markers',line:{color:'#087c80',width:2},name:'ICC',hovertemplate:'%{x|%Y-%m}: %{y:.1f}%<extra></extra>'}],{title:tr('Balance de confianza · últimos 24 meses','Confidence balance · last 24 months'),yaxis:{ticksuffix:'%',zeroline:true}});
 $('consumerNote').textContent=tr('Balance de opiniones, no crecimiento de ventas ni proporción de compradores. Un saldo negativo indica predominio de respuestas desfavorables en el indicador. Cobertura de cinco ciudades desde noviembre de 2013.','Opinion balance, not sales growth or share of buyers. A negative balance indicates prevailing unfavorable responses in the measure. Coverage includes five cities from November 2013.');
 $('consumerSource').textContent=tr('Fedesarrollo · publicación original','Fedesarrollo · original release');$('consumerSource').href=c.source;
 $('consumerDownload').textContent=tr('Datos de confianza JSON','Confidence data JSON');
}
