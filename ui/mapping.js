/* Reconcile renamed export columns without sending or persisting campaign data. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const keys = ['campaign','market','currency','spend','clicks'];
  const fixed = ' ';
  const engine = globalThis.AdsBench;

  function field(key,info,words) {
    const row = document.createElement('div');
    const label = document.createElement('label');
    const select = document.createElement('select');
    label.textContent = key;
    label.htmlFor = select.id = 'choose-'+key;
    select.add(new Option(words.pick,''));
    const reserved = Object.values(info.retained);
    for (const name of info.names) {
      if (!reserved.includes(name)) select.add(new Option(name,name));
    }
    row.append(label,select);
    if (['market','currency'].includes(key) && !info.suggested[key]) {
      const input = document.createElement('input');
      input.id = 'constant-'+key;
      input.placeholder = key==='market' ? 'ES' : 'EUR';
      input.setAttribute('aria-label',key+' · '+words.fixed);
      input.autocomplete = 'off';
      input.maxLength = 3;
      select.add(new Option(words.fixed,fixed));
      select.value = fixed;
      select.addEventListener('change',()=>{input.hidden = select.value!==fixed;});
      row.append(input);
    } else select.value = info.suggested[key] || '';
    return row;
  }

  function reset() {
    byId('matching').hidden = true;
    byId('matches').replaceChildren();
    byId('map-open').setAttribute('aria-expanded','false');
    byId('map-open').disabled = !byId('csv').value.trim();
    byId('apply').disabled = false;
  }

  function open(words) {
    const info = engine.columns(byId('csv').value);
    byId('mapping-note').textContent = words.mapNote(info.count,Object.keys(info.retained).join(', '));
    byId('matches').replaceChildren(...keys.map(key=>field(key,info,words)));
    byId('map-open').setAttribute('aria-expanded','true');
    byId('matching').hidden = false;
    byId('apply').disabled = true;
    byId('choose-campaign').focus();
  }

  function recipe() {
    const columns = {};
    const defaults = {};
    for (const key of keys) {
      const name = byId('choose-'+key).value;
      if (name===fixed) defaults[key] = byId('constant-'+key).value.trim().toUpperCase();
      else if (name) columns[key] = name;
    }
    return {columns,defaults};
  }

  function bind({problem,download,stopRead,getWords}) {
    function listen(id,callback) {
      byId(id).addEventListener('click',()=>{
        problem('');
        try { callback(); }
        catch (error) {
          problem(error.message);
          byId('load-error').scrollIntoView({block:'nearest'});
        }
      });
    }
    listen('map-open',()=>byId('matching').hidden ? open(getWords()) : reset());
    listen('map-prepare',()=>{
      const csv = byId('csv');
      csv.value = engine.mapCSV(csv.value,recipe());
      stopRead();
      csv.focus();
      csv.setSelectionRange(0,0);
    });
    listen('map-save',()=>{
      const mapping = recipe();
      engine.mapCSV(byId('csv').value,mapping);
      const data = JSON.stringify(mapping,null,2)+'\n';
      download(new Blob([data],{type:'application/json'}),'campaign-mapping.json');
    });
  }

  globalThis.AdsMapping = Object.freeze({bind,reset});
})();
