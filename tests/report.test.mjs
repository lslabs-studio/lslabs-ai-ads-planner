import test from 'node:test';
import assert from 'node:assert/strict';
import '../tools/adsbench/engine/csv.js';
import '../tools/adsbench/engine/check.js';

const {example, compare, parseCSV, share} = globalThis.AdsBench;
const base = {
  campaign: 'Private Test', market: 'ES', currency: 'EUR', spend: 100,
  clicks: 200, event: 'order', tracking: 'on', results: 0, age_hours: 240,
  click_days: 7, view_days: 0
};
const run = (...patches) => compare(patches.map(patch=>({...base,...patch})), {market:'ES', currency:'EUR'});

test('one cohort cannot be its own independent comparison',()=>{
  const rows=parseCSV(example());
  for (const r of [compare(rows),run({})]) {
    assert.equal(r.ratio,null);
    assert.match(share(r),/no separate comparison/i);
  }
});

test('the published cost is a ratio of totals; changing the target changes the denominator', () => {
  const report = compare(parseCSV(example()), {market:'ES', currency:'EUR'});
  assert.deepEqual([report.overall.count, report.overall.spend, report.overall.clicks], [4,1124.22,5966]);
  assert.deepEqual([report.focus.count, report.focus.spend, report.focus.clicks],[3,807.63,628]);
  assert.equal(report.overall.cpc.toFixed(2),'0.19');
  assert.equal(report.focus.cpc.toFixed(2),'1.29');
  assert.equal(report.focus.results,null);
  assert.equal(report.focus.cpa,null);
  assert.equal(report.rows.filter(row=>!row.included && row.reason).length,1);
  assert.ok(report.ratio > 6.8 && report.ratio < 6.9);
  assert.match(share(report),/LS-Labs/);
});

test('missing, delayed, untracked, ambiguous and settled zeros have different meanings',()=>{
  for (const [patch,status] of [[{results:null},'unknown'],[{age_hours:12},'pending'],
    [{tracking:'off'},'untracked'],[{event:'mixed'},'mixed'],[{},'ready']]) {
    const report=run(patch);
    assert.equal(report.rows[0].status,status);
    assert.equal(report.focus.results,status==='ready'?0:null);
    assert.equal(report.focus.cpa,null);
    assert.ok(report.focus.reason);
  }
  assert.equal(run({age_hours:215}).rows[0].status,'pending');
  assert.equal(run({age_hours:216}).rows[0].status,'ready');
  assert.equal(run({view_days:1,click_days:30}).rows[0].status,'pending');
  assert.equal(run({age_hours:null}).rows[0].status,'unknown');
});

test('never compare CPA across windows, different results or unknowns',()=>{
  const one={results:2};
  assert.equal(run(one).focus.cpa,50);
  for(const patch of [{view_days:1},{click_days:14,age_hours:400},{event:'lead'},{tracking:'unknown'}]){
    const report=run(one,{...one,campaign:'B',...patch});
    assert.equal(report.focus.cpa,null);
    assert.equal(report.focus.results,null);
    assert.equal(report.focus.cpc,0.5);
  }
});

test('no division by zero, spending with zero clicks stays in the total',()=>{
  assert.equal(run({clicks:0}).focus.cpc,null);
  assert.equal(run({clicks:0},{campaign:'Other'}).focus.cpc,1);
  assert.equal(run({spend:0}).ratio,null);
  const r=run({},{currency:'USD',campaign:'USD only'},{market:'ALL',campaign:'Worldwide'});
  assert.equal(r.overall.count,2);
  assert.equal(r.focus.count,1);
  assert.equal(r.rows.filter(row=>!row.included && row.reason).length,2);
});

test('the CSV reader understands BOM, escaped quotes, commas, CRLF, embedded newlines and localized headers',()=>{
  const rows = parseCSV('\uFEFFCampaign name,Country,Currency,Spend,Clicks,Conversions\r\n"A, ""B""\r\nC",es,eur,"1,234.56",123,5\r\n');
  assert.equal(rows[0].campaign.replace(/\r/g,''),'A, "B"\nC');
  assert.equal(rows[0].spend,1234.56);
  assert.equal(rows[0].market,'ES');
  assert.equal(rows[0].event,'mixed');
  const [row]=parseCSV('活動名稱,市場,幣別,花費,點擊次數\n新活動,TW,TWD,100,3');
  assert.equal(row.clicks,3);
  assert.equal(row.results,null);
});

test('reject ambiguous input instead of silently ignoring it',()=>{
  const header='campaign,market,currency,spend,clicks\n';
  for (const input of ['','x',header, header+'x,ES,EUR,1.20,-2',header+'a,ES,EUR,,100',
    header+'b,UK,USD,1.2,3.2',header+'c,US,USD,"15,2",40',
    header+'a,ES,EUR,NaN,1',header+'d,ES,EUR,123,2,x',header+'"a,ES,EUR,1,3',
    'campaign,market,currency,spend,spend,clicks\nx,ES,EUR,1,1,1',header+'a,ES,EUR,20,1\n\0']){
    assert.throws(()=>parseCSV(input));
  }
  for(const patch of [{clicks:NaN},{spend:Infinity},{age_hours:-3},{click_days:0},
    {currency:'??'},{campaign:''},{results:1.2},{spend:-1}]) assert.throws(()=>run(patch));
  assert.throws(()=>compare([]));
});

test('share only non-identifying aggregates and never serialize raw inputs',()=>{
  const report=run({campaign:'=SECRETX',spend:8712.43,clicks:23113});
  for(const lang of ['en','zh-TW']){
    const rendered=share(report,lang);
    assert.doesNotMatch(rendered,/SECRETX|8712|23113|Private Test|8,712|23,113/);
    assert.ok(rendered.length>80);
  }
});
