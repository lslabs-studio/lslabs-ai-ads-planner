#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import './tools/adsbench/engine/csv.js';
import './tools/adsbench/engine/check.js';

const option={type:'string'};
const flag={type:'boolean'};
function args() {
  const {values,positionals}=parseArgs({
    options:{format:option,lang:option,help:{...flag,short:'h'},currency:option,market:option,map:option,'require-results':flag},allowPositionals:true
  });
  if(values.help) return {help:true};
  const {lang='en',format='text'}=values;
  if(positionals.length>1) throw new Error('Use one CSV file or - for standard input.');
  if(!['en','zh-TW'].includes(lang)) throw new Error('Choose en or zh-TW for --lang.');
  if(!['text','json','markdown','template'].includes(format)) throw new Error('Choose text, json, markdown or template.');
  if(positionals.length && format==='template') throw new Error('Omit the file to get the example CSV.');
  if(values.map!==undefined && (!positionals.length || !values.map || values.map==='-')) throw new Error('Supply a CSV and --map <recipe.json>.');
  return {...values,lang,format,file:positionals[0]};
}

function readCSV(file) {
  const input=readFileSync(file==='-'?0:file);
  if(input.length>2_000_000) throw new Error('Use a CSV file up to 2 MB.');
  return new TextDecoder('utf-8',{fatal:true}).decode(input);
}

const {example,parseCSV,compare,share}=globalThis.AdsBench;

function readable(value,formatted) {
  return value>0 && Number(formatted)===0 ? value.toPrecision(4) : formatted;
}
function events(row,lang) {
  const singular=row.results===1;
  const labels={
    order:['order','筆訂單'],lead:['lead','筆潛在客戶'],qualified_lead:['qualified lead','筆合格潛在客戶']
  };
  const [en,zh]=labels[row.event];
  return row.results+' '+(lang==='zh-TW'?zh:en+(singular?'':'s'));
}
function text(report,lang) {
  const {overall,focus,market,currency}=report;
  const money=n=>n===null?'—':currency+' '+readable(n,n.toLocaleString('en',{maximumFractionDigits:6,useGrouping:false}));
  const direction=lang==='zh-TW'?'選取範圍 / 同幣別整體':'selected / blended';
  const details=focus.cpa===null?'':money(focus.spend)+' / '+events(focus,lang)+' = ';
  const cpc=(label,r)=>label+' · '+r.count+' · '+money(r.spend)+' / '+r.clicks+' = '+money(r.cpc)+' CPC';
  return [
    cpc(lang==='zh-TW'?'同幣別':'Blended',overall),
    cpc(market || (lang==='zh-TW'?'選取範圍':'Selected'),focus),
    'CPC × '+(report.ratio===null?'—':readable(report.ratio,report.ratio.toFixed(3)))+' · '+direction,
    'CPA '+details+money(focus.cpa)+' · '+focus.reason
  ].join('\n');
}

function prepare(file,map) {
  if(file===undefined) return example();
  const csv=readCSV(file);
  if(map===undefined) return csv;
  const content=readCSV(map);
  let recipe;
  try { recipe=JSON.parse(content); }
  catch (cause) { throw new Error('Use a JSON object for --map.',{cause}); }
  if(!recipe || typeof recipe!=='object' || Array.isArray(recipe)) throw new Error('Use a JSON object for --map.');
  return globalThis.AdsBench.mapCSV(csv,recipe);
}

function main(options) {
  const {help,file,format,lang}=options;
  if(help) return console.log('node review.mjs [file.csv | -] [--map recipe.json] [--market ES] [--currency EUR] [--require-results]\n'+
    '  [--lang en|zh-TW] [--format text|json|markdown|template]\n'+
    'Demo if omitted. Exit 2 on invalid input. --require-results exits 3 when selected outcomes are not comparable.');
  if(format==='template') return console.log(example());
  const rows=parseCSV(prepare(file,options.map));
  const market=(options.market??(file===undefined?'ES':'')).toUpperCase();
  const currency=options.currency?.toUpperCase();
  if(!currency && new Set(rows.map(r=>r.currency)).size>1) throw new Error('Choose --currency explicitly for a multi-currency file.');
  const report=compare(rows,{market,currency,lang});
  if(format==='markdown') console.log(share(report,lang));
  else if(format==='json') console.log(JSON.stringify(report,null,2));
  else console.log(text(report,lang));
  if(options['require-results'] && report.focus.results===null) process.exitCode=3;
}

try {
  main(args());
} catch(error) {
  console.error(error.message.replace(/[\p{Cc}\p{Cf}]/gu,' '));
  process.exitCode=2;
}
