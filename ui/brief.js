/* Receive only aggregate fields approved for the anonymous export. */
globalThis.AdsBrief = (canvas, {ratio,selected,total,explanation,lang}) => {
  const context = canvas.getContext('2d');
  if (!context) return false;
  const tw = lang === 'zh-TW';
  const t = (english, chinese) => tw ? chinese : english;
  const palette = getComputedStyle(document.documentElement);
  const color = name => palette.getPropertyValue('--' + name);
  const font = palette.getPropertyValue('--text');

  function fill(x, y, width, height, shade) {
    context.fillStyle = color(shade);
    context.fillRect(x, y, width, height);
  }

  function text(value, x, y, size, style = {}) {
    const {shade = 'ink',weight = 500,width = 1080,align = 'left'} = style;
    context.fillStyle = color(shade);
    context.font = weight + ' ' + size + 'px ' + font;
    context.textAlign = align;
    context.fillText(value, x, y, width);
  }

  function bar(amount,y,shade) {
    fill(655, y, 470, 36, 'stripe');
    fill(655, y, Math.round(amount * 470), 36, shade);
  }

  function multiplier(value) {
    if (value === null) return '—';
    if (value > 0 && value < .01) return '<0.01×';
    return value.toLocaleString(lang, {minimumFractionDigits:2,maximumFractionDigits:2}) + '×';
  }

  fill(0, 0, 1200, 630, 'paper');
  fill(60, 39, 44, 44, 'ink');
  fill(68, 60, 6, 14, 'paper');
  fill(68, 49, 6, 7, 'spark');
  fill(79, 49, 6, 25, 'paper');
  fill(90, 55, 6, 19, 'paper');
  text('AI Ads Planner', 122, 73, 36, {weight:700});
  text('LS-Labs', 1140, 72, 30, {align:'right',weight:600});
  fill(60, 108, 1080, 3, 'ink');
  text(t('Cost per click','每次點擊成本'),60,180,38,{weight:700});
  text(multiplier(ratio), 54, 324, 138, {width:545,weight:700,shade:'accent'});
  const baseline = t('Selected CPC ÷ overall CPC', '所選範圍點擊成本 ÷ 整體點擊成本');
  const same = selected === total;
  const missing = same ? t('No separate comparison','未另選對照範圍') : t('Ratio unavailable','無法計算倍數');
  text(ratio === null ? missing : baseline,60,380,29,{shade:'dim',width:550});
  const count = t('Selected rows · ' + selected + ' of ' + total, '同幣別共 ' + total + ' 筆，選取 ' + selected + ' 筆');
  if (ratio === null) {
    text(count,655,234,31,{weight:600,width:470});
    const advice = same ? t('Compare a single market.','請選擇單一市場。') : t('Check spend and click totals.','請核對花費與點擊次數。');
    text(advice,655,291,27,{width:470});
  } else {
    const longest = Math.max(1, ratio);
    text(t('All rows in one currency','同幣別全部資料'),655,183,25,{width:470});
    bar(1 / longest,202,'shade');
    text(count,655,288,25,{weight:600,width:470});
    bar(ratio / longest,307,'accent');
  }
  fill(60, 427, 1080, 93, 'stripe');
  fill(60, 427, 6, 93, 'flag');
  text(explanation,88,484,25,{weight:600,width:1024});
  const credit = t('lslabs.tw/en/chatgpt-ads-calculator/', 'lslabs.tw/chatgpt-ads-calculator/');
  text(credit,60,585,24,{weight:600,shade:'accent'});
  text(t('Within one report','單份報表內比較'),1140,585,24,{shade:'dim',align:'right'});
  return true;
};
