/* All inputs and derived reports live only in this tab. */
(() => {
  'use strict';

  const byId = id => document.getElementById(id);
  const engine = globalThis.AdsBench;
  const perPage = 20;
  let lang = 'en';
  let words = globalThis.AdsWords[lang];
  let demo = true;
  let source;
  let sourceText = '';
  let report;
  let page = 0;
  let pendingRead = 0;
  let placeNames;
  const amounts = new Map();

  function display(id, value) {
    byId(id).textContent = value;
  }

  function money(value, currency = report.currency) {
    if (value === null) return '—';
    // Preserve very small but nonzero click costs.
    const tiny = value > 0 && value < .01;
    const key = currency + (tiny ? '-small' : '');
    if (!amounts.has(key)) {
      amounts.set(key, new Intl.NumberFormat(lang, {
        style: 'currency', currency, minimumFractionDigits: 2, maximumFractionDigits: tiny ? 6 : 2
      }));
    }
    const format = amounts.get(key);
    if (tiny && value < .000001) return '<' + format.format(.000001);
    return format.format(value);
  }

  function number(value) {
    return value.toLocaleString(lang);
  }

  function place(market) {
    if (!market) return words.all;
    if (market === 'ALL') return words.worldwide;
    if (!placeNames || !/^[A-Z]{2}$/u.test(market)) return market;
    return placeNames.of(market) || market;
  }

  function select(id, values, current, title) {
    const control = byId(id);
    control.replaceChildren(...values.map(value => new Option(title(value), value)));
    control.value = current;
    control.disabled = values.length === 1;
  }

  function filters() {
    const {markets, currencies, currency, market} = report;
    select('market', ['', ...markets], market, code => {
      const name = place(code);
      return code && name !== code ? name + ' (' + code + ')' : name;
    });
    select('currency', currencies, currency, code => code);
    byId('case').hidden = !demo;
    byId('custom').hidden = demo;
    byId('limitations').hidden = !demo;
  }

  function insight() {
    const {focus, overall, market, ratio} = report;
    if (focus.cpc === null) return words.none;
    if (overall.count === focus.count) return report.markets.length > 1 ? words.select : words.single;
    if (ratio === null) return words.unpriced;
    if (ratio === 1) return words.equal;
    const digits = ratio > 0 && ratio < 0.01 ? 4 : 2;
    const multiplier = ratio > 0 && ratio < 0.0001
      ? '<0.0001' : ratio.toLocaleString(lang, {maximumFractionDigits: digits});
    return words.compare(place(market), multiplier);
  }

  function fitAmount(id, value) {
    const label = byId(id);
    label.classList.toggle('wide-number', value.length > 6);
    label.classList.toggle('long-number', value.length > 9);
    label.textContent = value;
  }

  function costs() {
    const {overall,focus,market} = report;
    display('overall-name', report.currencies.length > 1 ? words.all + ' · ' + report.currency : words.all);
    display('focus-name', market ? place(market) : words.filter);
    fitAmount('overall-cpc', money(overall.cpc));
    fitAmount('focus-cpc', money(focus.cpc));
    byId('prices').classList.toggle('stacked', Boolean(byId('prices').querySelector('.long-number')));
    display('overall-detail', words.detail(money(overall.spend), number(overall.clicks)));
    display('focus-detail', words.detail(money(focus.spend), number(focus.clicks)));
    const message = insight();
    display('insight', message);
    display('changes', message);
  }

  function shareText(ratio) {
    if (ratio === null) return '—';
    if (ratio > 0 && ratio < 0.001) return '<0.1%';
    if (ratio < 1 && ratio > 0.999) return '>99.9%';
    return ratio.toLocaleString(lang, {style:'percent',maximumFractionDigits:1});
  }

  function chartValue(metric) {
    const total = report.overall[metric];
    const percentage = total ? report.focus[metric] / total : null;
    const x = 1000 * (percentage || 0);
    const formatted = shareText(percentage);
    display(metric + '-pct', formatted);
    byId(metric + '-bar').setAttribute('width', x);
    return {x, formatted, missing: !total};
  }

  function breakdown(label, spend, clicks) {
    const {overall,focus,currency,rows} = report;
    if (spend.missing || clicks.missing) return words.unknownShare;
    if (focus.count === overall.count) return words.complete;
    const outlier = rows.find(row => row.currency === currency && !row.included &&
      row.clicks > overall.clicks / 2);
    if (!outlier) return words.contribution(label, spend.formatted, clicks.formatted);
    const portion = shareText(outlier.clicks / overall.clicks);
    if (outlier.market === 'ALL') return words.global(portion, money(outlier.cpc));
    return words.major(place(outlier.market), portion, money(outlier.cpc));
  }

  function chart() {
    const label = report.market ? place(report.market) : words.filter;
    display('chart-name', label);
    document.querySelector('.key.rest').hidden = report.overall.count === report.focus.count;
    const spend = chartValue('spend');
    const clicks = chartValue('clicks');
    const missing = spend.missing || clicks.missing;
    const edge = 'M' + spend.x + ' 32L' + clicks.x + ' 160';
    byId('band').setAttribute('d', missing ? '' : edge + 'H0V32Z');
    byId('edge').setAttribute('d', missing ? '' : edge);
    display('distribution', breakdown(label, spend, clicks));
  }

  function outcome() {
    const {focus} = report;
    const message = byId('outcome');
    message.replaceChildren();
    if (demo) {
      message.textContent = words.publicZero;
      return;
    }
    const strong = document.createElement('strong');
    if (focus.cpa !== null) {
      strong.textContent = words.cpa(money(focus.cpa),focus.event,number(focus.results));
    } else {
      strong.textContent = words.noCpa;
    }
    message.append(strong, ' ', focus.reason);
  }

  function element(tag, value, style) {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    if (style) node.className = style;
    return node;
  }

  function cell(label, value, style) {
    const part = element('td', undefined, style);
    const key = element('span', label, 'mobile-key');
    key.setAttribute('aria-hidden', 'true');
    part.append(key, element('span', value));
    return part;
  }

  function rowFor(item) {
    const row = element('tr', undefined, item.included ? 'included' : 'excluded');
    const title = element('th');
    title.scope = 'row';
    const subtitle = place(item.market) + (report.currencies.length > 1 ? ' · ' + item.currency : '');
    title.append(element('bdi', item.campaign), element('small', subtitle));
    const results = item.results === null ? words.missing :
      words[item.event] + ' · ' + number(item.results);
    const counts = cell(words.results, results);
    counts.append(element('small', item.note));
    const scope = cell(words.scope, item.included ? words.in : words.out, 'decision');
    if (item.reason) scope.append(element('small', item.reason));
    row.append(title, cell(words.spend, money(item.spend,item.currency), 'amount'),
      cell(words.clicks, number(item.clicks), 'amount'),
      cell(words.cpc, money(item.cpc,item.currency), 'amount unit'), counts, scope);
    return row;
  }

  function showPage() {
    const begin = page * perPage;
    const pages = Math.ceil(report.rows.length / perPage);
    byId('campaigns').replaceChildren(...report.rows.slice(begin, begin + perPage).map(rowFor));
    byId('paging').hidden = pages < 2;
    byId('prev').disabled = page === 0;
    byId('next').disabled = page + 1 === pages;
    display('page', words.page(number(page + 1), number(pages)));
  }

  function render() {
    byId('filter-error').hidden = true;
    filters();
    costs();
    chart();
    outcome();
    display('scope', words.count(number(report.focus.count), number(report.rows.length)));
    showPage();
  }

  function changeMarket(market, currency) {
    try {
      report = engine.compare(source, {market,currency,lang});
      page = 0;
      render();
    } catch (error) {
      filters();
      display('filter-error', localized(error.message));
      byId('filter-error').hidden = false;
    }
  }

  function load(text, isDemo) {
    const rows = engine.parseCSV(text);
    const currency = rows[0].currency;
    const markets = new Set(rows.filter(row => row.currency === currency).map(row => row.market));
    const market = isDemo ? 'ES' : (markets.size === 1 ? rows[0].market : '');
    const candidate = engine.compare(rows, {market,currency,lang});
    // Only switch reports after the replacement has passed validation.
    source = rows;
    sourceText = isDemo ? '' : text;
    report = candidate;
    demo = isDemo;
    page = 0;
    render();
  }

  function locale(next) {
    lang = next;
    words = globalThis.AdsWords[lang];
    document.documentElement.lang = lang;
    placeNames = Intl.DisplayNames ? new Intl.DisplayNames([lang], {type:'region'}) : null;
    amounts.clear();
    document.querySelectorAll('[data-copy]').forEach(node => {
      node.textContent = words[node.dataset.copy];
    });
    document.querySelectorAll('[data-label]').forEach(node => {
      node.setAttribute('aria-label', words[node.dataset.label]);
    });
    const button = byId('language');
    const english = lang === 'en';
    button.lang = english ? 'zh-TW' : 'en';
    button.textContent = english ? '繁體中文' : 'English';
    byId('calculator').href = 'https://lslabs.tw/' + (english ? 'en/' : '') + 'chatgpt-ads-calculator/';
    if (report) {
      const {market,currency} = report;
      report = engine.compare(source,{market,currency,lang});
      render();
    }
  }

  function saveLink(url,name) {
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
  }

  function download(blob,name) {
    const url = URL.createObjectURL(blob);
    saveLink(url,name);
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  function localized(message) {
    if (lang === 'en' || !message) return message;
    const row = /^Row (\d+) · (.+)$/u.exec(message);
    if (row) return '第 ' + row[1] + ' 列 · ' + localized(row[2]);
    const translation = globalThis.AdsDataErrors.find(([pattern]) => pattern.test(message));
    if (!translation) return message;
    return message.replace(...translation);
  }

  function problem(message) {
    display('load-error', localized(message));
    byId('load-error').hidden = !message;
    byId('csv').setAttribute('aria-invalid', String(Boolean(message)));
  }

  function stopRead() {
    globalThis.AdsMapping.reset();
    pendingRead++;
    byId('apply').disabled = false;
    byId('file').value = '';
    byId('fill-example').disabled = Boolean(byId('csv').value.trim());
  }

  async function readFile() {
    const file = byId('file').files[0];
    if (!file) return;
    stopRead();
    const id = pendingRead;
    byId('map-open').disabled = true;
    problem('');
    if (file.size > 2000000) {
      problem(words.sizeError);
      byId('apply').disabled = true;
      return;
    }
    byId('apply').disabled = true;
    byId('fill-example').disabled = true;
    try {
      const text = await file.text();
      if (pendingRead !== id) return;
      byId('csv').value = text;
      byId('csv').focus();
    } catch {
      if (pendingRead === id) {
        problem(words.fileError);
        byId('file').value = '';
        pendingRead++;
      }
    } finally {
      if (pendingRead === id) stopRead();
    }
  }

  function apply() {
    const csv = byId('csv');
    try {
      if (!csv.value.trim()) throw new Error(words.blankError);
      load(csv.value, false);
      csv.value = '';
      byId('import-panel').close();
    } catch (error) {
      problem(error.message);
      csv.focus();
    }
  }

  async function copy() {
    const box = byId('summary');
    box.select();
    try {
      await navigator.clipboard.writeText(box.value);
      display('feedback', words.copied);
    } catch {
      box.focus();
      box.select();
      display('feedback', words.manual);
    }
  }

  function saveImage() {
    // Keep the download in the user gesture. This canvas is always 1200 × 630.
    const png = byId('brief').toDataURL('image/png');
    if (!png.startsWith('data:image/png;base64,')) return display('feedback',words.imageError);
    saveLink(png,'campaign-summary.png');
  }

  function openSummary() {
    byId('summary').value = engine.share(report,lang);
    const {ratio,focus,overall} = report;
    const canPreview = globalThis.AdsBrief?.(byId('brief'), {
      ratio, selected:focus.count, total:overall.count, explanation:focus.reason, lang
    });
    byId('brief').hidden = !canPreview;
    byId('save-image').hidden = !canPreview;
    display('feedback', canPreview ? '' : words.imageError);
    byId('share-panel').showModal();
  }

  function openSheet(edit) {
    problem('');
    display('import-title', edit ? words.edit : words.import);
    byId('csv').value = edit ? sourceText : '';
    stopRead();
    byId('import-panel').showModal();
    if (edit) byId('csv').focus();
  }

  function bindImports() {
    globalThis.AdsMapping.bind({problem,download,stopRead,getWords:()=>words});
    const panel = byId('import-panel');
    byId('import').addEventListener('click', () => openSheet(false));
    byId('edit').addEventListener('click', () => openSheet(true));
    byId('fill-example').addEventListener('click', () => {
      byId('csv').value = engine.example();
      problem('');
      stopRead();
      byId('csv').focus();
    });
    panel.addEventListener('close', stopRead);
    byId('example').addEventListener('click', () => {
      byId('csv').value = '';
      load(engine.example(),true);
      byId('market').focus();
    });
    byId('file').addEventListener('change',readFile);
    byId('csv').addEventListener('input', () => {
      stopRead();
      problem('');
    });
    byId('template').addEventListener('click', () => {
      const header = engine.example().split('\n')[0] + '\r\n';
      download(new Blob([header], {type:'text/csv;charset=utf-8'}),'campaigns.csv');
    });
    byId('apply').addEventListener('click',apply);
  }

  function turnPage(step) {
    page += step;
    showPage();
    byId('ledger-title').focus({preventScroll:true});
    byId('ledger-title').scrollIntoView({block:'start'});
  }

  function bind() {
    bindImports();
    byId('language').addEventListener('click', () => locale(lang === 'en' ? 'zh-TW' : 'en'));
    byId('market').addEventListener('change', e => changeMarket(e.target.value, report.currency));
    byId('currency').addEventListener('change', e => changeMarket('',e.target.value));
    byId('share').addEventListener('click', openSummary);
    byId('copy').addEventListener('click',copy);
    byId('save-image').addEventListener('click',saveImage);
    byId('save-md').addEventListener('click', () =>
      download(new Blob([byId('summary').value], {type:'text/markdown;charset=utf-8'}),'campaign-summary.md'));
    document.querySelectorAll('button.close').forEach(node =>
      node.addEventListener('click', () => node.closest('dialog').close()));
    byId('prev').addEventListener('click', () => turnPage(-1));
    byId('next').addEventListener('click', () => turnPage(1));
  }

  try {
    locale('en');
    load(engine.example(),true);
    bind();
    byId('main').hidden = false;
  } catch (error) {
    display('startup', words.failed + ' ' + error.message);
    byId('startup').hidden = false;
    byId('import').disabled = true;
    byId('language').disabled = true;
  }
})();
