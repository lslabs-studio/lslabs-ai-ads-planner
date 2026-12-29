import {test} from 'node:test';
import assert from 'node:assert/strict';
import '../tools/adsbench/engine/csv.js';
import '../tools/adsbench/engine/check.js';

const header='campaign,market,currency,spend,clicks';
const sample='Project,Audience,Cost (€),Link taps,Secret Note,Conversions\n"Coats, winter",ES,10.05,1,Private,8\nSummer,GB,25,10,Client,5';
const {parseCSV,compare,columns,mapCSV}=globalThis.AdsBench;
const recipe={
  columns:{campaign:'project',market:'audience',spend:'cost_(€)',clicks:'link_taps'},defaults:{currency:'EUR'}
};

test('inspect headings without returning data and visibly map renamed columns before comparison',()=>{
  const suggestion=columns(sample);
  assert.deepEqual(suggestion.names,['project','audience','cost_(€)','link_taps','secret_note','conversions']);
  assert.doesNotMatch(JSON.stringify(suggestion),/Private|Summer|Client/);
  const csv=mapCSV(sample,recipe);
  assert.doesNotMatch(csv,/Client|Private/);
  const report=compare(parseCSV(csv),{market:'ES'});
  assert.equal(report.focus.spend,10.05);
  assert.equal(report.rows[0].campaign,'Coats, winter');
  assert.equal(report.rows[0].event,'mixed');
  assert.equal(report.focus.results,null);
  assert.equal(report.overall.spend,35.05);
});

test('manual mappings require distinct fields and a supplied value for missing currency or market',()=>{
  for (const r of [{},{...recipe,defaults:{}},{...recipe,columns:{...recipe.columns,clicks:'cost_(€)'}},
    {...recipe,columns:{...recipe.columns,spend:'budget'}},{...recipe,defaults:{currency:'???'}},
    {...recipe,defaults:{currency:'EUR',spend:'3'}}])assert.throws(()=>mapCSV(sample,r));
  const minimal='Campaign name,Ad Spend,Clicks\nABC,1,1';
  const {suggested}=columns(minimal);
  assert.deepEqual(suggested,{campaign:'campaign_name',spend:'ad_spend',clicks:'clicks'});
  const data=mapCSV(minimal,{columns:suggested,defaults:{currency:'TWD',market:'TW'}});
  assert.equal(parseCSV(data)[0].market,'TW');
});

test('totals and overlapping copies of the same row would distort CPC',()=>{
  const first='Campaign,US,USD,100,101';
  for(const line of ['Total,ALL,USD,120,5','總計,US,USD,33,10','Grand total,GB,GBP,100,1',first,'Campaign,US,USD,2,20']) {
    assert.throws(()=>parseCSV([header,first,line].join('\n')),/total|duplicate|repeated/i,line);
  }
  assert.equal(parseCSV([header,first,'Campaign,CA,USD,30,7'].join('\n')).length,2);
});

test('date range and reporting level cannot silently change between rows',()=>{
  const head=header+',start_date,end_date,level';
  const one='A,US,USD,7,2,2026-01-01,2026-01-31,campaign';
  const second=one.replace('A,','B,');
  for(const line of [second.replace('01-01','01-10'),second.replace('01-31','02-30'),
    second.replace('01-31','01-00'),second.replace('campaign','ad'),second.replace('2026-01-01','')]) {
    assert.throws(()=>parseCSV([head,one,line].join('\n')));
  }
  assert.equal(parseCSV([head,one,second].join('\n')).length,2);
  assert.throws(()=>mapCSV([head,one,second.replace('campaign','ad')].join('\n'),{columns:columns(head+'\n'+one).suggested}));
});

test('prepared spreadsheet cells cannot start with a formula',()=>{
  const mapping = {columns: columns(header+'\nOK,US,USD,1,1').suggested};
  for (const label of ['=1+1','  +1','@A','-1','\t=1','＝1','＋1','＠A','－1']) {
    const source = header+'\n"'+label+'",US,USD,1,1';
    assert.throws(()=>mapCSV(source,mapping),/formula/i, label);
  }
  const source = header+',level\nOK,US,USD,1,1,=1';
  assert.throws(()=>mapCSV(source,mapping),/formula/i);
  assert.match(mapCSV(header+'\nUS-Q1,US,USD,1,1',mapping),/US-Q1/);
});
