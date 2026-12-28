"""Convert an agent-prepared campaign brief to an auditable field plan. No account access."""
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from benchmark import CENTS, TRADES, case_clicks, load, reaches, threshold_rate

LIMIT = 10**12
KEYS = ('intent', 'hint', 'headline', 'body', 'landing', 'evidence', 'exclude')


def number(value, name, factor=1):
    amount = Decimal(str(value)) * factor
    if not amount.is_finite() or not 0 <= amount <= LIMIT or amount != int(amount):
        raise ValueError(f'Invalid {name} or unsupported minor unit precision')
    return int(amount)


def text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 800 and all(c.isprintable() for c in value)


def validate(spec, rates):
    if not text(spec['offer']) or not re.fullmatch('[A-Z]{2}', spec['market']):
        raise ValueError('Provide product and 2-letter target market')
    if spec['currency'] not in rates or not re.fullmatch('[A-Z]{3}', spec['currency']):
        raise ValueError('No conversion for this currency')
    if spec['trade'] not in TRADES or spec['kind'] not in ('lead', 'order'):
        raise ValueError('Unknown trade or event. Check ad eligibility first.')
    if spec['kind'] == 'order' and spec.get('close') not in (None, 1):
        raise ValueError('Use inquiries per order only with a lead event')
    if not isinstance(spec.get('settled', False), bool):
        raise ValueError('Use true or false for settled')
    ideas = spec['ideas']
    if not isinstance(ideas, list) or not 2 <= len(ideas) <= 4:
        raise ValueError('Draft two to four distinct intents')
    for idea in ideas:
        if not isinstance(idea, dict) or not all(text(idea[k]) for k in KEYS):
            raise ValueError('Missing campaign evidence or copy')
    if len({i['intent'].strip().casefold() for i in ideas}) != len(ideas):
        raise ValueError('Repeated intent')


def amounts(spec):
    f = 10 ** CENTS.get(spec['currency'], 2)
    def cash(key):
        return number(spec[key], key, f) if spec.get(key) is not None else None

    budget, fee, spent = cash('budget'), cash('fee'), cash('spent')
    if not budget or fee is None or spent is None or fee + spent > budget:
        raise ValueError('Use a positive total and separate fee and media spend within budget')
    margin = cash('margin')
    cap = cash('risk_cap')
    close = number(spec['close'], 'close') if spec['kind']=='lead' and spec.get('close') is not None else 1
    if margin == 0 or not close:
        raise ValueError('Require a positive order contribution and inquiries per order')
    if spec['kind']=='lead' and spec.get('close') is None:
        margin = None
    events = number(spec['events'], 'events') if spec.get('events') is not None else None
    if events and not spent:
        raise ValueError('Results require attributable media spend')
    return dict(factor=f, total=budget, fee=fee, spent=spent, left=budget-fee-spent,
                margin=margin, close=close, cap=cap, events=events)


def cash(value, a):
    return value // a['factor'] if value % a['factor'] == 0 else value/a['factor']


