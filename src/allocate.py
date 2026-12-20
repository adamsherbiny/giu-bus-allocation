"""
allocate.py - GIU shuttle bus allocation model (Chapter 4, section 4.3)

What this program does:
  1. Reads the data files in the data folder (fleet, rounds, routes,
     demand scenarios, destination split patterns).
  2. For every scenario and every split pattern, it calculates the
     minimum number of buses per round with formula (9):
         N(r) = sum over route groups of  ceil(group passengers / 50)
  3. Checks the fleet and the turnaround between the 06:50 and 08:50 rounds.
  4. Compares with current practice (assumed: one bus per destination).
  5. Saves everything to results/allocation_results.csv
  6. If data/collected_counts.csv exists (exported from the dashboard), it
     also plans buses for the OBSERVED demand and saves
     results/observed_results.csv

Only standard Python is used (csv, math, os), so no installation is needed.
"""

import csv
import math
import os

# ---------------------------------------------------------------
# Settings
# ---------------------------------------------------------------
TURNAROUND_MINUTES = 15   # ASSUMPTION: rest time between rounds (to verify)
PLANNING_PERCENTILE = 85  # plan for a day that is busier than 85% of observed days

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SRC_DIR, "..", "data")
RESULTS_DIR = os.path.join(SRC_DIR, "..", "results")

DESTINATIONS = ["Fifth Settlement", "North 90", "Rehab Gate 1",
                "Rehab Gate 20", "Third Settlement", "First Settlement"]


