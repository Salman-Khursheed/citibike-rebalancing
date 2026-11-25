# Citi Bike Rebalancing: Findings and Recommendation

*NYC, September 2026 · 4.98M trips · 2,434 public stations · average workday*

## The problem in one sentence

Every workday about 180,000 trips move bikes from homes to offices in the morning and back in the evening. As a result, the same few hundred stations reliably run **empty** or fill **full** at the same times every day.

## What the data shows

1. **The imbalance is predictable, not random.** The top stations move the wrong way on **95-100% of workdays**. A fixed daily schedule can handle them; real-time firefighting is not needed.
2. **It is a two-way tide.**
   - **158 stations** fill up in the morning and run empty in the evening (offices).
   - **159 stations** run empty in the morning and fill up in the evening (homes).
   - Only 1 station is drained in both peaks.
3. **A small set of stations carries most of it.**
   - The 15 worst morning-drain stations lose about **835 bikes** in total per workday morning.
   - The 15 worst morning-fill stations gain about **1,196**.
   - **12 of those 15 fill stations are also among the 15 worst evening-drain stations.**

| Where | Example stations | Morning (7-10am) | Evening (4-7pm) |
|---|---|---|---|
| **Homes**: East Village, Hell's Kitchen west, Upper West Side | E 10 St & Ave A, W 43 St & 10 Ave, W 44 St & 11 Ave, Riverside Blvd & W 67 St | lose 56-73 bikes | regain 36-49 |
| **Offices**: Penn Station / Hudson Yards, Midtown East, Flatiron, Tribeca | 9 Ave & W 33 St, E 47 St & Park Ave, Broadway & W 25 St, Greenwich St & Hubert St | gain 60-129 bikes | lose 60-131 |

## Recommendation: a fixed daily truck cycle

| When | Action | Why |
|---|---|---|
| **Before 7am** | Stock the home stations (East Village Ave A–C, W 43–44 St at 10–11 Ave, Riverside Blvd) | The top 15 lose 43-73 bikes each between 7 and 10am |
| **About 9-11am** | Collect surplus bikes from the office stations (9 Ave & W 33 St, Park Ave in the 40s, Broadway in the 20s, Tribeca) | They gain up to 129 bikes, so docks fill and riders cannot return bikes |
| **Before 4pm** | Return bikes to those same office stations | They lose 60-131 bikes each between 4 and 7pm |
| **Evening** | Let home stations refill naturally from commuters | The top home stations regain 36-49 bikes each; check whether that covers the morning loss |

**Start small:** pilot the cycle on the 12 office stations that appear in both the morning-fill and evening-drain lists, plus the top 15 morning-drain home stations. Measure the result as minutes empty/full per day, not trips.

## How sure are we? (limitations)

- **Net flow is a proxy.** It shows bikes leaving, not whether a station actually hit zero; dock capacity and live counts are not in the trip data. **Next step:** join the GBFS station status feed to count real empty and full minutes.
- **Existing truck moves are not in the data,** so the real imbalance is probably larger than shown.
- **One month (September)** of data; patterns should be checked against other seasons.
- **Data cleaning that changed results:** 66 stations appeared under two ID spellings (`5980.10` / `5980.1`) and were merged. Without this fix, `E 17 St & Broadway` looked like two stations moving in opposite directions.