def economics(a):
    if a['margin'] is None:
        return None
    need = (a['total'] + a['margin']-1) // a['margin']
    return {'orders':need, 'events':need*a['close'],
            'max_blended_cost_per_event':cash(a['margin']//a['close'], a),
            'max_media_cost_per_event_at_target':cash((a['total']-a['fee'])//(need*a['close']), a)}


def subset(rows):
    return {'rows':len(rows), 'source_urls':len({r['url'] for r in rows})}


def evidence(spec, db, a, econ):
    kind, market = spec['kind'], spec['market']
    trade = TRADES[spec['trade']][1]
    cases = db['cases']
    with_rate = [r for r in cases if r.get('kind') == kind and r.get('rate') is not None]
    paired = [r for r in with_rate if r.get('cpc')]
    industry = [r for r in paired if trade and r.get('industry') == trade]
    matched = [r for r in industry if r.get('market') == market]
    priced = [r for r in cases if r.get('market') == market and r.get('cpc')]
    counts = {'reports':len(cases),'with_rate':len(with_rate),'paired':len(paired),
              'same_trade':len(industry),'matched':len(matched),'local_prices':subset(priced),
              'paired_sources':subset(paired)['source_urls'],'matched_sources':subset(matched)['source_urls']}
    ordered = sorted(paired, key=lambda r:(r in matched, r in industry, r.get('market') == market, r['published']),reverse=True)
    scenarios = []
    for r in ordered:
        clicks = case_clicks(Decimal(a['total']-a['fee'])/a['factor'],r,db['rates'],spec['currency'])
        scenarios.append({'id':r['id'],'source':r['url'],'market':r.get('market'),'trade':r.get('industry'),
                          'date':r['published'],'cpc':r['cpc'],'currency':r['currency'],'rate':r['rate'],
                          'match':r in matched,'clicks':clicks,
                          'required_rate':threshold_rate(econ['events'],clicks) if econ else None,
                          'covers':reaches(clicks,r['rate'],econ['events']) if econ else None})
    counts['covers_all_markets'] = sum(s['covers'] for s in scenarios) if econ and paired else None
    counts['covers_matched'] = sum(s['covers'] for s in scenarios if s['match']) if econ and matched else None
    return counts, scenarios


def allocate(spec, a, econ):
    gates = []
    if spec.get('availability') != 'verified':
        gates.append('confirm_market_account_and_policy')
    if spec.get('tracking') != 'verified':
        gates.append('verify_event_tracking')
    if not econ:
        gates.append('need_margin_or_close')
    if a['spent'] and spec['kind']=='lead':
        gates.append('verify_downstream_orders')
    if a['spent'] and (a['events'] is None or not spec.get('settled')):
        gates.append('wait_for_settled_results')
    if not a['cap']:
        gates.append('need_explicit_total_media_risk_limit')
    if a['cap'] is not None and a['cap'] <= a['spent']:
        gates.append('risk_limit_used')
    if not a['left']:
        gates.append('no_budget_left')
    if (a['spent'] and a['events'] is not None and spec.get('settled') and econ
            and a['events']*a['margin'] < (a['fee']+a['spent'])*a['close']):
        gates.append('review_cost_above_break_even')
    count = len(spec['ideas'])
    available = min(a['left'], max(0, (a['cap'] or 0)-a['spent']))
    if available < count and not gates:
        gates.append('too_little_for_comparison')
    test = 0 if gates else available
    share, odd = divmod(test,count)
    cells = [share + int(i < odd) for i in range(count)]
    assert sum(cells)+a['fee']+a['spent']+(a['left']-test)==a['total']
    return {'decision':'hold' if gates else 'controlled_test','gates':gates,
            'test':cash(test,a),'cells':[cash(v,a) for v in cells],
            'reserve':cash(a['left']-test,a),'fee':cash(a['fee'],a),'spent':cash(a['spent'],a),
            'basis':'Equal exploratory caps across independent experiments. Not delivery predictions or platform settings.'}


def trial_cost(a, decision):
    if not decision['test']:
        return None
    media = a['spent'] + number(decision['test'], 'test', a['factor'])
    cost = media + a['fee']
    orders = (cost + a['margin'] - 1) // a['margin']
    events = orders * a['close']
    return {'media_limit':cash(media,a),'all_in':cash(cost,a),'orders':orders,'events':events,
            'media_ceiling_per_event':cash(media//events,a),
            'additional_events':max(0,events-(a['events'] or 0))}


def plan(spec, offline=False):
    db, source = load('en',offline)
    validate(spec,db['rates'])
    a = amounts(spec)
    econ = economics(a)
    counts, scenarios = evidence(spec,db,a,econ)
    source.update(fx_date=db['rates']['date'],latest_case=max(r['published'] for r in db['cases']))
    decision = allocate(spec,a,econ)
    return dict(offer=spec['offer'], market=spec['market'], currency=spec['currency'], event=spec['kind'],
                source=source,evidence=counts,economics=econ,allocation=decision,scenarios=scenarios,
                trial=trial_cost(a,decision),
                groups=[{key:idea[key] for key in KEYS} for idea in spec['ideas']])


def report(data, folder):
    folder.mkdir()
    def line(content):
        return content.replace('<','&lt;').replace('>','&gt;')

    alloc, evidence = data['allocation'],data['evidence']
    body = [data['offer'],alloc['decision'],', '.join(alloc['gates']),data['currency']+' · '+str(alloc['test'])+' test / '+str(alloc['reserve'])+' reserve']
    if data['economics']:
        body.append('Full budget break-even events: '+str(data['economics']['events']))
    if data['trial']:
        body.append('Test including fees and prior spend: '+str(data['trial']['events'])+' events to cover costs')
    for cell, idea in zip(alloc['cells'],data['groups'],strict=True):
        body += ['',idea['intent']+' · '+str(cell), *(key+' — '+idea[key] for key in KEYS[1:])]
    body += ['', 'Check tracking and attribution before judging a result. Never infer orders from leads.']
    (folder/'plan.txt').write_text('\n'.join(body)+'\n',encoding='utf8')
    (folder/'evidence.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    card = f"""# AI Ads Planner · ChatGPT Ads · {data['event']} comparison

{evidence['matched']} same-market, same-trade pairs from {evidence['matched_sources']} source URLs.
{evidence['paired']} paired rows across markets. Latest publication: {data['source']['latest_case']}.
These counts describe selected reports. They cannot predict lift or an optimal budget.

[Recheck the public evidence](https://lslabs.tw/en/chatgpt-ads-calculator/) · LS-Labs · CC BY 4.0
"""
    (folder/'share.md').write_text(line(card),encoding='utf8')


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument('brief')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--out',type=Path)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read() if args.brief=='-' else Path(args.brief).read_bytes()
        result = plan(json.loads(raw),args.offline)
        if args.out:
            report(result,args.out)
        sys.stdout.write(json.dumps(result,ensure_ascii=False)+'\n')
    except (KeyError,TypeError,ValueError,InvalidOperation,OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
