"""Convert an agent-prepared campaign brief to an auditable field plan. No account access."""
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__:
    from . import benchmark, cases
    from . import economics as pricing
else:
    import benchmark
    import cases
    import economics as pricing

KEYS = ('intent', 'hint', 'headline', 'body', 'landing', 'evidence', 'exclude')
EXAMPLE = Path(__file__).resolve().parent.parent / 'examples' / 'shop.json'


def text(value, multiline=False):
    if not isinstance(value, str) or not value.strip() or len(value) > 800:
        return False
    return all(c.isprintable() or (multiline and c in '\r\n') for c in value)


def validate(spec, rates):
    if not text(spec['offer']) or not re.fullmatch('[A-Z]{2}', spec['market']):
        raise ValueError('Provide product and 2-letter target market')
    if spec['currency'] not in rates or not re.fullmatch('[A-Z]{3}', spec['currency']):
        raise ValueError('No conversion for this currency')
    if spec['trade'] not in benchmark.TRADES or spec['kind'] not in ('lead', 'order'):
        raise ValueError('Use order or lead for economics. Filter other event types with cases.py.')
    if not isinstance(spec.get('settled', False), bool):
        raise TypeError('Use true or false for settled')
    ideas = spec['ideas']
    if not isinstance(ideas, list) or not 2 <= len(ideas) <= 4:
        raise ValueError('Draft two to four distinct intents')
    for idea in ideas:
        if not isinstance(idea, dict) or not all(text(idea[k], multiline=k == 'body') for k in KEYS):
            raise ValueError('Missing campaign evidence or copy')
    if len({i['intent'].strip().casefold() for i in ideas}) != len(ideas):
        raise ValueError('Repeated intent')


def amounts(spec):
    scale = pricing.factor(spec['currency'])

    def amount(key):
        return pricing.units(spec[key], key, scale) if spec.get(key) is not None else None

    budget, fee, spent = amount('budget'), amount('fee'), amount('spent')
    if not budget or fee is None or spent is None or fee >= budget:
        raise ValueError('Use a positive budget, a smaller fixed fee and separate media spend')
    margin = amount('margin')
    if margin == 0:
        raise ValueError('Require a positive order contribution or null')
    close = pricing.event_ratio(spec['kind'], spec.get('close'))
    if spent and 'events' not in spec:
        raise ValueError('Include events for past spend. Use null when tracking is unknown.')
    events = pricing.units(spec['events'], 'events') if spec.get('events') is not None else None
    if events and not spent:
        raise ValueError('Results require attributable media spend')
    balance = budget - fee - spent
    return {'factor': scale, 'total': budget, 'fee': fee, 'spent': spent, 'left': max(0, balance),
            'overspend': max(0, -balance), 'margin': margin, 'close': close, 'cap': amount('risk_cap'), 'events': events}


def cash(value, a):
    return value // a['factor'] if value % a['factor'] == 0 else value/a['factor']


def economics(a):
    if a['margin'] is None or a['close'] is None:
        return None
    return pricing.limits(a['total'], a['fee'], a['margin'], a['close'], a['factor'])


def progress(spec, a, econ):
    if not econ or not a['spent'] or a['events'] is None:
        return None
    if spec.get('tracking') != 'verified' or not spec.get('settled'):
        return None
    cost = Decimal(a['fee'] + a['spent']) / a['factor']
    return pricing.progress(cost, a['events'], Decimal(a['margin']) / a['factor'], a['close'], spec['kind'])


def scenario(row, bounds, target, matched):
    point = row['cpc'] is not None
    return {
        'id': row['id'], 'source': row['url'], 'market': row['market'], 'trade': row['industry'],
        'date': row['published'], 'cpc': row['cpc'], 'currency': row['currency'], 'rate': row['rate'],
        'rate_base': row['rate_base'], 'cpc_range': row.get('cpc_range'), 'match': matched,
        'clicks': bounds[0] if point else None, 'clicks_range': None if point else bounds,
        'required_rate': benchmark.threshold_rate(target, bounds[0]) if point and target else None,
        'covers': cases.covers(bounds, row['rate'], target), 'note': row['note'],
    }


def evidence(spec, db, a, econ):
    kind, market = spec['kind'], spec['market']
    trade = benchmark.TRADES[spec['trade']][1]
    rows = db['cases']
    selected = [r for r in rows if r['kind'] == kind]
    paired = [r for r in selected if cases.paired(r)]
    industry = [r for r in paired if trade and r['industry'] == trade]
    matched = [r for r in industry if r['market'] == market]
    priced = [r for r in rows if r['market'] == market and cases.has_price(r)]
    counts = cases.coverage(selected)
    counts.update(event_reports=len(selected), event_sources=counts['source_urls'],
                  reports=len(rows), source_urls=cases.sources(rows), same_trade=len(industry),
                  matched=len(matched), matched_sources=cases.sources(matched),
                  local_prices={'rows': len(priced), 'source_urls': cases.sources(priced)})
    ordered = sorted(paired, key=lambda r: (r in matched, r in industry, r['market'] == market, r['published']), reverse=True)
    media = Decimal(a['total'] - a['fee']) / a['factor']
    target = econ['events'] if econ else None
    scenarios = [scenario(r, cases.click_bounds(media, r, db['rates'], spec['currency']), target, r in matched)
                 for r in ordered]
    counts['covers_all_markets'] = sum(s['covers'] is True for s in scenarios) if econ and paired else None
    counts['covers_matched'] = sum(s['covers'] is True for s in scenarios if s['match']) if econ and matched else None
    counts['sensitive_to_cpc_range'] = sum(s['covers'] is None for s in scenarios) if econ else None
    return counts, scenarios


