"""Blocks with NO popular school within 2.5 km by land boundary must count as "beyond 2 km", not fall back to the point.

hdb_school_boundary.py measures every popular school within 2.5 km of a block's outline; a block with none in reach gets a
blank boundary_m (143 blocks, Marsiling / Woodlands). The boundary block then kept the school POINT for those sales.
This fix gives them 2.5 km by boundary instead (beyond the 2 km cap, so capped to 2 km, flag 0): the boundary rule applies
to every block in block_school_boundary.csv from October 2021. Blocks not in that file at all (blocks added to the lookup
later) still keep the point, as there is nothing to measure them with.

Changes the boundary block in hdb_location_model.py, hdb_tree_models.py, hdb_hybrid_cv.py and hdb_explain_models.py
(each first copied to <name>.bak4). Safe to run again.
    python fix_boundary_far.py
"""
from pathlib import Path

OLD_MERGE = 'on=["block", "street_name"], how="left")'
NEW_MERGE = 'on=["block", "street_name"], how="left", indicator=True)'
OLD_KM = '    _bkm = (_bb["boundary_m"] / 1000.0).values                    # one value per row of blk (bid = row of blk)'
NEW_KM = OLD_KM + '\n    _bkm = np.where(_bb["_merge"].eq("both").values & np.isnan(_bkm), 2.5, _bkm)   # in the file, no popular school within 2.5 km'

for name in ("hdb_location_model.py", "hdb_tree_models.py", "hdb_hybrid_cv.py", "hdb_explain_models.py"):
    f = Path(name)
    if not f.exists():
        print(f"{name}: not in this folder, skipped"); continue
    s = f.read_text()
    if NEW_KM in s:
        print(f"{name}: already fixed, skipped"); continue
    i = s.find("    _bb = blk[")
    if i < 0 or OLD_KM not in s:
        print(f"{name}: boundary block not found, NOT changed (run apply_boundary_rule.py first)"); continue
    j = s.find("\n", i)
    line = s[i:j]
    if OLD_MERGE not in line:
        print(f"{name}: merge line not as expected, NOT changed (send me the file)"); continue
    Path(name + ".bak4").write_text(s)
    s = s[:i] + line.replace(OLD_MERGE, NEW_MERGE) + s[j:]
    s = s.replace(OLD_KM, NEW_KM, 1)
    f.write_text(s)
    print(f"{name}: blocks with no popular school within 2.5 km now count as beyond 2 km (original kept as {name}.bak4)")
