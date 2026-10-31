# Export the model-selection results (driver back-test, candidates' cross-validation, sealed test) as Power BI tables.
import json, csv
def load(f):
    s = open(f).read(); return json.loads(s[s.index('{'):s.rindex('}') + 1])
D = load('hdb_drivers.js')
# stage 1: drivers, simple plane (no location), trained 2001-2019, tested 2020-2026
rows = []
for k, v in D['models'].items():
    b = v['backtest']
    rows.append([k, v['label'], b['train'], b['test'], b['train_mae'], b['mae'], b['rmse'], b['mape'], b['r2'], b['bias']])
rows.sort(key=lambda r: r[5])
with open('Driver_Backtest.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['driver_key', 'drivers', 'trained_on', 'tested_on', 'train_mae_k', 'test_mae_k', 'test_rmse_k', 'test_mape_pct', 'test_r2', 'test_bias_k', 'rank'])
    for r, x in enumerate(rows, 1): w.writerow(x + [r])
# stage 2: location-model candidates, time-series CV 2015-2019 (from the run of 24 Oct, commit c724874), sealed test where scored
C = [('S', 'H + flats sold lag 4 + policy stance', [42.9, 55.2, 51.4, 49.9, 62.8], 52.4, 75.2, 107.4, 12.1, -50.1, 'Chosen: lowest validation MAE (page model)'),
     ('V', 'S, stance as counts by policy type', [45.2, 45.2, 45.3, 49.6, 57.0], 48.5, 86.1, 118.5, 13.7, -70.4, 'Not allowed: BSD/tax had only 1 round before 2020 (min 3 rounds, rule added after this run)'),
     ('T', 'O + policy stance (official data only)', [45.8, 59.5, 57.0, 49.7, 55.1], 53.4, 78.0, 111.3, 12.3, -57.7, 'Fallback: official data only; S had to beat it by $0.5k'),
     ('U', 'S, stance as cooling and easing counts', [43.2, 63.1, 55.7, 49.3, 65.6], 55.4, 77.5, 109.6, 12.5, -53.7, 'Loses to S: the 1-3 intensities carry information'),
     ('R', 'H + policy stance', [47.0, 60.3, 54.1, 59.7, 78.2], 59.9, None, None, None, None, ''),
     ('P', 'H + flats sold lag 4', [70.7, 71.4, 71.0, 51.2, 72.1], 67.3, None, None, None, None, ''),
     ('O', 'HDB flats sold lag 4 (official)', [89.5, 84.1, 76.5, 54.4, 60.2], 72.9, 79.5, 112.3, 12.6, -59.8, 'First-round winner before P-S were added'),
     ('J', 'Flats completed lag 4', [95.1, 93.9, 79.6, 62.9, 69.4], 80.2, None, None, None, None, ''),
     ('Q', 'Average of H and O', [87.9, 79.9, 76.8, 73.2, 92.7], 82.1, None, None, None, None, ''),
     ('F', 'BTO lag 4 + lease-decay curve', [81.8, 66.5, 70.9, 98.2, 141.7], 91.8, None, None, None, None, ''),
     ('D', 'Location + MRT, straight-line age', [82.2, 67.1, 71.9, 99.1, 145.7], 93.2, None, None, None, None, ''),
     ('H', 'G + RFS lag 4 column (previous page model)', [86.4, 75.8, 77.1, 98.9, 133.3], 94.3, 66.9, 95.1, 11.7, -14.3, 'Previous page model; chosen by looking at the test years'),
     ('G', 'RFS lag 4 + BTO lag 4', [105.3, 96.7, 86.3, 89.6, 94.8], 94.5, None, None, None, None, ''),
     ('I', 'Flats completed lag 1', [113.2, 103.2, 89.5, 79.4, 102.9], 97.6, None, None, None, None, '')]
with open('Model_Selection.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['model', 'description', 'cv_2015', 'cv_2016', 'cv_2017', 'cv_2018', 'cv_2019', 'cv_mean_k', 'sealed_test_mae_k', 'sealed_test_rmse_k', 'sealed_test_mape_pct', 'sealed_test_bias_k', 'note', 'cv_rank', 'is_chosen'])
    for r, (m, d, ys, mean, t, rm, mp, b, n) in enumerate(sorted(C, key=lambda c: c[3]), 1):
        w.writerow([m, d] + ys + [mean, t, rm, mp, b, n, r, 1 if m == 'S' else 0])
with open('Model_Selection_By_Year.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['model', 'description', 'validation_year', 'mae_k'])
    for m, d, ys, *_ in C:
        for y, v in zip(range(2015, 2020), ys): w.writerow([m, d, y, v])
