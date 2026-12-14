"""Download the boundary maps the HDB map page needs, straight from data.gov.sg, into hdb_data/:
    URA  Master Plan 2019 Planning Area Boundary (No Sea)  -> hdb_data/MP2019_PlanningArea.geojson
    URA  Master Plan 2019 Region Boundary (No Sea)         -> hdb_data/MP2019_Region.geojson
    ELD  Electoral Boundary 2006, 2011, 2015, 2020, 2025   -> hdb_data/ElectoralBoundary<year>.geojson

    python get_map_layers.py

Same method as get_school_maps.py (ask for the file, wait until it is ready, then download it). If this does not work,
download the datasets in the browser instead (search their names on data.gov.sg), save them under the names above
in hdb_data/, and run build_hdb_map.py.
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

FILES = {"d_4765db0e87b9c86336792efe8a1f7a66": "MP2019_PlanningArea.geojson",
         "d_bf4d24df9129d5a8ff8cf82e20959ee0": "MP2019_Region.geojson",
         "d_7fb48bf0b7b7c8deeccfb2b40d120e08": "ElectoralBoundary2006.geojson",
         "d_305b03ed3c477aba648eeddaea2d4279": "ElectoralBoundary2011.geojson",
         "d_1dea85025d48bc75ed566eb2696b7e0f": "ElectoralBoundary2015.geojson",
         "d_6077aa5ab73d447b32f451ea224221b6": "ElectoralBoundary2020.geojson",
         "d_7ddf956dfc1c59080bf95bba1c58a5d2": "ElectoralBoundary2025.geojson"}
API = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/{}"
OUT = Path("hdb_data")
OUT.mkdir(exist_ok=True)


def get_json(url):
    for wait in (0, 20, 40, 60, 90, 120):                # data.gov.sg limits requests: on "429 Too Many Requests", wait and retry
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            print("  data.gov.sg says too many requests; waiting and trying again ...")
    raise SystemExit("data.gov.sg kept refusing (too many requests); try again in a few minutes, or download in the browser.")


for ds, name in FILES.items():
    dest = OUT / name
    if dest.exists() and dest.stat().st_size > 10_000:
        print(f"{dest} already there ({dest.stat().st_size / 1e6:.1f} MB)")
        continue
    print(f"Asking data.gov.sg for {name} ...")
    try:
        get_json(API.format(ds, "initiate-download"))
    except Exception as e:
        print(f"  (initiate-download: {e}; trying to poll anyway)")
    url = None
    for _ in range(30):                                  # up to about 2.5 minutes
        r = get_json(API.format(ds, "poll-download"))
        url = (r.get("data") or {}).get("url")
        if url:
            break
        time.sleep(5)
    if not url:
        raise SystemExit(f"data.gov.sg did not give a download link for {name}; download it in the browser instead.")
    print(f"  downloading to {dest} ...")
    urllib.request.urlretrieve(url, dest)
    print(f"  done: {dest.stat().st_size / 1e6:.1f} MB")
print("All the maps are in hdb_data/. Now run: python build_hdb_map.py")
