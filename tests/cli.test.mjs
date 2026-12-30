import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {readFileSync} from 'node:fs';

const file=fileURLToPath(new URL('../review.mjs',import.meta.url));

test('the offline viewer has a dedicated entry separate from the Python toolkit',()=>{
  const path = new URL('../tools/adsbench/index.html',import.meta.url);
  const html = readFileSync(path,'utf8');
  assert.match(html,/<title>[^<]*CSV/i);
  for(const [,script] of html.matchAll(/<script [^>]*src="([^"]+)"/gu)) {
    assert.ok(readFileSync(new URL(script,path)).length>0);
  }
});
function run(args=[],input=''){
  return spawnSync(process.execPath,[file,...args],{input,encoding:'utf8'});
}

test('do not print a zero multiplier for a positive comparison',()=>{
  const csv='campaign,market,currency,spend,clicks\nA,US,USD,0.1,1000\nB,GB,USD,2000,1000';
  const out=run(['-','--market','US'],csv);
  assert.equal(out.status,0,out.stderr);
  const ratio=Number(out.stdout.match(/CPC × (\S+)/)?.[1]);
  assert.ok(ratio>0 && ratio<0.0002,out.stdout);
});

test('bad CSV, invalid arguments and an extra filename return an error',()=>{
  for (const args of [['-'],['-','-'],['--format','xml'],['--lang','pt'],['somewhere','--format','template']]){
    const result=run(args,'campaign,not_a_file\nA,1');
    assert.equal(result.status,2,JSON.stringify(args));
    assert.doesNotMatch(result.stderr,/file:\/\/|\n\s+at /);
  }
  assert.equal(run(['--help']).status,0);
});

test('run a saved column recipe on a repeated export',()=>{
  const fixture=ext=>fileURLToPath(new URL('../examples/agency.'+ext,import.meta.url));
  const result=run([fixture('csv'),'--map',fixture('json'),'--format','json','--market','ES']);
  assert.equal(result.status,0,result.stderr);
  const parsed=JSON.parse(result.stdout);
  assert.equal(parsed.focus.currency,undefined);
  assert.equal(parsed.currency,'EUR');
  assert.equal(parsed.focus.clicks,1);
  assert.equal(parsed.focus.spend,10.05);
  assert.equal(parsed.focus.results,null);
  assert.equal(run(['--map',fixture('json')]).status,2);
  assert.equal(run([fixture('csv'),'--map',fixture('csv')]).status,2);
});

test('text states the direction and denominator of each comparison',()=>{
  const csv=fileURLToPath(new URL('../examples/settled.csv',import.meta.url));
  for(const [lang,direction,events] of [
    ['en',/selected \/ blended/i,/USD 200 \/ 5 orders = USD 40/],
    ['zh-TW',/選取範圍 \/ 同幣別整體/,/USD 200 \/ 5 筆訂單 = USD 40/]
  ]){
    const out=run([csv,'--market','US','--lang',lang]);
    assert.match(out.stdout,direction);
    assert.match(out.stdout,events);
  }
});

test('the example can be streamed into a fresh process with explicit filters',()=>{
  const {stdout:csv,status}=run(['--format','template']);
  assert.equal(status,0);
  assert.match(csv,/^campaign,market/);
  const result=run(['-','--currency','eur','--market','es','--format','json'],csv);
  assert.equal(result.status,0,result.stderr);
  const report=JSON.parse(result.stdout);
  assert.equal(report.focus.clicks,628);
  assert.equal(report.overall.clicks,5966);
  assert.equal(report.focus.cpa,null);
  assert.equal(run(['-','--market','ES','--require-results'],csv).status,3);
  assert.match(run().stdout,/6\.8\d/);
});

test('choose one currency explicitly and never echo campaign labels in a summary',()=>{
  const csv='campaign,market,currency,spend,clicks\nPRIVATE,US,USD,350,60\nOTHER,UK,GBP,244,8';
  assert.equal(run(['-'],csv).status,2);
  const result=run(['-','--currency','USD','--format','markdown','--lang','zh-TW'],csv);
  assert.equal(result.status,0,result.stderr);
  assert.doesNotMatch(result.stdout,/US|PRIVATE|OTHER|350|244/);
  assert.match(result.stdout,/選取列/);
  assert.equal(run(['-','--currency','USD','--market','UK'],csv).status,2);
});
