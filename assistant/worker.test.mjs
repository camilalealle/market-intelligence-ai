import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import worker,{validatePlan,executePlan,SITE} from './worker.mjs';
const data=JSON.parse(readFileSync(new URL('../site/assistant_data.json',import.meta.url),'utf8'));
const base={tool:'overview',series:[],order:'top',limit:5,signal:'all',period:''};
const q=(extra={})=>({...base,...extra});
test('compact data contract contains 17 series, 24 observed months, 6 forecasts',()=>{
  assert.equal(Object.keys(data.series).length,17);
  for(const s of Object.values(data.series)){
    assert.equal(s.history.length,24);assert.equal(s.history.at(-1).period,data.period);
    assert.equal(s.forecast.length,6);assert.equal(s.seasonality.length,12);
    assert.equal(s.history.at(-1).real_yoy,s.latest.yoy_pct);
    for(const f of s.forecast)assert.ok(f.yoy_lower95_pct<=f.yoy_pct&&f.yoy_pct<=f.yoy_upper95_pct);
  }
});
test('ranking excludes aggregates; top 5 match official processed KPI order',()=>{
  const rows=executePlan(q({tool:'ranking'}),data);
  const ids=Object.keys(data.series).filter(id=>id!=='T01').sort((a,b)=>data.series[b].latest.yoy_pct-data.series[a].latest.yoy_pct);
  assert.equal(rows.rows.values.length,5);
  assert.ok(rows.rows.values[0][1].includes(new Intl.NumberFormat('es-CO',{minimumFractionDigits:1,maximumFractionDigits:1}).format(data.series[ids[0]].latest.yoy_pct)));
  assert.equal(rows.query_period,data.period);
});
test('category, comparison, forecast, signals and seasonality execute with evidence',()=>{
  for(const id of Object.keys(data.series)){
    assert.equal(executePlan(q({tool:'series',series:[id]}),data).rows.values.length,6);
    assert.equal(executePlan(q({tool:'forecast',series:[id]}),data).rows.values.length,6);
    assert.equal(executePlan(q({tool:'seasonality',series:[id]}),data).rows.values.length,12);
  }
  assert.equal(executePlan(q({tool:'compare',series:['C01','C06']}),data,'en').rows.values.length,2);
  const actual=Object.values(data.series).filter(x=>x.latest.anomaly===true).length;
  assert.equal(executePlan(q({tool:'signals',signal:'anomaly',limit:16}),data).rows.values.length,actual);
  const hist=data.series.C01.history[5].period;
  const r=executePlan(q({tool:'series',series:['C01'],period:hist}),data);
  assert.equal(r.query_period,hist);assert.equal(r.rows.values[0][0].length>0,true);
});
test('unsupported categories, invalid tools, injected arguments, arbitrary periods fail closed',()=>{
  assert.throws(()=>validatePlan(q({tool:'sql',query:'DROP TABLE'})));
  assert.throws(()=>validatePlan(q({tool:'series',series:['https://evil.example']})));
  assert.throws(()=>validatePlan(q({tool:'compare',series:['C01','C01']})));
  assert.deepEqual(validatePlan({tool:'overview',series:['C01']}).series,[]);
  assert.equal(validatePlan({tool:'unsupported',series:['C01'],period:'2026-10'}).tool,'unsupported');
  assert.equal(validatePlan({tool:'signals',signal:'slowdown'}).limit,16);
  assert.equal(validatePlan({tool:'signals',signal:'slowdown',series:['C01','C06'],period:null}).signal,'slowdown');
  assert.equal(validatePlan({tool:'ranking'}).order,'top');
  assert.throws(()=>validatePlan({tool:'forecast'}));
  assert.throws(()=>validatePlan(q({period:'2026-99'})));
  assert.throws(()=>validatePlan(q({tool:'ranking',limit:999})));
  assert.match(executePlan(q({tool:'unsupported'}),data).title,/no disponible/);
  assert.match(executePlan(q({tool:'series',series:['C01'],period:'1900-01'}),data).title,/Periodo no disponible/);
});
test('HTTP layer: origin, body cap, rate limit, stale period, tool routing, AI failure',async()=>{
  const oldFetch=globalThis.fetch;let count=0,modelCalls=0,plan=q({tool:'forecast',series:['C01']});
  const env={RATE_LIMITER:{limit:async()=>({success:true})},GLOBAL_LIMITER:{limit:async()=>({success:true})},
    AI:{run:async(model,payload)=>{modelCalls++;assert.equal(payload.response_format.type,'json_schema');return {response:plan};}}};
  globalThis.fetch=async(url)=>{count++;assert.equal(url,SITE+'assistant_data.json');return new Response(JSON.stringify(data));};
  const req=(body={},origin='https://camilalealle.github.io')=>new Request('https://worker.example/ask',{method:'POST',headers:{'Content-Type':'application/json',Origin:origin},body:JSON.stringify({question:'Pronóstico alimentos y bebidas',language:'es',period:data.period,...body})});
  try{
    assert.equal((await worker.fetch(req({},'https://evil.example'),env)).status,403);
    assert.equal((await worker.fetch(req({question:'x'.repeat(3000)}),env)).status,400);
    assert.equal((await worker.fetch(req({period:'1900-01'}),env)).status,409);
    assert.equal(modelCalls,0);
    assert.equal((await worker.fetch(req(),{...env,RATE_LIMITER:{limit:async()=>({success:false})}})).status,429);
    const r=await worker.fetch(req(),env);assert.equal(r.status,200);assert.equal(r.headers.get('Access-Control-Allow-Origin'),'https://camilalealle.github.io');
    assert.equal((await r.json()).rows.values.length,6);
    assert.equal(modelCalls,1);
    plan={tool:'signals',signal:'slowdown'};
    const signals=await worker.fetch(req(),env);assert.equal(signals.status,200);assert.equal((await signals.json()).tool,'signals');
    plan={tool:'unsupported'};
    const unsupported=await worker.fetch(req(),env);assert.equal(unsupported.status,200);assert.match((await unsupported.json()).title,/no disponible/);
    plan=q({tool:'forecast',series:['evil']});
    assert.equal((await worker.fetch(req(),env)).status,422);
    assert.equal((await worker.fetch(req(),{...env,AI:{run:async()=>{throw Error('limit')}}})).status,503);
    assert.ok(count>=3);
  }finally{globalThis.fetch=oldFetch;}
});
