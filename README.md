# HDB Linear Plane Explorer

Interactive pages that explain linear regression — what the intercept (β) and the coefficients (ω) mean — using real HDB resale prices from data.gov.sg: **987,450 sales, Jan 1990 – Oct 2026**. The last page uses the same method to price a hypothetical flat up to 10 years ahead, with outside economic drivers, government policy rounds and global events.

## Open the pages
| Page | What it shows |
|---|---|
| **[Linear Plane Explorer](https://neotengkuan.github.io/hdb-linear-plane-explorer/linear-plane-explorer.html)** | A two-input plane `y = β + ω₁x₁ + ω₂x₂` in 3D. Maths mode with sliders; HDB mode with the plane fitted for every year 1990–2026; and the full model (floor area, flat age, storey, town) with a town comparison |
| **[HDB 3D Planes](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-3d-planes.html)** | Five pairs of inputs, each its own fitted plane, with real sales as dots and a separate plane for every town |
| **[HDB Future Price](https://neotengkuan.github.io/hdb-linear-plane-explorer/hdb-future-price.html)** | Price a hypothetical flat in a future year. Pick one of 8 drivers (income, private PPI, GDP, interest rate, BTO supply, private pipeline), a policy change and a global event; see the back-test error for each driver |

## 1. Linear Plane Explorer
- **Plane for 2023 – Oct 2026** (99,729 sales): `price = $236.4k + $5.27k × floor area (m²) − $4.42k × flat age (years)`, R² = 0.533.
- **One plane for all years 1990–2026**: the age coefficient turns *positive* (+$4.40k), R² = 0.325. Older flats were mostly sold in later, pricier years, so age picks up the price rise over time — an example of omitted-variable bias.
- **Full model** (floor area, flat age, storey, town; 2023 – Oct 2026): R² = 0.823. Floor area +$6.12k per m², age −$6.03k per year, storey +$5.97k per floor. Town effects are measured against Ang Mo Kio (e.g. Bukit Timah +$221k, Choa Chu Kang −$218k). Adding town makes the age penalty larger, because older flats sit more often in pricier mature towns.

## 2. HDB 3D Planes
Fitted with scikit-learn `LinearRegression`; prices in $k.

| Inputs | Sales used | β | ω₁ | ω₂ | R² |
|---|---|---|---|---|---|
| Floor area × flat age | 2023–2026 | 236.39 | +5.271 per m² | −4.425 per year | 0.533 |
| Floor area × storey | 2023–2026 | −7.19 | +5.451 per m² | +12.532 per floor | 0.560 |
| Flat age × storey | 2023–2026 | 637.46 | −3.761 per year | +9.510 per floor | 0.209 |
| Floor area × sale year | 1990–2026 | (shown from 1990) | +3.532 per m² | +12.907 per year | 0.732 |
| Flat age × sale year | 1990–2026 | (shown from 1990) | −4.952 per year of age | +15.849 per year | 0.574 |

With sale year in the model, flat age is negative again: the positive age slope in the all-years plane was the price rise over time, not age.

## 3. HDB Future Price
### The model
`price = β + area + age + storey + town + driver (previous year's value)` — fitted on sales from 2001 (income data starts in 2000; each sale uses the previous year's figure, so the model only uses information published before the sale). Policy rounds and global events are **not** regression columns: tried as 49 one-year 0/1 windows, they made the back-test worse (overfitting), so they are measured separately with an event study (below).

### Drivers and back-test
Every model is trained on 2001–2019 only (interest rate and BTO lag 5: 2006–2019; BTO lag 4: 2005–2019) and tested on the **same 2020–2026 sales it never saw**.

| Driver | Test MAE | Test RMSE | Test MAPE | Test R² | Too high / low | For comparison: MAE with 49 policy/event 0/1 columns |
|---|---|---|---|---|---|---|
| Median household income | $77.5k | $110.5k | 13.4% | 0.677 | −$23.4k | $79.7k |
| **Private property price index (URA)** | **$76.0k** | $104.9k | 13.7% | 0.709 | −$4.1k | $79.9k |
| Real GDP per person | $83.3k | $117.7k | 14.1% | 0.633 | −$32.7k | $93.7k |
| Income + interest rate (SORA) | $155.0k | $199.6k | 24.8% | −0.054 | −$147.4k | $113.3k |
| **Income + BTO supply (lag 4)** | **$74.7k** | **$102.0k** | 13.9% | **0.725** | **+$0.4k** | $91.4k |
| Income + BTO supply (lag 5) | $106.2k | $128.1k | 22.0% | 0.566 | +$73.2k | $72.1k |
| Income + private pipeline (lag 4) | $77.4k | $108.6k | 13.9% | 0.688 | −$13.3k | $82.8k |
| Income + private pipeline (lag 5) | $79.1k | $105.7k | 15.1% | 0.704 | +$7.8k | $79.3k |

- **MAE** = average miss per sale; **RMSE** weights big misses more; **MAPE** = average miss as % of price.
- Errors grow the further ahead the model predicts (Income: $62k in 2021 → $96k in 2026).
- **Income + BTO supply (lag 4) is the best driver**: lowest test MAE and RMSE, and almost no bias (+$0.4k). Each extra 1,000 BTO units launched four years earlier — roughly when they complete — goes with **−$4.19k** on resale prices. It did best in 2021–2024, the years of the post-COVID BTO delays ($61–76k a year vs $63–82k for the private PPI).
- **BTO lag 5 and the private pipeline did not help**: lag 5 was about $73k too high on average; the private pipeline (lag 4 or 5) scored about the same as income alone.
- BTO launches start in 2001, and before about 2005 most new flats came through RFS/WIS, which the series does not count — so the BTO models train from 2005/2006.
- **Income + interest rate failed**: trained when rates were near zero, it learned "higher rate → lower price"; when SORA rose to 3.4–3.7% in 2023–24, prices kept rising, and it predicted about $147k too low.

### Government policy and global events
**Sources:** `policy_events.csv` (30 policy rounds, 1996–2026, mostly MAS-cited) and `global_events.csv` (19 global and local shocks, 1997–2025) — the dbt seeds behind the `int_policy_month` model.

Each round or event is measured on **actual resale prices** (flat mix removed with a flat-only model on all sales from 1990 — no driver), 1, 2 and 3 years later, against a baseline:
- **Policy rounds** — the trend in the 12 months before for year 1 (a round is aimed at that trend), then normal growth for years 2 and 3 (no boom or slump runs at full speed for three years).
- **Global events** — **normal growth**, the long-run average of **4.9% a year** (1990–2026).

| Group | Rounds | vs baseline after 1 yr | 2 yrs | 3 yrs |
|---|---|---|---|---|
| Loan limits & HDB rules (LTV, MSR, TDSR, tenure, stress rate, wait-out, MOP) | 9 | −4.3% | −10.0% | −11.9% |
| SSD | 5 | −3.4% | −5.8% | −10.8% |
| ABSD | 6 | −2.2% | −5.1% | −7.2% |
| BSD / tax | 2 | −1.4% | −1.0% | −3.4% |
| Easing (incl. grants) | 8 | −0.7% | −1.0% | −1.7% |
| **Crisis followed by QE** (2008 GFC, 2020 COVID) | 2 | −0.8% | +6.8% | **+12.0%** |
| **Crisis without QE** (1997 Asian crisis, 2000 dot-com, 2001 9/11, 2003 SARS) | 4 | −10.6% | −18.0% | **−21.8%** |
| Fed tightening / taper (2013, 2022) | 2 | −4.0% | −9.8% | −11.2% |
| Trade / geopolitical shock (2018, 2022, 2025) | 3 | −2.2% | −1.6% | +2.5% |
| Other financial shock (2007 subprime onset, 2015 China) | 2 | +5.6% | +2.2% | +2.7% |
| Local lockdown (2020 Circuit Breaker) | 1 | +1.8% | +6.2% | +10.6% |
| Fed easing (Sep 2024) | 1 | −0.8% | −6.8% | n/a |

Every tightening group comes out negative. Easing rounds come out close to zero: they were usually made in weak markets, and did not lift HDB prices above the baseline. Four low-relevance events (2010 euro crisis, 2011 US downgrade, 2016 Brexit, 2023 US bank stress) are shown in the table but not averaged.

On the page, choosing a policy or event "in year T" multiplies prices in T+1, T+2 and T+3 onwards by these amounts.

### Why QE matters: crises with and without quantitative easing
**What QE is.** Quantitative easing is when a central bank creates new money and uses it to buy government bonds and other assets in large amounts — used when interest rates are already near zero and cannot be cut further. It works in three steps:
1. **Long-term interest rates fall**, including mortgage rates.
2. **More money looks for returns**: investors pushed out of low-yielding bonds move into stocks, property and other markets, including Singapore.
3. **Asset prices rise first**, before wages or consumer prices.

**How US QE reaches HDB prices.** Singapore's central bank (MAS) manages the exchange rate, not interest rates, so Singapore interest rates follow US rates. When the US Federal Reserve holds rates at zero and runs QE, Singapore mortgage rates fall too. In this data, SORA averaged **2.3–3.3%** in 2005–2007, then **0.05–0.27%** in 2009–2013 and **0.20–0.45%** in 2020–2021.

| | Sep 2008 — Global Financial Crisis | Jan 2020 — COVID-19 | Jul 1997 — Asian Financial Crisis | Mar 2000 — Dot-com bust | Sep 2001 — 9/11 | Mar 2003 — SARS |
|---|---|---|---|---|---|---|
| Central bank response | Fed cut to near zero and started QE (from Nov 2008), more rounds in 2010 and 2012 | Fed cut to zero and started bond buying (Mar 2020), running until Mar 2022 | No QE | Rate cuts only, no QE | Rate cuts only, no QE | No QE (local health shock) |
| Singapore rates afterwards | SORA about 0.1% in 2010–2013 | SORA about 0.2% in 2021 | — | — | — | — |
| HDB prices 3 years later | **+31.4%** | **+26.8%** | **−20.9%** | **−15.3%** | **−0.7%** | **−2.3%** |
| vs normal growth (+15.3% over 3 years) | **+14.0%** | **+10.0%** | **−31.4%** | **−26.5%** | **−13.9%** | **−15.3%** |
| Pattern | Small dip, then a steep climb 2009–2012 | Flat during lockdown, then a steep climb 2021–2023 | Steep fall | Falling | Flat to falling | Flat to falling |
| Government response | Cooling rounds Sep 2009 – Dec 2013 (loan limits, SSD, ABSD, TDSR) | Cooling rounds Dec 2021, May 2022, Sep 2022, Apr 2023 | SSD suspended (Nov 1997) | — | Easing (Oct 2001) | — |

**With QE**, prices dipped or stalled at first, then rose well above normal once cheap money arrived — and both times the government had to cool the market repeatedly, which fits QE-driven demand. **Without QE**, a recession or health scare simply reduced demand (job worries, fewer buyers), and nothing pushed prices back up within three years.

**What this does not prove.** Two other things differed between the pairs:
- **HDB supply** — in the early 2000s HDB had surplus flats (it moved to Build-To-Order in 2001), which held resale prices down in 2001–2003; in 2020–2022, COVID halted BTO construction and delayed keys, pushing buyers to resale.
- **Population** — 2008–2012 also had fast population growth, adding demand.

With two QE examples and four without, the fair summary is: *after crises followed by QE, HDB prices rose about 12% above normal within 3 years; after crises without QE, they fell about 22% below normal; housing supply moved the same way each time, so both likely contributed.*

### Location: your block and the MRT network in the sale year
Driver **"Income + BTO lag 4 + location (your block)"** adds where the flat is. Type a block and street (e.g. `82B CIRCUIT RD`); the page fills in that block's own location and recomputes the MRT network for the sale year you pick.

| Feature | From | Effect (same town, same flat) |
|---|---|---|
| Km to the nearest MRT **already open** in the sale month | block coordinates + station opening dates | about **−$38k per km** |
| Km **closer** an announced-but-not-open station is | announcement and opening dates | about **+$34k per km**: buyers price a new station in before it opens |
| Announced station in the first / second half of its wait | midpoint between announcement and opening | first half about −$46k (announcements go to under-served, cheaper estates), second half near 0 |
| Km to the CBD, nearest mall, nearest high-demand primary school; within 1 km of one | block lookup | about −$8k / −$7.5k per km; +$6k within 1 km of a popular school |
| Flat type and flat model | resale data | dummies (base: 4 Room, Model A); rare models grouped as Other |

**Back-test (train 2001–2019, test 2020–2026, 666k sales):**

| Model | MAE | RMSE | MAPE |
|---|---|---|---|
| Income + BTO lag 4 | $74.7k | $102.0k | 13.9% |
| + flat type & model | $72.4k | $98.6k | 13.5% |
| + CBD, mall, school | $71.1k | $97.1k | 13.3% |
| **+ MRT at sale date** | **$70.5k** | **$96.2k** | **13.1%** |
| same on log price | $94.1k | $117.7k | 17.7% (overshoots: compounds income growth) |

Location sharpens which flats are worth more within a year. It does not fix the year-level misses (2020 and 2025–26), which are about market timing.

**No look-ahead.** A station counts only after its announcement date; before that, the sale knows nothing about it. Future years use the planned opening dates, so a 2031 price already includes, for example, the Cross Island Line if the block is near it.

**MRT station table (`mrt/mrt_stations_corrected.csv`, 184 stations).** Built from my own timeline (`mrt_station_phase_timeline_master_v4.csv`) and OneMap geocodes, with two kinds of fixes:
- *Opening dates.* The timeline listed many interchanges only under their newer line (Jurong East 2028, Clementi and Pasir Ris 2032, Tampines 2017, Woodlands 2020, Orchard 2022) and gave whole lines one placeholder date (Admiralty–Yew Tee shown as 1987, opened 1996; Buangkok 2006; Woodleigh 2011; most Circle Line stations 2010–11). Every NSL, EWL, Changi branch, NEL and Circle Line station now takes its own first opening date from Wikipedia's station list (`mrt/legacy_lines_wikipedia.csv`); DTL, TEL, JRL and CRL keep the timeline's dates.
- *Coordinates.* Orchard, Tampines and Punggol were geocoded to Orchard Boulevard, Tampines East and Punggol Coast; West Coast and Serangoon North to a church and a clinic; 20 more had none. All now come from each station's Wikipedia page (`mrt/station_coords_fetched.csv`, with source links).

**Blocks.** `hdb_block_lookup_from_V3F.csv` (9,748 blocks, from the geocoded master table) is joined to every sale by block + street. `fill_missing_blocks.py` adds what it lacked: 84 demolished / SERS blocks take the location of the nearest surviving block on the same street (flagged approximate, about 100 m), and 220 blocks first resold in 2024–26 are geocoded with OneMap. 6 long-demolished blocks (39 sales) stay out. Match rate: 100.0%.

### Limitations
- Mall and school distances use today's malls and schools, so older sales get some credit for malls built later.
- One driver at a time; every slope is a straight line; town effects are fixed.
- The QE group has only two examples (four without QE); the 2020 case also includes BTO construction delays.
- Policy rounds close together (e.g. Jan, Jun, Aug 2013) share the credit.
- Measured effects are associations from past data, not proof of cause. Use the back-test MAE (about ±$75k) as the uncertainty around any future price.

## Data (prices and drivers from data.gov.sg)
- HDB resale flat prices — 5 datasets, Jan 1990 – Oct 2026
- Median monthly household employment income incl. employer CPF (SingStat) — 2000–2025
- URA private residential property price index, All Residential — quarterly, 1975–2026
- Per capita GDP in chained 2015 dollars (SingStat) — 1960–2025
- Singapore Overnight Rate Average, SORA (MAS) — monthly, 2005–2026
- BTO units launched per year — added up from a project list (town, project, units, launch date), 2001–2025 (`bto-2001-2024_with_RFS_WIS_residual_2000_2004_reconstructed.xlsx`)
- Private residential pipeline supply at Q4, EC excluded (URA via data.gov.sg), 1995–2026 (`Singapore_Private_Residential_Supply_Definitive_Merged_1995_2026_EC_History.xlsx`)
- MRT stations: own timeline + OneMap geocodes, corrected with Wikipedia opening dates and coordinates (`mrt/`)
- Block locations: own geocoded HDB master table (`hdb_block_lookup_from_V3F.csv`), filled with OneMap for new blocks
- Policy rounds and global events: `policy_events.csv` and `global_events.csv` (dates, descriptions and sources per row; edit them to add or correct rows)

## Files
| File | What it does |
|---|---|
| `hdb_resale_1990_2026.py` | Downloads the 5 resale datasets, combines them, fits the plane for each year |
| `hdb_pairs.py` | Fits the 5 input-pair planes → `hdb_pairs.js` |
| `hdb_drivers_model.py` | Downloads the 4 macro tables, reads the 2 supply workbooks (in `hdb_data/`), fits and back-tests each driver model, measures policy/event effects on actual prices → `hdb_drivers.js` and `hdb_data/macro_annual.csv` |
| `policy_events.csv` | 30 policy rounds: announce and effective dates, segment, direction, intensity, instruments, description, source, confidence |
| `global_events.csv` | 19 global and local shocks: start and end dates, category, region, relevance to Singapore property |
| `fill_missing_blocks.py` | Fills demolished and new blocks missing from the block lookup → `hdb_data/hdb_block_lookup_filled.csv` |
| `hdb_location_model.py` | Joins blocks to sales, rebuilds MRT features for each sale month, back-tests the location models → `hdb_location.js` |
| `mrt/` | Corrected station table, the script that builds it, and its two source tables (Wikipedia opening dates and coordinates) |
| `*.html` | The three pages; `index.html` opens the explorer |

## Rebuild
```
conda activate dsai-m3
python hdb_resale_1990_2026.py   # about 5-10 minutes (data.gov.sg rate limit)
python hdb_pairs.py
python hdb_drivers_model.py
python hdb_location_model.py     # needs hdb_data/hdb_block_lookup_from_V3F.csv and hdb_data/mrt_stations_corrected.csv
```
To refill the block lookup after new resale data: delete `hdb_data/hdb_block_lookup_filled.csv`, run `hdb_location_model.py` (it lists the unmatched blocks), then `fill_missing_blocks.py`, then `hdb_location_model.py` again.
Downloaded data stays in `hdb_data/`, which is kept out of the repo by `.gitignore`.
