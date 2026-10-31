# Export the page model (hdb_location.js, hdb_drivers.js, hdb_replay.js, hdb_trees.js) as Power BI tables.
import json, csv, math, sys
from pathlib import Path
REPO = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
def load(f):
    s = (REPO / f).read_text(); return json.loads(s[s.index('{'):s.rindex('}') + 1])
LC, D, RP, TR = load('hdb_location.js'), load('hdb_drivers.js'), load('hdb_replay.js'), load('hdb_trees.js')
M = LC['model']; Y0 = D['latest_sale_year']; BASE_TOWN = D['base_town']
def write(name, header, rows):
    with open(OUT / name, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)
    print(f'{name}: {len(rows):,} rows')

# ---------- 1. coefficients: page model + the 20 replay refits, one row per term ----------
DRV_INFO = {'income_k': ('Driver', 'income', 1, 'per $1,000 of monthly household income, the year before the sale'),
            'avl4_k': ('Driver', 'rfs_bto', 4, 'per 1,000 flats offered 4 years before (RFS to 2000, BTO launched from 2001)'),
            'sold4_k': ('Driver', 'hdb_sold', 4, 'per 1,000 HDB flats sold 4 years before (SingStat)'),
            'tight36': ('Policy stance', 'stance', 0, 'per point of policy stance: direction x intensity of rounds announced in the 36 months before the sale')}
LOC_INFO = {'dist_to_cbd_km': ('Location', 'per km from the CBD'), 'dist_to_mall_km': ('Location', 'per km to the nearest mall'),
            'dist_to_nearest_high_demand_primary_school_km': ('Location', 'per km to the nearest popular primary school'),
            'within_1km_high_demand_primary_school_flag': ('Location', 'if a popular primary school is within 1 km'),
            'mrt_open_km': ('MRT', 'per km to the nearest open MRT station (capped at 3 km)'),
            'mrt_new_gain': ('MRT', 'per km closer an announced, not yet open station will bring the block (capped at 3 km)'),
            'stage_early': ('MRT', 'if an announced station is closer and in the first half of its build'),
            'stage_late': ('MRT', 'if an announced station is closer and in the second half of its build')}
towns = sorted([BASE_TOWN] + [t for t in M['coef'] if t not in DRV_INFO and t not in ('floor_area_sqm', 'flat_age', 'storey')])
def coef_rows(version, sort, m, cols):
    rows = [[version, sort, 'intercept', 'Intercept', '', m['beta'], 'starting value', '']]
    rows += [[version, sort, 'floor_area_sqm', 'Floor area', '', m['coef']['floor_area_sqm'], 'per m2 of floor area', ''],
             [version, sort, 'flat_age', 'Flat age (straight line)', '', m['coef']['flat_age'], 'per year of flat age', ''],
             [version, sort, 'storey', 'Storey', '', m['coef']['storey'], 'per floor (middle of the 3-floor range)', '']]
    rows += [[version, sort, f'age_bend_{k}', 'Lease-decay bend', int(k), b, f'extra per year of age beyond {k}', ''] for k, b in m['age_coef'].items()]
    rows += [[version, sort, t, 'Town', '', 0.0 if t == BASE_TOWN else m['coef'].get(t, 0.0), 'vs the same flat in Ang Mo Kio' if t != BASE_TOWN else 'base town', t] for t in towns]
    rows += [[version, sort, t, 'Flat type', '', b, 'vs a 4-room flat' if t != '4 ROOM' else 'base type', t] for t, b in m['type_coef'].items()]
    rows += [[version, sort, t, 'Flat model', '', b, 'vs Model A' if t != 'MODEL A' else 'base model', t] for t, b in m['model_coef'].items()]
    rows += [[version, sort, c, LOC_INFO[c][0], '', b, LOC_INFO[c][1], ''] for c, b in m['loc_coef'].items()]
    rows += [[version, sort, c, DRV_INFO[c][0], '', m['coef'][c], DRV_INFO[c][3], DRV_INFO[c][1]] for c in cols]
    return rows
cols = M['cols']; assert cols == RP['cols'] == ['income_k', 'avl4_k', 'sold4_k', 'tight36'], cols
rows = coef_rows(f'Page model (all sales to {Y0})', 0, M, cols)
for y in RP['cut_years']:
    c = RP['cuts'][str(y)]; rows += coef_rows(f'Trained to {y}', y, c, cols)
write('Coefficients.csv', ['model_version', 'version_sort', 'term', 'term_group', 'hinge_age', 'coefficient_k', 'meaning', 'category'], rows)
write('Model_Version.csv', ['model_version', 'version_sort', 'last_training_year', 'training_period', 'sales_used'],
      [[f'Page model (all sales to {Y0})', 0, Y0, M['period'], M['n']]] + [[f'Trained to {y}', y, y, RP['cuts'][str(y)]['period'], RP['cuts'][str(y)]['n']] for y in RP['cut_years']])

