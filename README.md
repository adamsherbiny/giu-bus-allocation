# Optimizing Campus Mobility: Shuttle Bus Allocation at GIU

**Bachelor thesis project, Business Informatics, German International University (GIU), 2026**

Author: Adam El-Sherbiny · Supervisor: Dr. Nadeen Omar

**▶ [Open the dashboard online](https://adamsherbiny.github.io/giu-bus-allocation/src/dashboard.html)** (no installation needed)


This repository contains the decision-support artifact developed in the thesis. It consists of a data-collection dashboard and an allocation model that recommend the smallest number of shuttle buses GIU needs in each morning round. The recommendation respects seat capacity, the areas that can share a bus, the size of the fleet and the time a bus needs to return for the second round.

---

## The problem

GIU runs two morning rounds, at 06:50 and 08:50, with a fleet of six 50-seat buses that serve six residential areas. At present every area receives its own bus in both rounds, regardless of how many students travel. Only two pairs of areas can share a bus:

| Route group | Destinations |
|---|---|
| RA | Fifth Settlement + North 90 |
| RB | Rehab Gate 1 + Rehab Gate 20 |
| RC | Third Settlement |
| RD | First Settlement |

## What is in this repository

```
giu-bus-allocation/
├── README.md
├── src/
│   ├── allocate.py        allocation model (Python 3, standard library only)
│   └── dashboard.html     data-collection dashboard (opens in any web browser)
├── data/                  input files (CSV)
├── results/               output of the model (CSV)
└── verification/
    └── colab_check.py     check of the model with the HiGHS solver (Google Colab)
```

## How it works

1. **Collect data.** Transport staff use the dashboard to record the number of passengers per destination and round, and the actual departure and return time of each bus. The records are exported as CSV files into the `data` folder.
2. **Calculate.** `allocate.py` reads the CSV files and calculates the minimum number of buses for each route group. For the current route structure, the optimum of the integer program (thesis, Section 4.3) is given by

   N(r) = Σ ⌈ G(k,r) / 50 ⌉

   where G(k,r) is the number of passengers of route group k in round r.
3. **Check.** The program checks that the six-bus fleet is sufficient and that buses return in time for the 08:50 round, compares the result with current practice and saves it to `results/allocation_results.csv`.
4. **Decide.** The Recommendations tab of the dashboard shows how many buses each route group needs and whether any passenger would be left without a seat.

## How to run it

**Allocation model** (Python 3, no extra packages needed):

```
python src/allocate.py
```

**Dashboard:** double-click `src/dashboard.html`. It opens in any web browser and needs no installation or internet connection.

**Verification:** open [Google Colab](https://colab.research.google.com), paste the contents of `verification/colab_check.py` into a code cell and run it. It solves the full integer program with the HiGHS solver (SciPy) and compares the result with formula (9).

## Data and their status

| File | Content | Status |
|---|---|---|
| `fleet.csv` | buses, seats and availability per round | confirmed by the GIU transport office |
| `departure_rounds.csv` | departure times and average round-trip time | confirmed by the GIU transport office |
| `routes.csv` | route groups and round-trip times | confirmed as an average; to be measured per route |
| `demand_scenarios.csv` | 100, 116, 145 and 174 passengers per round | estimates and test scenarios |
| `distribution_patterns.csv` | split of passengers across destinations (P1–P6) | simulated |
| `collected_counts.csv`, `trip_log.csv` | records exported from the dashboard | created once data are collected |

## Main results

Buses needed per round (current practice: 6 buses):

| Split pattern | 100 | 116 | 145 | 174 |
|---|---|---|---|---|
| P1 Uniform split | 4 | 4 | 4 | 6 |
| P2 Pair-heavy (pairs carry 70%) | 4 | 4 | 5 | 6 |
| P3 Singleton-heavy (Third + First carry 60%) | 4 | 4 | 4 | 6 |
| P4 Fifth Settlement dominant (50%) | 5 | 5 | 5 | 6 |
| P5 Rehab dominant (50%) | 4 | 5 | 5 | 5 |
| P6 Third Settlement dominant (50%) | 4 | 5 | 5 | 5 |

- At low and typical demand, four to five buses per round are enough instead of six. Based on the operating cost reported by the transport office (EGP 1,485 per bus per day), this is a potential saving of EGP 1,485 to 2,970 per day.
- The number of buses depends on how passengers are distributed across destinations, not only on their total number.
- Formula (9) gave the same result as the HiGHS solver in all 124 test cases.

> **Note:** the split of passengers across destinations is simulated until the dashboard has collected real counts. The results show how the model behaves; they are not yet a validated deployment plan for GIU.
