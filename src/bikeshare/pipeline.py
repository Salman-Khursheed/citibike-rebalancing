"""Rebuild the app's extracts from the raw trip CSVs.

python -m bikeshare.pipeline all      # build, extract, check
python -m bikeshare.pipeline build    # CSVs -> DuckDB tables (a few minutes)
python -m bikeshare.pipeline extract  # DuckDB tables -> app/assets/*.parquet
python -m bikeshare.pipeline check    # the acceptance numbers
"""

import json

import duckdb
import pandas as pd
import typer

from bikeshare import config, data, netflow

DB_FILE = config.ROOT / "data" / "bikeshare.duckdb"

app = typer.Typer(add_completion=False, help=__doc__)


def _connect() -> duckdb.DuckDBPyConnection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_FILE))


@app.command()
def build() -> None:
    """Read the trip CSVs, clean them and build the station tables."""
    con = _connect()
    data.register_trips(con, data.raw_files())
    netflow.build_tables(con)
    raw, clean = con.execute(
        "SELECT (SELECT COUNT(*) FROM trips), (SELECT COUNT(*) FROM trips_clean)"
    ).fetchone()
    days = dict(
        con.execute(
            "SELECT day_type, COUNT(DISTINCT day) FROM station_day_hour GROUP BY 1"
        ).fetchall()
    )
    one_decimal = con.execute(
        "SELECT COUNT(*) FROM station_day_hour WHERE regexp_matches(station_id, '\\.[0-9]$')"
    ).fetchone()[0]
    con.execute(
        "CREATE OR REPLACE TABLE run_summary AS SELECT ? AS raw_trips, ? AS clean_trips, "
        "? AS workdays, ? AS weekend_holiday_days",
        [raw, clean, days.get("workday", 0), days.get("weekend_holiday", 0)],
    )
    con.close()
    typer.echo(
        f"raw trips {raw:,}, clean trips {clean:,}, days {days}, one-decimal IDs left {one_decimal}"
    )


@app.command()
def extract() -> None:
    """Write the small Parquet extracts and summary the app reads."""
    con = _connect()
    stations = netflow.label_stations(netflow.peak_summary(con))
    for col in ("am_drain_rank", "am_fill_rank", "pm_drain_rank"):
        stations[col] = stations[col].astype("Int64")
    profile = netflow.hourly_profile(con)
    profile = profile[profile["station_id"].isin(stations["station_id"])].reset_index(drop=True)
    raw, clean, workdays, other_days = con.execute("SELECT * FROM run_summary").fetchone()
    con.close()

    config.ASSETS.mkdir(parents=True, exist_ok=True)
    stations.to_parquet(config.STATIONS_PARQUET, index=False, compression="zstd")
    profile.to_parquet(config.HOURLY_PARQUET, index=False, compression="zstd")
    summary = {
        "raw_trips": int(raw),
        "clean_trips": int(clean),
        "workdays": int(workdays),
        "weekend_holiday_days": int(other_days),
        "public_stations": len(stations),
        "office_pattern": int((stations["pattern"] == "Office").sum()),
        "home_pattern": int((stations["pattern"] == "Home").sum()),
    }
    config.SUMMARY_JSON.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    pilot = stations[stations["pilot"] != ""].sort_values(["pilot", "station_name"])
    pilot_rows = pilot[["station_id", "station_name", "pilot", "lat", "lon"]].to_dict("records")
    config.PILOT_JSON.write_text(json.dumps(pilot_rows, indent=1) + "\n", encoding="utf-8")
    sizes = {p.name: p.stat().st_size / 1e6 for p in config.ASSETS.iterdir() if p.is_file()}
    typer.echo(f"wrote {', '.join(f'{k} {v:.2f} MB' for k, v in sizes.items())}")


def acceptance() -> pd.DataFrame:
    """The README's published numbers next to what the extracts give."""
    stations = pd.read_parquet(config.STATIONS_PARQUET)
    summary = json.loads(config.SUMMARY_JSON.read_text(encoding="utf-8"))
    e17 = stations[stations["station_name"] == "E 17 St & Broadway"]
    e17_am = float(e17["avg_am_net"].iloc[0]) if len(e17) == 1 else float("nan")
    size_mb = sum(p.stat().st_size for p in config.ASSETS.iterdir() if p.is_file()) / 1e6
    rows = [
        ("Trips after cleaning", 4_981_268, summary["clean_trips"]),
        ("Public stations", 2_434, summary["public_stations"]),
        ("Office-pattern stations", 158, summary["office_pattern"]),
        ("Home-pattern stations", 159, summary["home_pattern"]),
        ("Stations named E 17 St & Broadway", 1, len(e17)),
        ("E 17 St & Broadway, morning net", 53.1, e17_am),
    ]
    out = pd.DataFrame(rows, columns=["check", "expected", "got"])
    out["pass"] = out["expected"] == out["got"]
    out.loc[len(out)] = [
        "Extracts size (MB), under",
        config.MAX_ASSETS_MB,
        round(size_mb, 2),
        size_mb < config.MAX_ASSETS_MB,
    ]
    return out


@app.command()
def check() -> None:
    """Compare the extracts with the published numbers; exit 1 on any miss."""
    table = acceptance()
    typer.echo(table.to_string(index=False))
    if not table["pass"].all():
        raise typer.Exit(code=1)


@app.command("all")
def run_all() -> None:
    """build, extract, check."""
    build()
    extract()
    check()


if __name__ == "__main__":
    app()
