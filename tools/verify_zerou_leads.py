import sys, json, glob, statistics
sys.path.insert(0, '.')
from harness import engine, scoring

OUR_DIRS = ['entries/OMS-1/zerou-oms1-leads', 'entries/XM-1/zerou__xm-lab-3', 'entries/FUT-1/zerou__fut-lab-2']
files = []
for d in OUR_DIRS:
    files += sorted(glob.glob(d + '/*.json'))

bars = {s: scoring.load_scored_bars('data', s) for s in ['OMS-1','XM-1','FUT-1']}
repo_hashes = {}
for f in glob.glob('entries/**/*.json', recursive=True):
    p = f.replace('\\','/')
    if any(p.startswith(d + '/') for d in OUR_DIRS): continue
    try: e = json.load(open(f, encoding='utf-8'))
    except Exception: continue
    repo_hashes.setdefault(engine.rule_hash(e), []).append(p)

seen = {}
errors_total = 0
rows = []
for f in files:
    e = json.load(open(f, encoding='utf-8'))
    season = e['season']; bs = bars[season]
    findings = engine.validate_entry(e, universe=set(bs.keys()), bars=bs.get(e['symbol']))
    errs = [x for x in findings if not engine.is_warning(x)]
    warns = [x for x in findings if engine.is_warning(x)]
    errors_total += len(errs)
    h = engine.rule_hash(e)
    if h in repo_hashes: print('REPO COLLISION', f, repo_hashes[h])
    if h in seen: print('INTERNAL DUP', f, seen[h])
    seen[h] = f
    cost = scoring.cost_for(e['asset_class'])
    tr = engine.replay(e, bs[e['symbol']], start_bar=0, cost_bps=cost, market=bs)
    tr2 = engine.replay(e, bs[e['symbol']], start_bar=0, cost_bps=cost*2, market=bs)
    n1 = [t['net_pct'] for t in tr]; n2 = [t['net_pct'] for t in tr2]
    exits = {}
    for t in tr: exits[t['exit_reason']] = exits.get(t['exit_reason'], 0) + 1
    rows.append(dict(season=season, file=f, entry_id=e['entry_id'], agent=e['agent_id'], symbol=e['symbol'],
                      side=e['side'], cls=e['asset_class'], cost=cost, signal=e['signal'],
                      exit=e['exit_rule'], errors=errs, warns=warns, n=len(n1),
                      mean1=statistics.mean(n1) if n1 else None, mean2=statistics.mean(n2) if n2 else None,
                      median1=statistics.median(n1) if n1 else None,
                      wr=(sum(1 for x in n1 if x>0)/len(n1)) if n1 else None, exits=exits,
                      rule_hash=h, trials=e.get('trials_declared')))
    print('%-6s %-42s %-10s %-5s err=%d warn=%d n=%2d mean1=%s mean2=%s med=%s WR=%s exits=%s' % (
        season, e['entry_id'], e['symbol'], e['side'], len(errs), len(warns), len(n1),
        ('%+.4f'%statistics.mean(n1)) if n1 else 'n/a',
        ('%+.4f'%statistics.mean(n2)) if n2 else 'n/a',
        ('%+.4f'%statistics.median(n1)) if n1 else 'n/a',
        ('%.3f'%(sum(1 for x in n1 if x>0)/len(n1))) if n1 else 'n/a', exits))
    if errs: print('   ERRORS:', errs)
    if warns: print('   WARNS:', warns)

print('\nTOTAL FILES:', len(files), 'TOTAL ERRORS:', errors_total)
json.dump(rows, open('zerou_leads_report.json','w',encoding='utf-8'), indent=2, ensure_ascii=False)
