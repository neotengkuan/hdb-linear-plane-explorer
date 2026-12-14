"""Adopt MOE's land-boundary rule for the popular-school columns from October 2021, in every script that builds them:
hdb_location_model.py, hdb_tree_models.py, hdb_hybrid_cv.py and hdb_explain_models.py (hdb_replay_models.py and the test
scripts run hdb_location_model.py, so they follow).

Since the 2022 Primary 1 Registration Exercise (announced 9 September 2021) MOE measures the 1 km rule from the school's
LAND BOUNDARY to the block's OUTLINE. hdb_school_boundary.py found both by POINT-IN-POLYGON (the land parcel that contains
the school's point, the building outline that contains the block's point) and saved, for every block, the nearest popular
school by boundary and that distance: hdb_data/block_school_boundary.csv.

The block inserted (after the dated malls-and-schools block) changes, for sales from October 2021 (the month after the
announcement):
  dist_to_nearest_high_demand_primary_school_km    boundary-to-outline distance to the nearest popular school
  within_1km_high_demand_primary_school_flag       that distance <= 1 km
Sales before October 2021 keep the dated school-point values. Angsana Primary moved to its new site in June 2022: blocks
whose nearest school by boundary is Angsana keep the point values until then. Today's block values (the page, the Power BI
Blocks table, the "today" prices) use the boundary rule, since it is in force today.
Tested in hdb_boundary_test.py: it ties the point rule on validation 2023 (54.51 vs 54.51); adopted because it is the rule
MOE actually applies, not because it forecast better.
If block_school_boundary.csv is missing, the script prints a warning and keeps the point values (as before).

Run in the repo folder, after apply_dated_locations.py (safe to run again: a file already done is skipped); each changed
file is first copied to <name>.bak2.
    python apply_boundary_rule.py
"""
from pathlib import Path

MARK = "# ---------------------------------------------------------------- MOE's land-boundary rule for popular schools, from October 2021"
ANCHOR = ("          + \" missing - using today's malls and schools for every sale\")\n")

BLOCK = MARK + '''
# From October 2021 the 1 km is measured from the school's land boundary to the block's outline (found by point-in-polygon
# in hdb_school_boundary.py). Earlier sales keep the dated school-point values; Angsana keeps them until its move (Jun 2022).
BND_FILE, BND_FROM = OUT / "block_school_boundary.csv", pd.Timestamp("2021-10-01")
_SCH, _FLAG = "dist_to_nearest_high_demand_primary_school_km", "within_1km_high_demand_primary_school_flag"
if BND_FILE.exists():
    _nz = lambda s: s.astype(str).str.upper().str.strip().str.replace(r"\\s+", " ", regex=True)
    _bd = pd.read_csv(BND_FILE, usecols=["block", "street_name", "nearest_school_by_boundary", "boundary_m"])
    _bd["block"], _bd["street_name"] = _nz(_bd["block"]), _nz(_bd["street_name"])
    _bb = blk[["block", "street_name"]].merge(_bd.drop_duplicates(["block", "street_name"]), on=["block", "street_name"], how="left")
    _bkm = (_bb["boundary_m"] / 1000.0).values                    # one value per row of blk (bid = row of blk)
    _bang = _bb["nearest_school_by_boundary"].astype(str).str.upper().str.contains("ANGSANA").values
    _bid = pd.to_numeric(hdb["bid"], errors="coerce").values
    _has = ~np.isnan(_bid)
    _i = np.where(_has, _bid, 0).astype(int)
    _km = np.where(_has, _bkm[_i], np.nan)
    _dt = hdb["date"].values
    _use = _has & ~np.isnan(_km) & (_dt >= np.datetime64(BND_FROM)) & ~(_bang[_i] & (_dt < np.datetime64("2022-06-01")))
    _was = hdb[_FLAG].fillna(0).values.copy()
    hdb[_SCH] = np.where(_use, _km, hdb[_SCH].values)
    hdb[_FLAG] = np.where(_use, (_km <= 1.0).astype(float), hdb[_FLAG].values)
    _after = _dt >= np.datetime64(BND_FROM)
    print(f"\\nBoundary rule from {BND_FROM:%b %Y}: boundary distance for {_use[_after].mean():.1%} of the {int(_after.sum()):,} sales since then; "
          f"1 km flag switched on for {int((_use & (_was == 0) & (hdb[_FLAG].values == 1)).sum()):,}, off for {int((_use & (_was == 1) & (hdb[_FLAG].values == 0)).sum()):,}")
    _t = ~np.isnan(_bkm)                                          # today's block values: the rule in force today
    blk.loc[_t, _SCH] = _bkm[_t]
    blk.loc[_t, _FLAG] = (_bkm[_t] <= 1.0).astype(float)
    if "nearest_high_demand_primary_school" in blk.columns:
        blk.loc[_t, "nearest_high_demand_primary_school"] = _bb["nearest_school_by_boundary"].values[_t]
    print(f"Today's block values by boundary for {_t.mean():.1%} of blocks")
else:
    print(f"\\nBoundary rule: {BND_FILE} missing - the school point is used for every sale")

'''

done = []
for name in ("hdb_location_model.py", "hdb_tree_models.py", "hdb_hybrid_cv.py", "hdb_explain_models.py"):
    f = Path(name)
    if not f.exists():
        print(f"{name}: not in this folder, skipped")
        continue
    src = f.read_text()
    if MARK in src:
        print(f"{name}: boundary rule already in, skipped")
        continue
    if src.count(ANCHOR) != 1:
        print(f"{name}: end of the dated malls-and-schools block not found, NOT changed (run apply_dated_locations.py first, or send me the file)")
        continue
    Path(name + ".bak2").write_text(src)
    f.write_text(src.replace(ANCHOR, ANCHOR + "\n" + BLOCK, 1))
    done.append(name)
    print(f"{name}: boundary-rule block added (original kept as {name}.bak2)")
if done:
    print("Now rerun the pipeline (see the commands I sent): location model, trees, hybrid, explain, replay, then the Power BI exports.")
