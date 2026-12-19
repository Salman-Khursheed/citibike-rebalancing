# Data card

## Source

[Citi Bike system data](https://citibikenyc.com/system-data): the trip file for September 2026,
five CSV parts, about 970 MB unzipped, **4,982,855 trips**. Each row is one trip with its start
and end time, start and end station (name, ID and coordinates), bike type and rider type. The
files are not in this repository; `python -m bikeshare.pipeline all` rebuilds everything the app
reads from them.

## Cleaning rules

| Rule | Trips removed |
| --- | ---: |
| Keep trips that **started** in September (the file is grouped by end time, so it holds trips that started on August 31) | 549 |
| Drop trips longer than 24 hours (lost bikes or docking errors, not rides) | 1,038 |
| **Trips after cleaning** | **4,981,268** |

Trips with no start or end station (2,917 and 13,508, mostly e-bikes left off a dock) are kept;
they simply do not count at the missing end.

## The station ID story

Station IDs are labels, so they are read as text, never as numbers. That made one problem
visible: the raw files sometimes drop a trailing zero, so `5980.10` also appears as `5980.1`,
with the same name and coordinates: 66 stations appear under both spellings (68 one-decimal
spellings in all; 2 appear only in the short form). Read as numbers,
the two would merge silently; left as they are, one real station splits in two, and one half
looks like it only gains bikes while the other only loses them. `E 17 St & Broadway` was the
clearest case. The rule: an ID with exactly one decimal digit gets a `0` added.

`1234.56` (Morgan HCT Charging) is a charging location, not a public dock, and is left out, which
gives **2,434 public stations**.

## What is measured

- **Net flow** = arrivals minus departures. A departure counts in the hour the trip started, an
  arrival in the hour it ended.
- **Day types:** 21 workdays and 9 weekend or holiday days (Labor Day, September 7, counts as a
  holiday). Averages divide by the number of days of that type, so a day without trips counts as
  zero.
- **Peaks:** morning 7:00-9:59 and evening 16:00-18:59.
- **Role in a peak:** *runs empty* when a station loses bikes on at least 80% of workdays and by
  at least 10 bikes on average; *fills up* is the mirror; everything else is *balanced or mixed*.
  This is a stated choice, not a standard.
- **Office pattern** = fills up in the morning and runs empty in the evening (158 stations).
  **Home pattern** = the reverse (159 stations).
- **Pilot stations** (truck plan): the 15 worst morning-drain stations, plus the 12 stations on
  both the top 15 morning-fill and the top 15 evening-drain lists.

## Limits

- **Net flow is a proxy.** It shows bikes leaving, not whether a station actually hit zero; dock
  capacity and live bike counts are not in the trip data.
- **Existing truck moves are not in the data,** so the real imbalance is probably larger.
- **One month.** September only; the pattern should be checked against other seasons.
- **Weather and events** are not modelled; any unusual day sits inside the averages.

## Live feed

- **Source:** Citi Bike's public GBFS 2.3 feed, discovered at
  `https://gbfs.citibikenyc.com/gbfs/2.3/gbfs.json` (linked from the
  [system data page](https://citibikenyc.com/system-data)); no key needed, refreshed every 60
  seconds. Used under the [NYCBS Data Use Policy](https://citibikenyc.com/data-sharing-policy).
  This project is not affiliated with or endorsed by Citi Bike or Lyft.
- **Joining it to the trip data:** the feed's `short_name` is the trip data's station ID
  (`6560.01`); its own `station_id` is an internal code. On December 19, 2026, `short_name`
  matched 2,411 of the 2,434 public stations (99.1%) and 26 of the 27 pilot stations.
  `E 20 St & FDR Dr` (`5886.13`) is no longer in the feed.
- **Empty** = installed and in service with no bike to rent; **full** = no free dock.
  A station not installed, not renting or not taking returns counts as out of service.
- **Live now page:** reads the feed when it is opened, at most once a minute, and says so plainly
  if the feed does not answer.
- **Collector:** a GitHub Action at 7, 22, 37 and 52 minutes past each hour adds one snapshot to
  `daily/YYYY-MM-DD.csv` (New York date) on the `gbfs-data` branch: per pilot station, snapshots
  seen, minutes empty, minutes full and minutes out of service (each snapshot counts for its
  15-minute interval), and snapshots in which the station was missing from the feed. A snapshot
  whose feed time was already counted is skipped. The feed is read in memory and never written to
  disk or git, so no copy of it exists in the repository or its history.
- **Licence basis:** the NYCBS Data Use Policy lets anyone access, analyze and use the data and
  "distribute in your product or service"; the live page does that. Section 2(b) forbids
  publishing the data "as a stand-alone dataset", but allows it as source material in
  non-commercial analyses. The `gbfs-data` branch therefore holds only daily summaries derived
  for 27 stations, the input to this non-commercial analysis, not the feed. The pages credit
  the feed, link the policy, and state that the project is not affiliated with or endorsed by
  Citi Bike or Lyft (section 2(g)).
- **Limits of the collector:** GitHub runs scheduled jobs late under load and sometimes drops
  them, so the number of snapshots per day varies; divide by `snapshots`, never assume 96. A
  15-minute snapshot can miss a station that empties and refills in between. GitHub turns off
  schedules in public repositories after 60 days without activity; `gh workflow enable` turns
  it back on.

## Files the app reads

| File | Contents |
| --- | --- |
| `app/assets/stations.parquet` | One row per public station: ID (text), name, coordinates, trip ends, morning and evening net, share of workdays in each direction, roles, pattern, pilot group and list ranks |
| `app/assets/hourly_profile.parquet` | Station x day type x hour: average departures, arrivals and net per day |
| `app/assets/summary.json` | Trip and station counts from the last pipeline run |
| `app/assets/pilot_stations.json` | The 27 pilot stations (ID, name, group, coordinates), for the Live now page and the collector |
