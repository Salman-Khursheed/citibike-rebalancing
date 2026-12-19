# Citi Bike Rebalancing Analysis (NYC, September 2026)

[![Try it live](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://citibike-rebalancing-demo.streamlit.app)
[![CI](https://github.com/Salman-Khursheed/citibike-rebalancing/actions/workflows/ci.yml/badge.svg)](https://github.com/Salman-Khursheed/citibike-rebalancing/actions/workflows/ci.yml)

**Try it live:** [citibike-rebalancing-demo.streamlit.app](https://citibike-rebalancing-demo.streamlit.app) (the app sleeps when unused and takes about 30 seconds to wake).

**Question:** Which Citi Bike stations run out of bikes or fill up every workday, when does it happen, and where should rebalancing trucks move bikes?

**Answer in one line:** The problem is a daily commuter tide. Office stations in Midtown, Flatiron and the Financial District/Tribeca gain 60-130 bikes every workday morning and lose them again every evening, while home stations in the East Village, Hell's Kitchen and the Upper West Side do the reverse. **12 of the 15 worst morning-fill stations are also among the 15 worst evening-drain stations**, so one daily round trip covers most of the problem.

Full recommendation: [`findings.md`](findings.md)

---

## Data

- **Source:** [Citi Bike System Data](https://citibikenyc.com/system-data), file `202609-citibike-tripdata.zip` (September 2026, NYC; Jersey City excluded)
- **Size:** 4,982,855 trips in 5 CSV files (about 970 MB)
- **After cleaning:** 4,981,268 trips across 2,435 stations (21 workdays, 9 weekend/holiday days)

The raw data is **not** in this repo (too large). Download it from the link above and unzip it into `data/raw/`.

## Method

| Step | Notebook | What it does |
|---|---|---|
| 1 | `01_explore.ipynb` | Lists the files and checks the columns before loading anything |
| 2 | `02_load_sqlite.ipynb` | Loads all trips into one SQLite table, adds indexes, checks the row count |
| 3 | `03_quality_and_overview.ipynb` | Data quality checks, a first look, and a `trips_clean` view holding all cleaning rules |
| 4 | `04_net_flow.ipynb` | Net flow per station, day and hour; chronic drain/fill rankings; exports for Power BI |

**Core metric:** every trip removes a bike from its start station and adds one to its end station.

`net = arrivals - departures`

Negative net in a time window means the station is losing bikes and risks running **empty**. Positive means it risks filling **full**.

**"Chronic" rule (my choice, stated openly):** a station moves the wrong way in the peak on at least 80% of workdays **and** by at least 10 bikes on average. Peaks are 7-10am and 4-7pm, taken from the system-wide hourly chart (busiest workday hours: 5pm ≈ 18,600 trips, 6pm ≈ 17,300, 8am ≈ 13,900).

**SQL used:** CTEs, `UNION ALL`, `GROUP BY`/`HAVING`, window functions (`ROW_NUMBER() OVER (PARTITION BY ...)`, `SUM() OVER ()`), `CROSS JOIN` + `LEFT JOIN` + `COALESCE` to fill station-days with no trips, a view for cleaning rules, and indexes.

## Data quality findings

| Check | Result | Action |
|---|---|---|
| Duplicate `ride_id` | 0 | none |
| Trips started 31 Aug (file is grouped by *end* time) | 549 | excluded; analysis uses trips that **start** in September |
| Trips longer than 24 hours | 1,070 | excluded (likely lost bikes or docking errors) |
| Trips with no end station (mostly e-bikes) | 0.29% | kept; they count only at the end that has a station |
| Same station written two ways, e.g. `5980.10` and `5980.1` | 66 stations; 78,096 trip ends and 10,202 trip starts affected | standardised: an ID with one decimal digit gets a trailing `0` |
| Charging location `1234.56` ("Morgan HCT Charging") | not a public dock | excluded from the rankings and dashboard |

**The station ID issue is the main lesson of this project.** Station IDs look like numbers but are labels. Reading them as numbers would turn `5980.10` into `5980.1` and silently merge different stations (for example `2231.1` vs `2231.10`). The same trap showed up three times: in pandas, in SQLite `CREATE TABLE AS SELECT`, and in Power BI's type guessing.

Keeping IDs as text then exposed a real inconsistency in the source: the file sometimes drops the trailing zero, mostly on the end-station side. Before the fix, `E 17 St & Broadway` appeared as two stations, one gaining +91.7 bikes per morning and one losing -38.6. After merging, it is one station gaining **+53.1**.

## Results (average workday)

**Morning (7-10am): runs empty**

| Station | Net bikes |
|---|---|
| E 10 St & Ave A | -72.5 |
| W 43 St & 10 Ave | -72.4 |
| E 2 St & Ave B | -61.7 |
| FDR Drive & E 35 St | -60.0 |
| W 44 St & 11 Ave | -59.6 |

**Morning (7-10am): fills up, then evening (4-7pm): runs empty**

| Station | Morning | Evening |
|---|---|---|
| 9 Ave & W 33 St | +129.4 | -130.8 |
| E 47 St & Park Ave | +102.4 | -119.3 |
| Greenwich St & Hubert St | +91.2 | -90.5 |
| Dock 72 Way & Market St | +89.8 | -82.1 |
| Broadway & W 25 St | +84.3 | -76.1 |

**Station roles (morning vs evening), 2,434 stations:**

| Morning role \ Evening role | Balanced | Fills up | Runs empty |
|---|---|---|---|
| Balanced | 1,916 | 19 | 17 |
| Fills up | 54 | 0 | **158** |
| Runs empty | 110 | **159** | 1 |

158 stations flip from filling in the morning to emptying in the evening (office pattern). 159 do the reverse (home pattern). Only 1 station is drained in both peaks.

## Dashboard

`dashboard/bikeshare.pbix` (Power BI Desktop) contains three linked visuals:

- **Station map:** stations by location, coloured by morning role, sized by imbalance
- **Ranked table:** stations sorted by morning net flow
- **Hourly chart:** average workday net bikes per hour for the station selected in the table

![Dashboard](dashboard/dashboard.png)

## Web app

A Streamlit app on top of the analysis: every public station on a map, coloured by whether it runs empty or fills up in the morning or evening peak, with a station search; one station's average net flow hour by hour, on workdays and weekends; the fixed daily truck plan with its 27 pilot stations; which of those pilot stations are empty or full right now, read from Citi Bike's live GBFS feed; and the [data card](DATA_CARD.md).

A scheduled GitHub Action reads the same feed every 15 minutes and adds the result to daily counts per pilot station (snapshots taken, and how many found it empty, full or out of service) on the [`gbfs-data`](https://github.com/Salman-Khursheed/citibike-rebalancing/tree/gbfs-data) branch. Only these derived counts are kept, not copies of the feed. After a few weeks they measure the real cost of the imbalance: minutes empty or full per day, the number the truck plan should be judged by.

Live: [citibike-rebalancing-demo.streamlit.app](https://citibike-rebalancing-demo.streamlit.app).

![Map of stations by morning role](images/app_map.jpg)

## Limitations

1. **Net flow is a proxy, not a stock-out count.** The trip data has no dock capacity and no live bike counts, so a station losing 60 bikes may or may not actually hit zero. Joining the GBFS station status feed would measure real empty and full minutes.
2. **Citi Bike's own rebalancing is invisible.** Trucks already move bikes and are not in the trip data, so observed flows may understate the true imbalance.
3. **One month only.** September is a busy, mild month. Winter and summer patterns may differ.
4. **Name collisions.** A few different station IDs share a name, so all joins and comparisons use `station_id`.

## Project outcomes

- Loaded and analysed **4,982,855 Citi Bike trips** (September 2026, ~970 MB) in SQLite, using CTEs, window functions, views and indexes to compute net bike flow for **2,434 stations** by day and hour.
- Found and fixed a hidden data-quality issue: **66 stations** recorded under two ID spellings (e.g. `5980.10` vs `5980.1`), affecting **78,096 trip ends and 10,202 trip starts**, which had split single stations into two moving in opposite directions.
- Identified a predictable commuter tide (**158** office stations fill in the morning and empty in the evening, **159** home stations do the reverse; **12 of the 15** worst morning-fill stations are also among the 15 worst evening-drain stations) and recommended a fixed daily truck cycle, presented in a Power BI dashboard.

## How to run

```bash
conda create -n bikeshare python=3.12 -y
conda activate bikeshare
pip install -r requirements.txt
# put the unzipped September 2026 CSVs in data/raw/, then run notebooks 01 -> 04 in order
```

Notebook 04 takes about 10 minutes (it scans about 5M trips twice).

The pipeline and the app (Python 3.12):

```bash
pip install -r requirements-dev.txt
pip install -e . --no-deps
python -m bikeshare.pipeline all     # DuckDB over the CSVs: clean, net flow, roles, write app/assets (about 10 seconds), check the numbers above
streamlit run app/streamlit_app.py
pytest
PYTHONPATH=src python -m bikeshare.collect --out gbfs-out   # one live snapshot into daily counts (what the Action runs)
```

The pipeline reproduces the notebook results station for station and writes small Parquet extracts (under 1 MB), which are committed so the app runs without the raw data.

## Tools

Python 3.12 (pandas, matplotlib), SQLite, Jupyter (VS Code), Power BI Desktop; for the web app: DuckDB, Typer, Streamlit, pydeck, Altair, pytest

---
*Author: Salman Khursheed. [GitHub](https://github.com/Salman-Khursheed)*