def allocate(spec, a, econ, current):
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
    if a['overspend']:
        gates.append('budget_exceeded')
    if not a['left']:
        gates.append('no_budget_left')
    if current and current['additional_events_to_date']:
        gates.append('review_cost_above_break_even')
    count = len(spec['ideas'])
    available = min(a['left'], max(0, (a['cap'] or 0)-a['spent']))
    if available < count and not gates:
        gates.append('too_little_for_comparison')
    test = 0 if gates else available
    share, odd = divmod(test,count)
    cells = [share + int(i < odd) for i in range(count)]
    assert sum(cells)+a['fee']+a['spent']+(a['left']-test)==a['total']+a['overspend']
    return {'decision':'hold' if gates else 'controlled_test','gates':gates,
            'test':cash(test,a),'cells':[cash(v,a) for v in cells],
            'reserve':cash(a['left']-test,a),'fee':cash(a['fee'],a),'spent':cash(a['spent'],a),
            'overspend':cash(a['overspend'],a),
            'basis':'Equal exploratory caps across independent experiments. Not delivery predictions or platform settings.'}


def trial_cost(a, decision):
    if not decision['test']:
        return None
    media = a['spent'] + pricing.units(decision['test'], 'test', a['factor'])
    cost = media + a['fee']
    orders, events = pricing.targets(cost, a['margin'], a['close'])
    return {'media_limit':cash(media,a),'all_in':cash(cost,a),'orders':orders,'events':events,
            'media_ceiling_per_event':cash(media//events,a),
            'additional_events':max(0,events-(a['events'] or 0))}


def plan(spec, offline=True):
    db, source = benchmark.load('en', offline)
    validate(spec,db['rates'])
    spec = {**spec, 'market': cases.market_code(spec['market'])}
    a = amounts(spec)
    econ = economics(a)
    counts, scenarios = evidence(spec,db,a,econ)
    source.update(fx_date=db['rates']['date'],latest_case=max(r['published'] for r in db['cases']))
    current = progress(spec, a, econ)
    decision = allocate(spec, a, econ, current)
    return {'offer': spec['offer'], 'market': spec['market'], 'currency': spec['currency'], 'event': spec['kind'],
            'source': source, 'evidence': counts, 'economics': econ, 'allocation': decision, 'scenarios': scenarios,
            'progress': current, 'trial': trial_cost(a, decision),
            'groups': [{key: idea[key] for key in KEYS} for idea in spec['ideas']]}


def report(data, folder):
    folder.mkdir()
    def line(content):
        return content.replace('<','&lt;').replace('>','&gt;')

    alloc, evidence = data['allocation'],data['evidence']
    body = [data['offer'],alloc['decision'],', '.join(alloc['gates']),data['currency']+' · '+str(alloc['test'])+' test / '+str(alloc['reserve'])+' reserve']
    if data['economics']:
        body.append('Full budget break-even events: '+str(data['economics']['events']))
    if alloc['overspend']:
        body.append('Budget exceeded by ' + str(alloc['overspend']))
    if data['progress']:
        body.append('Additional events to cover incurred costs: ' + str(data['progress']['additional_events_to_date']))
    if data['trial']:
        body.append('Test including fees and prior spend: '+str(data['trial']['events'])+' events to cover costs')
    for cell, idea in zip(alloc['cells'],data['groups'],strict=True):
        body += ['',idea['intent']+' · '+str(cell), *(key+' — '+idea[key] for key in KEYS[1:])]
    body += ['', 'Check tracking and attribution before judging a result. Never infer orders from leads.']
    (folder/'plan.txt').write_text('\n'.join(body)+'\n',encoding='utf8')
    (folder/'evidence.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    card = f"""# AI Ads Planner · ChatGPT Ads · {data['event']} comparison

{evidence['matched']} same-market, same-trade pairs from {evidence['matched_sources']} source URLs.
{evidence['paired']} paired rows across markets from {evidence['paired_sources']} URLs.
{evidence['positive_paired']} report a positive rate. {evidence['positive_with_spend']} of those also report spend.
Latest publication: {data['source']['latest_case']}.
These counts describe selected reports. They cannot predict lift or an optimal budget.

[Recheck the public evidence](https://lslabs.tw/en/chatgpt-ads-calculator/) · LS-Labs · CC BY 4.0
"""
    (folder/'share.md').write_text(line(card),encoding='utf8')


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('brief', nargs='?', help='path to a brief, or - for standard input')
    inputs.add_argument('--example', action='store_true', help='use the bundled demonstration brief')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--offline', action='store_true', help='use the bundled snapshot (default)')
    mode.add_argument('--live', action='store_true', help='request the public calculator and label any fallback')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read() if args.brief == '-' else (EXAMPLE if args.example else Path(args.brief)).read_bytes()
        result = plan(json.loads(raw, parse_float=Decimal), offline=not args.live)
        if args.out:
            report(result,args.out)
        sys.stdout.write(json.dumps(result,ensure_ascii=False)+'\n')
    except (KeyError,TypeError,ValueError,InvalidOperation,OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
