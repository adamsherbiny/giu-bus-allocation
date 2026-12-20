# GIU bus model - verification with an optimization solver (HiGHS, via SciPy)
# Solves the full model from Chapter 4 (formulas 1-8) and compares the result
# with the simple formula (9) used in allocate.py.

import math, random
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds

DEST = ["Fifth Settlement", "North 90", "Rehab Gate 1", "Rehab Gate 20",
        "Third Settlement", "First Settlement"]
ROUTES = [["Fifth Settlement", "North 90"], ["Rehab Gate 1", "Rehab Gate 20"],
          ["Third Settlement"], ["First Settlement"]]
BUSES, Q, M = 6, 50, 13
ROUNDS = [1, 2]
RHO = [1, 1, 1, 1]            # all routes back in time for round 2 (70 + 15 <= 120)

PATTERNS = {
    "P1": [0.1667, 0.1667, 0.1667, 0.1667, 0.1666, 0.1666],
    "P2": [0.175, 0.175, 0.175, 0.175, 0.15, 0.15],
    "P3": [0.10, 0.10, 0.10, 0.10, 0.30, 0.30],
    "P4": [0.50, 0.10, 0.10, 0.10, 0.10, 0.10],
    "P5": [0.125, 0.125, 0.30, 0.20, 0.125, 0.125],
    "P6": [0.10, 0.10, 0.10, 0.10, 0.50, 0.10],
}


def split_total(total, shares):
    raw = [total * s for s in shares]
    parts = [math.floor(x) for x in raw]
    order = sorted(range(6), key=lambda i: raw[i] - parts[i], reverse=True)
    for i in order[:total - sum(parts)]:
        parts[i] += 1
    return dict(zip(DEST, parts))


def formula_9(demand):
    """Simple formula (9): sum over route groups of ceil(group passengers / 50)."""
    return sum(math.ceil(sum(demand[d] for d in r) / Q) for r in ROUTES)


def solve_full_model(demand):
    """Full model (1)-(8), same demand in both rounds. Returns buses per round and unmet."""
    idx = {}
    for b in range(BUSES):
        for r in ROUNDS:
            idx[("y", b, r)] = len(idx)
            for k in range(len(ROUTES)):
                idx[("z", b, k, r)] = len(idx)
            for d in DEST:
                idx[("x", b, d, r)] = len(idx)
    for d in DEST:
        for r in ROUNDS:
            idx[("u", d, r)] = len(idx)
    n = len(idx)
    c = np.zeros(n)
    for key, i in idx.items():
        c[i] = 1 if key[0] == "y" else (M if key[0] == "u" else 0)

    rows, lo, hi = [], [], []
    def add(coefs, l, h):
        row = np.zeros(n)
        for j, v in coefs.items():
            row[j] = v
        rows.append(row); lo.append(l); hi.append(h)

    for r in ROUNDS:
        for d in DEST:                                                   # (2) demand
            co = {idx[("x", b, d, r)]: 1 for b in range(BUSES)}
            co[idx[("u", d, r)]] = 1
            add(co, demand[d], demand[d])
        for b in range(BUSES):
            co = {idx[("x", b, d, r)]: 1 for d in DEST}                  # (3) seats
            co[idx[("y", b, r)]] = -Q
            add(co, -np.inf, 0)
            co = {idx[("z", b, k, r)]: 1 for k in range(len(ROUTES))}    # (4) one route
            co[idx[("y", b, r)]] = -1
            add(co, 0, 0)
            for d in DEST:                                               # (5) compatibility
                co = {idx[("x", b, d, r)]: 1}
                for k, route in enumerate(ROUTES):
                    if d in route:
                        co[idx[("z", b, k, r)]] = -Q
                add(co, -np.inf, 0)
    for b in range(BUSES):                                               # (7) turnaround
        co = {idx[("y", b, 2)]: 1}
        for k in range(len(ROUTES)):
            if RHO[k] == 0:
                co[idx[("z", b, k, 1)]] = 1
        add(co, -np.inf, 1)

    upper = np.array([1 if key[0] in ("y", "z") else np.inf for key in idx])  # (6), (8)
    res = milp(c, constraints=LinearConstraint(np.array(rows), lo, hi),
               integrality=np.ones(n), bounds=Bounds(np.zeros(n), upper))
    buses_r1 = round(sum(res.x[idx[("y", b, 1)]] for b in range(BUSES)))
    unmet = round(sum(res.x[idx[("u", d, r)]] for d in DEST for r in ROUNDS))
    return buses_r1, unmet


# ---- 1) the 24 cases from allocate.py ----
print("Case          Formula (9)   Full model (solver)   Same?")
checked, same = 0, 0
for total in (100, 116, 145, 174):
    for pid, shares in PATTERNS.items():
        demand = split_total(total, shares)
        f9 = formula_9(demand)
        solver_buses, unmet = solve_full_model(demand)
        ok = (f9 == solver_buses and unmet == 0)
        checked += 1; same += ok
        print(f"{total} {pid:<9}{f9:>11}{solver_buses:>20}{'yes' if ok else 'NO':>11}")

# ---- 2) 100 random destination splits ----
rng = random.Random(1)
for i in range(100):
    total = rng.choice((100, 116, 145, 174))
    w = [rng.random() for _ in DEST]
    demand = split_total(total, [x / sum(w) for x in w])
    f9 = formula_9(demand)
    solver_buses, unmet = solve_full_model(demand)
    ok = (f9 == solver_buses and unmet == 0) if f9 <= BUSES else (unmet > 0)
    checked += 1; same += ok

print("-" * 55)
print(f"Cases checked: {checked}   Formula (9) = solver in: {same} cases")