# ---------------------------------------------------------------
# Part 1: reading the data files
# ---------------------------------------------------------------
def load_csv(filename):
    """Read a CSV file from the data folder and return a list of rows."""
    with open(os.path.join(DATA_DIR, filename), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_minutes(time_text):
    """Turn a time like '06:50' into minutes after midnight (410)."""
    hours, minutes = time_text.split(":")
    return int(hours) * 60 + int(minutes)


# ---------------------------------------------------------------
# Part 2: building the demand per destination
# ---------------------------------------------------------------
def split_total(total, shares):
    """Split a whole number of passengers across destinations by shares,
    so that the parts are whole numbers and add up exactly to the total."""
    raw = {d: total * shares[d] for d in DESTINATIONS}
    parts = {d: math.floor(raw[d]) for d in DESTINATIONS}
    left_over = total - sum(parts.values())
    # give the left-over passengers to the largest remainders
    by_remainder = sorted(DESTINATIONS, key=lambda d: raw[d] - parts[d], reverse=True)
    for d in by_remainder[:left_over]:
        parts[d] += 1
    return parts


# ---------------------------------------------------------------
# Part 3: the model - formula (9) and the checks
# ---------------------------------------------------------------
def buses_per_route(demand, routes, capacity):
    """Formula (9): each route group needs ceil(group passengers / capacity) buses."""
    result = {}
    for route in routes:
        group_passengers = sum(demand[d] for d in route["destinations"])
        result[route["route_id"]] = math.ceil(group_passengers / capacity)
    return result


def baseline_unmet(demand, capacity):
    """Current practice (assumed): one bus per destination.
    Passengers above 50 at a destination get no seat."""
    return sum(max(0, demand[d] - capacity) for d in DESTINATIONS)


# ---------------------------------------------------------------
# Part 4: observed demand from the dashboard (collected_counts.csv)
# ---------------------------------------------------------------
def percentile(values, p):
    """The value below which p% of the observed values fall."""
    values = sorted(values)
    position = (len(values) - 1) * p / 100
    low, high = math.floor(position), math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def plan_observed_demand(routes, capacity, fleet_size, reusable):
    """Read the dashboard export and plan buses for the observed demand."""
    path = os.path.join(DATA_DIR, "collected_counts.csv")
    if not os.path.exists(path):
        print("\nNo data/collected_counts.csv yet - export it from the dashboard to plan with real counts.")
        return

    # 1) put the counts together: one list of destination counts per date and round
    daily = {}
    for row in load_csv("collected_counts.csv"):
        key = (row["day_type"], row["round_id"], row["date"])
        if key not in daily:
            daily[key] = {d: 0 for d in DESTINATIONS}   # a destination with no record counts as 0
        daily[key][row["destination"]] += int(row["passengers"])

    # 2) planning demand per day type and round = 85th percentile per destination
    print(f"\nOBSERVED DEMAND (from collected_counts.csv, {PLANNING_PERCENTILE}th percentile of the recorded days)")
    print(f"{'Day type':<10}{'Days':>5}{'Pax R1':>8}{'Pax R2':>8}{'Buses R1':>10}{'Buses R2':>10}"
          f"{'Distinct':>10}{'Fleet OK':>10}")
    results = []
    for day_type in ("low", "typical"):
        plan = {}
        for round_id in ("R1", "R2"):
            days = [counts for (dt, rid, date), counts in daily.items()
                    if dt == day_type and rid == round_id]
            if not days:
                continue
            demand = {d: math.ceil(percentile([c[d] for c in days], PLANNING_PERCENTILE))
                      for d in DESTINATIONS}
            per_route = buses_per_route(demand, routes, capacity)
            plan[round_id] = {"days": len(days), "demand": demand, "per_route": per_route,
                              "buses": sum(per_route.values())}
        if "R1" not in plan or "R2" not in plan:
            continue

        returning = sum(n for rid, n in plan["R1"]["per_route"].items() if reusable[rid])
        distinct = plan["R1"]["buses"] + max(0, plan["R2"]["buses"] - returning)
        fleet_ok = distinct <= fleet_size
        pax1, pax2 = sum(plan["R1"]["demand"].values()), sum(plan["R2"]["demand"].values())
        print(f"{day_type:<10}{min(plan['R1']['days'], plan['R2']['days']):>5}{pax1:>8}{pax2:>8}"
              f"{plan['R1']['buses']:>10}{plan['R2']['buses']:>10}{distinct:>10}"
              f"{'yes' if fleet_ok else 'NO':>10}")

        for round_id in ("R1", "R2"):
            row = {"day_type": day_type, "round_id": round_id, "days_observed": plan[round_id]["days"]}
            row.update(plan[round_id]["demand"])
            row.update({f"buses_{rid}": n for rid, n in plan[round_id]["per_route"].items()})
            row.update({"model_buses": plan[round_id]["buses"],
                        "distinct_buses_both_rounds": distinct,
                        "fleet_ok": "yes" if fleet_ok else "no"})
            results.append(row)

    if results:
        out = os.path.join(RESULTS_DIR, "observed_results.csv")
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
            writer.writeheader()
            writer.writerows(results)
        print("Results saved to results/observed_results.csv")
    else:
        print("Not enough data yet: each day type needs counts for both R1 and R2.")


# ---------------------------------------------------------------
# Main program
# ---------------------------------------------------------------
def run_allocation():
    fleet = load_csv("fleet.csv")
    rounds = load_csv("departure_rounds.csv")
    scenarios = load_csv("demand_scenarios.csv")
    patterns = load_csv("distribution_patterns.csv")
    routes = []
    for row in load_csv("routes.csv"):
        routes.append({
            "route_id": row["route_id"],
            "destinations": row["destinations"].split(";"),
            "round_trip": int(row["round_trip_minutes"]),
        })

    fleet_size = len(fleet)
    capacity = int(fleet[0]["capacity"])
    gap = to_minutes(rounds[1]["departure_time"]) - to_minutes(rounds[0]["departure_time"])

    # Turnaround check: is a bus on this route back in time for round 2?
    reusable = {}
    for route in routes:
        reusable[route["route_id"]] = route["round_trip"] + TURNAROUND_MINUTES <= gap

    print("GIU bus allocation model")
    print(f"Fleet: {fleet_size} buses x {capacity} seats | gap between rounds: {gap} min"
          f" | turnaround assumed: {TURNAROUND_MINUTES} min")
    for route in routes:
        print(f"  {route['route_id']}: {' + '.join(route['destinations'])}"
              f" | round trip {route['round_trip']} min"
              f" | back in time for R2: {'yes' if reusable[route['route_id']] else 'NO'}")
    print("-" * 92)
    print(f"{'Scen.':<6}{'Pax':>4}  {'Pattern':<42}{'Cap-only':>9}{'Model':>7}"
          f"{'Distinct':>10}{'Fleet OK':>10}{'Baseline unmet':>16}")

    results = []
    for sc in scenarios:
        total = int(sc["passengers_per_round"])
        for p in patterns:
            shares = {d: float(p[d]) for d in DESTINATIONS}
            demand = split_total(total, shares)

            per_route = buses_per_route(demand, routes, capacity)
            buses_round = sum(per_route.values())          # N(r), same demand in R1 and R2
            capacity_only = math.ceil(total / capacity)    # ignores destinations

            # Two rounds: buses on reusable routes can do round 2 as well.
            returning = sum(n for rid, n in per_route.items() if reusable[rid])
            distinct = buses_round + max(0, buses_round - returning)
            fleet_ok = distinct <= fleet_size

            unmet_base = baseline_unmet(demand, capacity)

            print(f"{sc['scenario_id']:<6}{total:>4}  {p['pattern_id'] + ' ' + p['pattern_name'][:38]:<42}"
                  f"{capacity_only:>9}{buses_round:>7}{distinct:>10}"
                  f"{'yes' if fleet_ok else 'NO':>10}{unmet_base:>16}")

            row = {"scenario_id": sc["scenario_id"], "passengers_per_round": total,
                   "pattern_id": p["pattern_id"], "pattern_name": p["pattern_name"]}
            row.update({d: demand[d] for d in DESTINATIONS})
            row.update({f"buses_{rid}": n for rid, n in per_route.items()})
            row.update({"capacity_only_bound": capacity_only,
                        "model_buses_per_round": buses_round,
                        "distinct_buses_both_rounds": distinct,
                        "fleet_ok": "yes" if fleet_ok else "no",
                        "baseline_unmet_per_round": unmet_base})
            results.append(row)

    os.makedirs(RESULTS_DIR, exist_ok=True)
    path = os.path.join(RESULTS_DIR, "allocation_results.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print("-" * 92)
    print("Cap-only = capacity-only bound (ignores destinations).")
    print("Model    = buses per round from formula (9).")
    print("Distinct = different buses needed for both rounds together.")
    print("Baseline = passengers without a seat if each destination gets one bus (to confirm).")
    print("Results saved to results/allocation_results.csv")

    plan_observed_demand(routes, capacity, fleet_size, reusable)


if __name__ == "__main__":
    run_allocation()