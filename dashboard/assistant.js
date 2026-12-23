'use strict';
(function(){
  const data=window.MARKET_DATA;
  const $=id=>document.getElementById(id);
  const endpoint=data.assistant_endpoint;
  const state={en:document.documentElement.lang==='en',busy:false,version:0};
  const t=(a,b)=>state.en?b:a;
  const labels={
    overview:['Panorama general','Market overview'],ranking:['Ranking','Ranking'],series:['Serie histórica','Historical series'],
    compare:['Comparación','Comparison'],forecast:['Pronóstico','Forecast'],signals:['Señales','Signals'],
    seasonality:['Estacionalidad','Seasonality'],unsupported:['Fuera de alcance','Out of scope']
  };
  function setStatus(text,kind=''){$('assistantStatus').textContent=text;$('assistantStatus').className=kind;}
  function controls(){
    $('assistantSubmit').disabled=!endpoint||state.busy;
    $('assistantQuestion').disabled=!endpoint||state.busy;
    $('assistantExamples').querySelectorAll('button').forEach(b=>b.disabled=!endpoint||state.busy);
  }
  function localize(){
    state.en=document.documentElement.lang==='en';
    $('assistantTitle').textContent=t('Consulta de mercados con IA','Ask the market intelligence assistant');
    $('assistantIntro').textContent=t('Pregunta en lenguaje natural sobre el comercio colombiano (DANE). La IA selecciona una consulta y el sistema responde con datos oficiales y cálculos verificados.','Ask in natural language about Colombian retail (DANE). AI selects a query and the system uses official data and validated calculations to respond.');
    $('assistantLabel').textContent=t('Tu pregunta','Your question');
    $('assistantQuestion').placeholder=t('¿Cómo está el mercado de alimentos y bebidas sin alcohol?','How is the food and non-alcoholic beverage market doing?');
    $('assistantSubmit').textContent=t('Consultar','Ask');
    const examples=state.en?['Which categories are growing the most?','Forecast for food and non-alcoholic beverages','Which categories are slowing down?','Compare cosmetics and household cleaning']:['¿Qué categorías crecen más?','Pronóstico de alimentos y bebidas sin alcohol','¿Qué categorías se desaceleran?','Compara aseo personal y cosméticos con aseo del hogar'];
    $('assistantExamples').replaceChildren(...examples.map(q=>{
      const b=document.createElement('button');b.type='button';b.textContent=q;b.onclick=()=>{$('assistantQuestion').value=q;ask();};return b;
    }));
    $('assistantMethodTitle').textContent=t('Cómo funciona y alcance','How it works and scope');
    $('assistantMethod').textContent=t('Llama 3.3 selecciona una consulta permitida en Cloudflare Workers AI. El motor solo lee datos del DANE publicados por este proyecto y no permite SQL libre. No contiene información privada ni de marcas, empresas o consumidores individuales. Las consultas se envían a Cloudflare; no introduzcas datos personales. El servicio tiene una cuota gratuita y puede no estar disponible temporalmente.','Llama 3.3 selects an approved query through Cloudflare Workers AI. The tool reads only published project data from DANE; arbitrary SQL is not allowed. No private, brand, company or individual consumer data. Queries are sent to Cloudflare; do not enter personal information. The service uses a free quota and may be temporarily unavailable.');
    $('assistantResult').hidden=true;
    setStatus(endpoint?'':t('Asistente pendiente de conexión. El dashboard sigue disponible.','Assistant connection pending. The dashboard remains available.'));
    controls();
  }
  function errorText(code){
    switch(code){
      case'rate_limited':return t('Límite temporal de consultas. Intenta de nuevo en un minuto.','Temporary request limit. Try again in a minute.');
      case'data_period_mismatch':return t('Los datos se están actualizando. Recarga el dashboard e intenta de nuevo.','Data is updating. Refresh the dashboard and try again.');
      case'invalid_plan':return t('No pude identificar una consulta válida. Prueba una pregunta sugerida; los datos disponibles son nacionales y por categoría, no de empresas o marcas.','Could not identify a valid query. Try a suggested question; the data covers national categories, not companies or brands.');
      default:return t('El asistente no está disponible temporalmente. Puedes seguir consultando el dashboard.','The assistant is temporarily unavailable. You can keep using the dashboard.');
    }
  }
  function renderAnswer(r){
    $('assistantAnswerTitle').textContent=r.title;
    $('assistantSummary').textContent=r.summary;
    const rows=r.rows;
    $('assistantTable').hidden=!(rows?.headers&&rows?.values?.length);
    $('assistantHead').replaceChildren();$('assistantRows').replaceChildren();
    if(!$('assistantTable').hidden){
      const hr=document.createElement('tr');
      rows.headers.forEach(h=>{const th=document.createElement('th');th.textContent=h;hr.append(th);});
      $('assistantHead').append(hr);
      $('assistantRows').replaceChildren(...rows.values.map(values=>{
        const tr=document.createElement('tr');values.forEach(v=>{const td=document.createElement('td');td.textContent=v;tr.append(td);});return tr;
      }));
    }
    $('assistantNote').textContent=r.note||'';
    $('assistantEvidence').textContent=t('Consulta: ','Query: ')+(labels[r.tool]?.[state.en?1:0]||r.tool)+' · '+t('Periodo consultado: ','Query period: ')+r.query_period+' · '+t('Último dato: ','Latest data: ')+r.period;
    // Fixed official source, not a model-supplied URL.
    $('assistantSource').href='https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc';
    $('assistantSource').textContent='DANE · EMC';
    $('assistantResult').hidden=false;
  }
  async function ask(){
    const question=$('assistantQuestion').value.trim();
    if(!endpoint||state.busy||!question||question.length>280)return;
    state.busy=true;controls();$('assistantResult').hidden=true;
    const version=++state.version,language=state.en?'en':'es';
    setStatus(t('Consultando datos verificados…','Querying verified data…'));
    const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),30000);
    try{
      const response=await fetch(endpoint+'/ask',
        {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question,language,period:data.snapshot.period}),signal:controller.signal,credentials:'omit'});
      const r=await response.json();
      if(version!==state.version)return;
      if(!response.ok||r.error){setStatus(errorText(r.error),'assistant-error');return;}
      if(r.period!==data.snapshot.period||typeof r.title!=='string'||typeof r.summary!=='string'){setStatus(errorText('data_period_mismatch'),'assistant-error');return;}
      renderAnswer(r);setStatus('');
    }catch{if(version===state.version)setStatus(errorText('unavailable'),'assistant-error');}
    finally{clearTimeout(timer);state.busy=false;controls();}
  }
  $('assistantForm').addEventListener('submit',e=>{e.preventDefault();ask();});
  new MutationObserver(()=>{state.version++;localize();}).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  localize();
})();
