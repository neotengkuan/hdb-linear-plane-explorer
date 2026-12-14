"""Cap the popular-school distance at 2 km in every script that builds the school columns:
hdb_location_model.py, hdb_tree_models.py, hdb_hybrid_cv.py and hdb_explain_models.py (hdb_replay_models.py and the test
scripts run hdb_location_model.py, so they follow).

Why: MOE's ballot bands stop at 2 km (within 1 km, 1-2 km, beyond 2 km), so a popular school further away gives no
priority. Uncapped, the leftover per-km slope (+$9k per km) kept adding value to blocks far from every popular school
(5 km: +$45k). Capped, the distance counts only up to 2 km, like the MRT cap at 3 km. No new column: the Power BI
measures stay the same, only the numbers change after the rerun.

Run AFTER apply_boundary_rule.py (the cap goes right after its block, so it caps the boundary distance from October 2021
and the school-point distance before it). Safe to run again: a file already done is skipped. Each changed file is first
copied to <name>.bak3.
    python apply_school_cap.py
"""
from pathlib import Path

MARK = "# ---------------------------------------------------------------- popular-school distance capped at 2 km"
AFTER = "Boundary rule: {BND_FILE} missing - the school point is used for every sale"

BLOCK = MARK + '''
# MOE's ballot bands stop at 2 km (within 1 km, 1-2 km, beyond 2 km): beyond 2 km a popular school gives no priority, so
# the distance stops counting there, like the MRT cap. Uncapped, the leftover per-km slope kept adding value far away.
SCH_CAP_KM = 2.0
_SCHC = "dist_to_nearest_high_demand_primary_school_km"
print(f"\\nPopular-school distance capped at {SCH_CAP_KM:g} km: {(hdb[_SCHC] > SCH_CAP_KM).mean():.1%} of sales, "
      f"{(blk[_SCHC] > SCH_CAP_KM).mean():.1%} of blocks were further")
hdb[_SCHC] = np.minimum(hdb[_SCHC], SCH_CAP_KM)
blk[_SCHC] = np.minimum(blk[_SCHC], SCH_CAP_KM)
'''

done = []
for name in ("hdb_location_model.py", "hdb_tree_models.py", "hdb_hybrid_cv.py", "hdb_explain_models.py"):
    f = Path(name)
    if not f.exists():
        print(f"{name}: not in this folder, skipped")
        continue
    lines = f.read_text().split("\n")
    if any(MARK in l for l in lines):
        print(f"{name}: cap already in, skipped")
        continue
    hits = [i for i, l in enumerate(lines) if AFTER in l]
    if len(hits) != 1:
        print(f"{name}: boundary-rule block not found, NOT changed (run apply_boundary_rule.py first)")
        continue
    Path(name + ".bak3").write_text("\n".join(lines))
    i = hits[0] + 1
    lines[i:i] = [""] + BLOCK.rstrip("\n").split("\n")
    f.write_text("\n".join(lines))
    done.append(name)
    print(f"{name}: 2 km cap added (original kept as {name}.bak3)")
if done:
    print("Next: python hdb_school_band_test.py (prints only), then rerun the pipeline.")
