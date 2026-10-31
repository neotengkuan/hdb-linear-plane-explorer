"""Download the two map files hdb_school_boundary.py needs, straight from data.gov.sg, into hdb_data/:
    URA  Master Plan 2019 Land Use layer   -> hdb_data/MasterPlan2019LandUselayer.geojson   (about 166 MB)
    HDB  HDB Existing Building             -> hdb_data/HDBExistingBuilding.geojson          (about 54 MB)

    python get_school_maps.py

Uses data.gov.sg's public download API (ask for the file, wait until it is ready, then download it). If this does not
work, download the two datasets in the browser instead (search their names on data.gov.sg) and copy them into hdb_data/.
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

FILES = {"d_90d86daa5bfaa371668b84fa5f01424f": "MasterPlan2019LandUselayer.geojson",
         "d_16b157c52ed637edd6ba1232e026258d": "HDBExistingBuilding.geojson"}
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
            print(f"  data.gov.sg says too many requests; waiting {[20, 40, 60, 90, 120, 0][[0, 20, 40, 60, 90, 120].index(wait)]} s ...")
    raise SystemExit("data.gov.sg kept refusing (too many requests); try again in a few minutes, or download in the browser.")


for ds, name in FILES.items():
    dest = OUT / name
    if dest.exists() and dest.stat().st_size > 1_000_000:
        print(f"{dest} already there ({dest.stat().st_size / 1e6:.0f} MB)")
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
        time.sleep(15)
    if not url:
        raise SystemExit(f"data.gov.sg did not give a download link for {name}; download it in the browser instead.")
    print(f"  downloading to {dest} ...")
    urllib.request.urlretrieve(url, dest)
    print(f"  done: {dest.stat().st_size / 1e6:.0f} MB")
print("Both files are in hdb_data/. Now run hdb_school_boundary.py.")
