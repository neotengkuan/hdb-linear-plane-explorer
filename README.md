# HDB Linear Plane Explorer

Interactive pages showing what linear regression's β (intercept) and ω (coefficients) mean, using real HDB resale prices from data.gov.sg (987,450 sales, Jan 1990 – Oct 2026).

## Open the pages
- **[Linear Plane Explorer](https://neotengkuan.github.io/hdb-linear-plane-explorer/linear-plane-explorer.html)**: maths mode, the HDB plane for each year, and the full 4-feature model
- **[HDB 3D Planes](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-3d-planes.html)**: five input pairs, a plane per town, real sales as dots

## Files
- `hdb_resale_1990_2026.py`: downloads all 5 resale datasets from data.gov.sg and fits the plane for each year
- `hdb_pairs.py`: fits the 5 input-pair planes and writes `hdb_pairs.js` for the 3D page