# ---------- 2. blocks and their typical flats (with today's price by every model) ----------
ci = {c: i for i, c in enumerate(LC['block_cols'])}
blocks = [[r[ci['b']] + ' ' + r[ci['s']], r[ci['b']], r[ci['s']], r[ci['t']], r[ci['la']], r[ci['lo']], r[ci['cbd']], r[ci['mall']], r[ci['sch']], r[ci['s1']], r[ci['ax']], r[ci['n']], r[ci['mall_name']], r[ci['sch_name']]] for r in LC['blocks']]
write('Blocks.csv', ['block_key', 'block', 'street', 'town', 'latitude', 'longitude', 'dist_to_cbd_km', 'dist_to_mall_km', 'dist_to_school_km', 'school_within_1km', 'demolished', 'resales_since_2001', 'nearest_mall', 'nearest_school'], blocks)
T = TR['today']; tc = T['cols']; models = tc[4:]
typ, today = [], []
for key, d in T['blocks'].items():
    for ft, r in d.items():
        typ.append([key, ft, key + '|' + ft, r[0], r[1], r[2], r[3]])
        today += [[key + '|' + ft, key, ft, TR['labels'].get(mname, mname), i, r[4 + i]] for i, mname in enumerate(models)]
write('Block_Typical_Flat.csv', ['block_key', 'flat_type', 'block_type_key', 'floor_area_sqm', f'age_in_{T["month"][:4]}', 'storey', 'flat_model'], typ)
write('Today_Price_By_Model.csv', ['block_type_key', 'block_key', 'flat_type', 'model', 'model_sort', 'price_k_today'], today)
write('Flat_Type.csv', ['flat_type'], [[t] for t in LC['flat_types']])
write('Flat_Model.csv', ['flat_model'], [[t] for t in LC['flat_models']])

# ---------- 3. MRT stations (the DAX measures compute each block's distances from these) and settings ----------
def hav(a1, o1, a2, o2):
    r = math.pi / 180; x = math.sin((a2 - a1) * r / 2) ** 2 + math.cos(a1 * r) * math.cos(a2 * r) * math.sin((o2 - o1) * r / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(x))
ST, cap = LC['stations'], LC['cap_km']
write('MRT_Stations.csv', ['station', 'line', 'latitude', 'longitude', 'announced_year', 'opened_year'], ST)
write('Settings.csv', ['setting', 'value'], [['mrt_cap_km', cap], ['latest_sale_year', Y0], ['policy_window_years', LC['policy']['window_years']], ['today_prices_month', T['month']]])

# ---------- 4. drivers by data year (published figures only; the measures project later years) ----------
S_ = {k: dict(map(tuple, D['series'][k]['values'])) for k in ('income', 'avl', 'sold')}
yrs = sorted(set().union(*[set(v) for v in S_.values()]))
write('Drivers.csv', ['data_year', 'income', 'rfs_bto', 'hdb_sold'], [[y] + [S_[k].get(y, '') for k in ('income', 'avl', 'sold')] for y in yrs])

# ---------- 5. policy rounds, and every sale month each round counts in ----------
def decM(y, k):   # 1st of month k (0-11) of year y as a decimal year, as on the page
    import datetime as dt
    return y + (dt.date(y, k + 1, 1) - dt.date(y, 1, 1)).days / 365.25
EVD = {e['id']: e for e in D['events']}
import pandas as pd
pol = pd.read_csv(REPO / 'policy_events.csv')
rounds = {r[2]: r for r in LC['policy']['rounds']}
write('Policy_Rounds.csv', ['event_id', 'announce_date', 'direction', 'intensity', 'points', 'segment', 'instruments', 'group', 'description', 'decimal_date'],
      [[p.event_id, p.announce_date, p.direction, p.intensity, p.direction * p.intensity, p.segment, p.instruments, EVD.get(p.event_id, {}).get('group', ''), p.description, rounds[p.event_id][0]] for p in pol.sort_values('announce_date').itertuples()])
W = LC['policy']['window_years']; pm = []
for rid, r in rounds.items():
    dd = r[0]
    for S in range(1990, Y0 + 15):
        for k in range(12):
            if dd < decM(S, k) and dd >= decM(S - W, k):
                pm.append([rid, f'{S}-{k+1:02d}-01', S, r[1]])
write('Policy_Round_Months.csv', ['event_id', 'sale_month', 'sale_year', 'points'], pm)

# ---------- 6. what-if choices (the page's policy and event selectors) ----------
def months_in(d, S):
    return sum(1 for k in range(12) if d < decM(S, k) and d >= decM(S - W, k))
