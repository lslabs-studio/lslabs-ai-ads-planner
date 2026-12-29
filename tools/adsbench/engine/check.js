/* AI Ads Planner • local campaign report • MIT */
(() => {
  'use strict';

  const required = ['campaign', 'market', 'currency', 'spend', 'clicks'];
  const aliases = {
    campaign_name: 'campaign', country: 'market', country_setting: 'market',
    reporting_starts: 'start_date', reporting_ends: 'end_date', reporting_level: 'level',
    '開始日期': 'start_date', '結束日期': 'end_date', '報表層級': 'level',
    ad_spend: 'spend', amount_spent: 'spend', conversion_event: 'event',
    '活動名稱': 'campaign', '廣告活動': 'campaign', '市場': 'market', '國家': 'market',
    '幣別': 'currency', '花費': 'spend', '點擊次數': 'clicks', '轉換次數': 'conversions'
  };
  const events = new Set(['order','lead','qualified_lead','mixed']);
  const known = new Set(['on','off','unknown']);
  const locale = lang => (en,zh) => lang === 'zh-TW' ? zh : en;
  const blank = value => value === undefined || value === null || value === '';

  // Four published aggregates. No inference about attribution settings or who clicked.
  function example() {
    return [
      'campaign,market,currency,spend,clicks,event,results,tracking,age_hours,click_days,view_days',
      'Strategy,ALL,EUR,316.59,5338,lead,0,unknown,,,',
      'Creators,ES,EUR,301.24,318,lead,0,unknown,,,',
      'Reputation,ES,EUR,300.56,206,lead,0,unknown,,,',
      'GEO,ES,EUR,205.83,104,lead,0,unknown,,,'
    ].join('\n');
  }

  function metric(row,key,requiredValue = false) {
    const input = row[key];
    if (!requiredValue && blank(input)) return null;
    if (typeof input !== 'string' && typeof input !== 'number') throw new Error('Missing or invalid ' + key + '.');
    const value = String(input).trim();
    const format = /^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,6})?$/u;
    if (!format.test(value)) throw new Error('Check ' + key + '. Use a non-negative number with a decimal point.');
    const n = Number(value.replaceAll(',',''));
    if (!Number.isFinite(n) || n > 1_000_000_000 || (key !== 'age_hours' && key !== 'spend' && !Number.isSafeInteger(n))) {
      throw new Error('Check the range and units of ' + key + '.');
    }
    return n;
  }

  function category(value, name, allowed) {
    if (!allowed.has(value)) throw new Error('Invalid ' + name + '. Choose ' + [...allowed].join(', ') + '.');
    return value;
  }

  function code(value, name, pattern) {
    if (typeof value !== 'string' || !pattern.test(value.trim())) throw new Error('Check ' + name + '.');
    return value.trim().toUpperCase();
  }

  function outcomes(row) {
    const combined = !blank(row.conversions);
    if (combined && !blank(row.results)) throw new Error('Use either results or the combined conversions column.');
    const event = combined ? 'mixed' : category(String(row.event || 'mixed').toLowerCase(), 'event', events);
    const tracking = category(String(row.tracking || 'unknown').toLowerCase(), 'tracking', known);
    const clickDays = metric(row, 'click_days');
    const viewDays = metric(row, 'view_days');
    if (![null,7,14,30].includes(clickDays)) throw new Error('Use 7, 14 or 30 for click_days, or leave it empty.');
    if (![null,0,1].includes(viewDays)) throw new Error('Use 0 or 1 for view_days, or leave it empty.');
    return {
      event,tracking,results: metric(row,combined ? 'conversions':'results'),
      age_hours:metric(row,'age_hours'), click_days:clickDays, view_days:viewDays
    };
  }

  function isoDate(date) {
    if (typeof date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/u.test(date)) return false;
    const day = new Date(date);
    return Number.isFinite(day.getTime()) && day.toISOString().startsWith(date);
  }

  function period(row) {
    const meta = {};
    if (Object.hasOwn(row,'start_date') || Object.hasOwn(row,'end_date')) {
      if (!isoDate(row.start_date) || !isoDate(row.end_date) || row.start_date > row.end_date) {
        throw new Error('Supply an ordered start_date and end_date in YYYY-MM-DD.');
      }
      meta.start_date = row.start_date;
      meta.end_date = row.end_date;
    }
    if (Object.hasOwn(row,'level')) {
      if (typeof row.level !== 'string' || !row.level.trim()) throw new Error('Specify a reporting level.');
      meta.level = row.level.trim().toLowerCase();
    }
    return meta;
  }

  function normalize(row, index) {
    try {
      if (!row || typeof row.campaign !== 'string' || !row.campaign.trim() || row.campaign.length > 240) {
        throw new Error('Use a campaign label of 1–240 characters.');
      }
      if (/^(?:(?:grand\s+|sub\s*)?totals?|總計|合計|小計|总计|合计|小计)\s*[:：]?$/iu.test(row.campaign.trim())) {
        throw new Error('Remove total and subtotal rows.');
      }
      return {
        ...period(row),campaign:row.campaign.trim(),
        market:code(row.market,'market',/^[a-z]{2,3}$/iu),
        currency:code(row.currency,'three-letter currency',/^[a-z]{3}$/iu),
        spend:metric(row,'spend',true),clicks:metric(row,'clicks',true),...outcomes(row)
      };
    } catch (error) {
      throw new Error('Row ' + (index+2) + ' · ' + error.message,{cause:error});
    }
  }

  function validate(rows) {
    if (!Array.isArray(rows) || !rows.length || rows.length > 5000) throw new Error('Use 1 to 5,000 rows.');
    const seen = new Set();
    const data = rows.map(normalize);
    for (const [index,row] of data.entries()) {
      const id = JSON.stringify([row.campaign.normalize('NFC'),row.market,row.currency]);
      if (seen.has(id)) throw new Error('Row '+(index+2)+' · Repeated campaign, market and currency. Remove duplicates or use unique labels.');
      seen.add(id);
      if (['level','start_date','end_date'].some(k=>data[0][k]!==row[k])) {
        throw new Error('Row '+(index+2)+' · Use the same date range and reporting level for every row.');
      }
    }
    return data;
  }

  function parseCSV(csv) {
    return validate(globalThis.LocalTable.parse(csv,required,aliases));
  }

  const optional = ['event','results','tracking','conversions','click_days','view_days','age_hours','level','start_date','end_date'];
  const canonical = key => Object.hasOwn(aliases,key) ? aliases[key] : key;

  function inspect(rows) {
    const names = Object.keys(rows[0]);
    const suggested = {};
    const retained = {};
    for (const name of names) {
      const key = canonical(name);
      if (optional.includes(key)) {
        if (retained[key]) throw new Error('Use a distinct name for every column.');
        retained[key] = name;
      }
    }
    for (const key of required) {
      const options = names.filter(n=>canonical(n)===key);
      if (options.length===1) suggested[key] = options[0];
    }
    return {names,suggested,retained,count:rows.length};
  }

  function columns(csv) {
    return inspect(globalThis.LocalTable.parse(csv,[]));
  }

  function checkMapping(info,fields,defaults) {
    for (const [mapping,allowed] of [[fields,required],[defaults,['market','currency']]]) {
      if (!mapping || typeof mapping!=='object' || Array.isArray(mapping) ||
          Object.keys(mapping).some(key=>!allowed.includes(key))) throw new Error('Invalid mapping keys.');
    }
    const used = new Set(Object.values(info.retained));
    for (const key of required) {
      const hasField = Object.hasOwn(fields,key);
      if (hasField===Object.hasOwn(defaults,key)) throw new Error('Select one source for '+key+'.');
      if (!hasField) {
        const knownHeader = info.names.some(n=>canonical(n)===key);
        if (knownHeader) throw new Error('Map the existing '+key+' column.');
        code(defaults[key],key,key==='market' ? /^[a-z]{2,3}$/iu : /^[a-z]{3}$/iu);
      } else {
        const field = fields[key];
        if (!info.names.includes(field) || used.has(field)) throw new Error('Select a distinct available column for '+key+'.');
        used.add(field);
      }
    }
  }

  function quote(value) {
    // Preparing CSV is the only path that writes user-supplied cells back to a spreadsheet.
    if (/^[\s\p{Cf}]*[=+@-]/u.test(value.normalize('NFKC'))) {
      throw new Error('Rename cells that start like a spreadsheet formula before preparing CSV.');
    }
    return /[,"\n]/u.test(value) ? '"'+value.replaceAll('"','""')+'"' : value;
  }

  function mapCSV(csv,recipe={}) {
    const {columns:fields,defaults={}} = recipe;
    const rows = globalThis.LocalTable.parse(csv,[]);
    const info = inspect(rows);
    checkMapping(info,fields,defaults);
    const source = {...fields,...info.retained};
    const headers = [...required,...Object.keys(info.retained)];
    const line = row=>headers.map(k=>quote(Object.hasOwn(defaults,k) ? defaults[k] : row[source[k]])).join(',');
    const converted = [headers.join(','),...rows.map(line)].join('\n');
    parseCSV(converted);
    return converted;
  }

  function evidence(row,t) {
    if (row.tracking === 'off') return ['untracked',t('Tracking off','未啟用追蹤')];
    if (row.results === null) return ['unknown',t('No result count','未提供成效數')];
    if (row.event === 'mixed') return ['mixed',t('Choose one event','請指定單一事件')];
    if (row.tracking !== 'on') return ['unknown',t('Tracking unconfirmed','追蹤狀態不明')];
    if ([row.age_hours,row.click_days,row.view_days].includes(null)) {
      return ['unknown',t('Check age and both windows','請確認經過時間與兩個歸因窗')];
    }
    const hours = Math.max(row.click_days,row.view_days)*24 + 48;
    if (row.age_hours < hours) return ['pending',t('Wait through attribution and processing','歸因與處理期間尚未結束')];
    return ['ready',t('Window and reporting buffer elapsed','已超過歸因與處理期間')];
  }

  const distinct = (rows,key) => [...new Set(rows.map(row=>row[key]))].sort();
  const divide = (sum,n) => n ? sum / n : null;
  function outcomeReason(rows,t) {
    if (!rows.length) return t('No matching campaigns','沒有符合條件的活動');
    if (rows.some(row=>row.status !== 'ready')) {
      return t('Check each event, tracking setting and time window before comparing outcomes.',
        '先確認每列的事件、追蹤狀態與歸因時間，再比較成效。');
    }
    if (distinct(rows,'event').length > 1) return t('Different conversion events','轉換事件不同');
    if (['click_days','view_days'].some(key=>distinct(rows,key).length > 1)) return t('Different attribution windows','歸因窗不同');
    return '';
  }

  function aggregate(rows,t) {
    // Spend in millionths avoids adding rounded CPCs. Reject totals beyond safe integer range.
    const units = rows.reduce((sum,row)=>sum+Math.round(row.spend*1e6),0);
    if (!Number.isSafeInteger(units)) throw new Error('Split the file into smaller spend totals.');
    const spend = units/1e6;
    const clicks = rows.reduce((sum,row)=>sum+row.clicks,0);
    const why = outcomeReason(rows,t);
    const results = why ? null : rows.reduce((sum,row)=>sum+row.results,0);
    const event = distinct(rows,'event').length===1 ? rows[0].event : null;
    const reason = why || (results===0
      ? t('Zero reported results. Cost per result is undefined.','已回報零筆成效，無法計算單次成本。')
      : t('Same event and windows. Check the date range and reporting level.','事件與歸因窗相同，仍須核對日期和報表層級。'));
    return {count:rows.length,spend,clicks,cpc:divide(spend,clicks),results,event,cpa:divide(spend,results),reason};
  }

  function annotate(row,filters,t) {
    const [status, message] = evidence(row,t);
    const otherMarket = filters.market && row.market !== filters.market;
    const reason = row.currency !== filters.currency ? t('Other currency','幣別不同') :
      otherMarket ? t('Other market','市場不同') : '';
    const delayed = row.age_hours !== null && row.age_hours < 8;
    const note = delayed ? t('Recent spend may lag. ','近期花費可能延遲。')+message : message;
    return {...row,status,reason,included:!reason,note,cpc:divide(row.spend,row.clicks)};
  }

  function compare(input,options={}) {
    const normalized = validate(input);
    const t = locale(options.lang);
    const currencies = distinct(normalized,'currency');
    const currency = options.currency || currencies[0];
    if (!currencies.includes(currency)) throw new Error('Select a currency in the report.');
    const market = options.market || '';
    const markets = distinct(normalized.filter(row=>row.currency===currency),'market');
    if (market && !markets.includes(market)) throw new Error('Select a market with this currency.');
    const rows = normalized.map(row=>annotate(row,{market,currency},t));
    const overall = aggregate(rows.filter(row=>row.currency===currency),t);
    const focus = aggregate(rows.filter(row=>row.included),t);
    const ratio = focus.cpc === null || focus.count===overall.count ? null : divide(focus.cpc,overall.cpc);
    return {currency,market,markets,currencies,overall,focus,ratio,rows};
  }

  function share(report,lang='en') {
    const t = locale(lang);
    const {overall,focus,ratio} = report;
    const change = focus.count===overall.count ? t('No separate comparison','未另選對照範圍') :
      ratio === null ? t('Unavailable','無法計算') : (ratio>0 && ratio<0.01 ? '<0.01' : ratio.toFixed(2))+'×';
    return [
      '### AI Ads Planner · LS-Labs',
      t('Selected rows / same currency','選取列 / 同幣別列')+' · '+focus.count+' / '+overall.count,
      t('Selected CPC / blended CPC','指定範圍 CPC / 整體 CPC')+' · '+change,
      t('Each CPC is total spend divided by total clicks. Verify geography, dates and reporting level.',
        '各組均以總花費除以總點擊次數。請核對市場、日期與報表層級。'),
      focus.reason,
      t('Method · https://lslabs.tw/en/chatgpt-ads-calculator/','方法 · https://lslabs.tw/chatgpt-ads-calculator/')
    ].join('\n\n');
  }

  globalThis.AdsBench = Object.freeze({example,parseCSV,compare,share,columns,mapCSV});
})();
