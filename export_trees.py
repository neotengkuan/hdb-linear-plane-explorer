# Export the lesson 3.4 tree-model results (hdb_trees.js) and the hybrid tuning as Power BI tables.
import json, csv
s = open('hdb_trees.js').read(); T = json.loads(s[s.index('{'):s.rindex('}') + 1])
L = T['labels']; O = T['order']
short = {'linear_F': 'Plane S', 'random_forest': 'Random forest', 'gradient_boosting': 'Gradient boosting', 'xgboost': 'XGBoost',
         'lightgbm': 'LightGBM', 'hybrid_F_lightgbm': 'Hybrid $', 'hybrid_ratio': 'Hybrid %'}
with open('Tree_Results.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['model', 'model_label', 'model_sort', 'test_kind', 'test_description', 'train_mae_k', 'train_r2', 'test_mae_k', 'test_rmse_k', 'test_mape_pct', 'test_bias_k', 'test_r2', 'trees', 'train_rows_note'])
    for kind, blk, desc in (('Forecast', T['forecast'], 'trained 2001-2019, tested on 2020-2026 (the future)'), ('Valuation', T['valuation'], T['valuation']['desc'] + ' (years already seen)')):
        for i, m in enumerate(O):
            r = blk['res'][m]; tr, te = r['train'], r['test']
            w.writerow([short[m], L[m], i, kind, desc, tr['mae'], tr['r2'], te['mae'], te['rmse'], te['mape'], te['bias'], te['r2'], r.get('trees', ''), 'random 150,000 sales' if m == 'random_forest' else 'all training sales'])
with open('Tree_By_Year.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['model', 'model_sort', 'test_kind', 'year', 'mae_k'])
    for kind, blk in (('Forecast', T['forecast']), ('Valuation', T['valuation'])):
        for i, m in enumerate(O):
            for y, v in blk['res'][m]['years'].items(): w.writerow([short[m], i, kind, int(y), v])
I = T['importance']
with open('Tree_Importance.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['model', 'feature', 'importance_pct'])
    for k, v in I.items():
        if k == 'features': continue
        for feat, x in zip(I['features'], v): w.writerow([short.get(k, k), feat, x])
A = T['age']
with open('Tree_Age_Curve.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['model', 'age', 'price_change_k_vs_new'])
    for m, c in A['curves'].items():
        for a, v in zip(A['ages'], c): w.writerow([short.get(m, m), a, v])
# hybrid tuning: hdb_hybrid_cv.py --grid, validation MAE by year (README, "Tuning the hybrid's LightGBM settings")
H = [('127 leaves per tree (chosen)', [32.3, 52.1, 37.6, 29.3, 41.6], 38.6), ('Slow: learning rate 0.02, up to 8,000 trees', [31.4, 52.4, 38.8, 30.0, 41.4], 38.8),
     ('Default: 63 leaves, rate 0.05, 40 sales per leaf', [31.5, 52.6, 39.0, 30.3, 41.6], 39.0), ('31 leaves per tree', [30.3, 52.6, 40.6, 31.4, 41.9], 39.4),
     ('At least 400 sales per leaf', [30.8, 54.1, 40.7, 30.9, 41.6], 39.6), ('Hybrid % (default settings)', [31.1, 52.8, 40.9, 32.1, 40.7], 39.5),
     ('Plane S', [42.9, 55.2, 51.4, 49.9, 62.8], 52.4)]
with open('Hybrid_Tuning.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['setting', 'cv_2015', 'cv_2016', 'cv_2017', 'cv_2018', 'cv_2019', 'cv_mean_k', 'sort', 'is_chosen'])
    for i, (n, ys, m) in enumerate(H): w.writerow([n] + ys + [m, i, 1 if i == 0 else 0])
