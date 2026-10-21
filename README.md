# HDB Linear Plane Explorer

Interactive pages showing what linear regression's β (intercept) and ω (coefficients) mean, using real HDB resale prices from data.gov.sg (987,450 sales, Jan 1990 – Oct 2026).

## Open the pages
- **[Linear Plane Explorer](https://neotengkuan.github.io/hdb-linear-plane-explorer/linear-plane-explorer.html)**: maths mode, the HDB plane for each year, and the full 4-feature model
- **[HDB 3D Planes](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-3d-planes.html)**: five input pairs, a plane per town, real sales as dots
- **[HDB Future Price](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-future-price.html)**: price a hypothetical flat up to 10 years ahead with one driver (income, private PPI, real GDP per person, or income + interest rate), with back-test MAE, RMSE and MAPE for each

## Data (all from data.gov.sg)
- HDB resale flat prices, 5 datasets, Jan 1990 – Oct 2026
- Median monthly household employment income incl. employer CPF (SingStat), 2000–2025
- URA private residential property price index, quarterly, 1975–2026
- Per capita GDP in chained 2015 dollars (SingStat), 1960–2025
- Singapore Overnight Rate Average, SORA (MAS), monthly, 2005–2026

## Files
- `hdb_resale_1990_2026.py`: downloads all 5 resale datasets and fits the plane for each year
- `hdb_pairs.py`: fits the 5 input-pair planes and writes `hdb_pairs.js` for the 3D page
- `hdb_drivers_model.py`: downloads the 4 driver tables, fits and back-tests each model (trained before 2020, tested on 2020–2026), writes `hdb_drivers.js` for the future-price page

Downloaded data is kept out of the repo (`hdb_data/` is in `.gitignore`); run the scripts in order to rebuild it.