study = D['study']
def fill(xs):
    out = list(xs)
    for k in range(3):
        if out[k] is None: out[k] = out[k - 1] if k else None
    return out
POLS = [e for e in D['events'] if e['type'] == 'policy']; EVTS = [e for e in D['events'] if e['type'] == 'event']
wp = [['(none)', 0, 'None', 0, 0, 0, 0, 0]]
for g in dict.fromkeys(e['group'] for e in POLS):
    if g.startswith('Low relevance'): continue
    ids = [e['id'] for e in POLS if e['group'] == g and e['id'] in rounds and study.get(e['id']) and study[e['id']]['extra'][0] is not None]
    if not ids: continue
    w = sum(rounds[i][1] for i in ids) / len(ids); frac = decM(2000, 6) - 2000   # a group choice counts as announced on 1 July
    wp.append([f'Average: {g} ({len(ids)} rounds)', len(wp), 'Group average', round(w, 6)] + [months_in(2000 + frac, 2000 + j) for j in range(4)])
for e in POLS:
    if e['id'] not in rounds or not study.get(e['id']) or study[e['id']]['extra'][0] is None: continue
    frac = rounds[e['id']][0] - math.floor(rounds[e['id']][0])
    wp.append([f"Like {e['label']} ({e['id']}): {e['detail'][:70]}", len(wp), 'One past round', rounds[e['id']][1]] + [months_in(2000 + frac, 2000 + j) for j in range(4)])
write('WhatIf_Policy.csv', ['policy_choice', 'choice_sort', 'kind', 'points', 'months_in_year_0', 'months_in_year_1', 'months_in_year_2', 'months_in_year_3'], wp)
we = [['(none)', 0, 'None', '', 0, 0, 0]]
for g in dict.fromkeys(e['group'] for e in EVTS):
    if g.startswith('Low relevance'): continue
    rs = [study[e['id']] for e in EVTS if e['group'] == g and study.get(e['id'])]
    if not rs: continue
    ex = [None if not [r['extra'][k] for r in rs if r['extra'][k] is not None] else sum(r['extra'][k] for r in rs if r['extra'][k] is not None) / len([r for r in rs if r['extra'][k] is not None]) for k in range(3)]
    ex = fill(ex)
    if ex[0] is None: continue
    we.append([f'Average: {g} ({len(rs)})', len(we), 'Group average', g] + [round(x, 4) for x in ex])
for e in EVTS:
    r = study.get(e['id'])
    if not r or r['extra'][0] is None: continue
    we.append([f"Like {e['label']} ({e['id']}): {e['detail'][:60]}", len(we), 'One past event' + (' [low relevance]' if e['group'].startswith('Low relevance') else ''), e['group']] + fill(r['extra']))
write('WhatIf_Event.csv', ['event_choice', 'choice_sort', 'kind', 'group', 'extra_pct_year_1', 'extra_pct_year_2', 'extra_pct_year_3'], we)
write('Event_Study.csv', ['id', 'type', 'month', 'label', 'group', 'detail', 'extra_pct_year_1', 'extra_pct_year_2', 'extra_pct_year_3'],
      [[e['id'], e['type'], e['month'] + '-01', e['label'], e['group'], e['detail']] + (study.get(e['id'], {}).get('extra') or [None] * 3) for e in D['events']])

# ---------- 7. charts: price index, back-test by year, replay results ----------
write('Price_Index.csv', ['month', 'pct_vs_latest_12_months'], [[f'{(c - 1) // 12}-{(c - 1) % 12 + 1:02d}-01', round((math.exp(v) - 1) * 100, 3)] for c, v in D['index']])
write('Backtest_By_Year.csv', ['test_year', 'mean_price_k', 'mae_k', 'rmse_k', 'bias_k'], M['backtest']['years'])
rr = []
for y in RP['cut_years']:
    nx = RP['cuts'][str(y)]['next']
    rr += [[f'Trained to {y}', y, a, b, c] for a, b, c in nx['by_year']]
write('Replay_Next5_By_Year.csv', ['model_version', 'last_training_year', 'test_year', 'mae_k', 'bias_k'], rr)
write('Replay_Summary.csv', ['model_version', 'last_training_year', 'next_years', 'mae_k', 'bias_k'],
      [[f'Trained to {y}', y, RP['cuts'][str(y)]['next']['years'], RP['cuts'][str(y)]['next']['mae'], RP['cuts'][str(y)]['next']['bias']] for y in RP['cut_years']])
json.dump({'Y0': Y0, 'base_town': BASE_TOWN, 'last_known': {k: max(v) for k, v in S_.items()}}, open(OUT / '_meta.json', 'w'))
