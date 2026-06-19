"""
Metered usage per feature per account.

Models a CRM-style entitlement & usage system: every account is on one of
4 plans, each plan unlocks a different set of modules (Sales / Marketing /
Service), and within those modules a fixed set of meters apply. Each meter
has a LIMIT (negotiated entitlement, set at signup/renewal by the BDR) and
a USAGE (actual consumption).

Two kinds of meters:
- CUMULATIVE (Contacts, Users, Storage): a point-in-time level that doesn't
  reset on a billing cycle. You either have room or you don't.
- CYCLICAL (Automation Executions, Converse Credits, Activity Limit, Task
  Limit): usage resets at the start of each billing cycle. Billing cycle
  length varies per account (Monthly / Quarterly / Half-Yearly / Annual),
  so trends are shown per-cycle, not per calendar month.
"""

import numpy as np
import pandas as pd

PLANS = ["Pro", "Super", "Sales Pro", "Sales Super"]

# Which modules each plan unlocks. Pro/Sales Pro = Sales only (entry tier).
# Super/Sales Super = full suite (Sales + Marketing + Service).
PLAN_MODULES = {
    "Pro": ["Sales"],
    "Sales Pro": ["Sales"],
    "Super": ["Sales", "Marketing", "Service"],
    "Sales Super": ["Sales", "Marketing", "Service"],
}

BILLING_CYCLES = ["Monthly", "Quarterly", "Half-Yearly", "Annual"]
CYCLE_LENGTH_DAYS = {"Monthly": 30, "Quarterly": 90, "Half-Yearly": 182, "Annual": 365}

# Cumulative meters: point-in-time limit vs. current usage, no reset.
CUMULATIVE_METERS = ["Contacts", "Users", "Storage (GB)"]

# Cyclical meters: usage resets each billing cycle. Module-gated.
CYCLICAL_METERS = {
    "Automation Executions": "Sales",   # core automation, every plan has Sales
    "Converse Credits (WhatsApp)": "Sales",
    "Activity Limit (Calls/Emails Logged)": "Sales",
    "Task Limit": "Sales",
    "Email Credits": "Marketing",       # only Super / Sales Super get this
    "Tickets Accepted": "Service",      # only Super / Sales Super get this
}

# Typical negotiated limit ranges, by plan tier. "Sales Pro/Super" connote
# heavier negotiated/enterprise deals than plain "Pro/Super" in this model.
LIMIT_RANGES = {
    "Contacts":      {"Pro": (1000, 5000), "Super": (5000, 20000),
                       "Sales Pro": (5000, 25000), "Sales Super": (20000, 100000)},
    "Users":         {"Pro": (3, 15), "Super": (10, 40),
                       "Sales Pro": (10, 50), "Sales Super": (30, 150)},
    "Storage (GB)":  {"Pro": (5, 25), "Super": (25, 100),
                       "Sales Pro": (25, 100), "Sales Super": (100, 500)},
    "Automation Executions":              {"Pro": (500, 2000), "Super": (2000, 8000),
                                              "Sales Pro": (2000, 10000), "Sales Super": (8000, 40000)},
    "Converse Credits (WhatsApp)":        {"Pro": (200, 1000), "Super": (1000, 5000),
                                              "Sales Pro": (1000, 6000), "Sales Super": (5000, 25000)},
    "Activity Limit (Calls/Emails Logged)": {"Pro": (1000, 5000), "Super": (5000, 20000),
                                              "Sales Pro": (5000, 25000), "Sales Super": (20000, 100000)},
    "Task Limit":    {"Pro": (500, 2000), "Super": (2000, 8000),
                       "Sales Pro": (2000, 10000), "Sales Super": (8000, 40000)},
    "Email Credits": {"Super": (5000, 20000), "Sales Super": (20000, 100000)},
    "Tickets Accepted": {"Super": (200, 1000), "Sales Super": (1000, 5000)},
}

METER_MODULE = {**{m: "Sales" for m in CUMULATIVE_METERS}, **CYCLICAL_METERS}


def assign_account_plan_attributes(account_ids: list[str], seed: int = 42) -> pd.DataFrame:
    """Assigns plan, modules, and billing cycle to each account."""
    rng = np.random.default_rng(seed + 1)  # offset seed so this isn't identical to main df rng
    n = len(account_ids)
    plan = rng.choice(PLANS, size=n, p=[0.30, 0.25, 0.25, 0.20])
    billing_cycle = rng.choice(BILLING_CYCLES, size=n, p=[0.35, 0.30, 0.20, 0.15])

    return pd.DataFrame({
        "account_id": account_ids,
        "plan": plan,
        "billing_cycle": billing_cycle,
        "modules": [PLAN_MODULES[p] for p in plan],
    })


def generate_usage_snapshot(account_ids: list[str], seed: int = 42) -> pd.DataFrame:
    """
    Current-state usage snapshot: one row per (account, meter) with limit,
    current usage, and utilization %. Covers both cumulative and cyclical
    meters at their CURRENT cycle position.
    """
    rng = np.random.default_rng(seed + 2)
    plan_attrs = assign_account_plan_attributes(account_ids, seed=seed)

    rows = []
    for _, acc in plan_attrs.iterrows():
        acc_modules = set(acc["modules"])

        for meter in CUMULATIVE_METERS:
            low, high = LIMIT_RANGES[meter][acc["plan"]]
            limit = int(rng.integers(low, high))
            # Utilization skewed so most accounts are healthy, some are near/over limit
            util_pct = np.clip(rng.beta(2, 3) * 1.3, 0.02, 1.35)
            usage = int(limit * util_pct)
            rows.append({
                "account_id": acc["account_id"], "plan": acc["plan"],
                "billing_cycle": acc["billing_cycle"], "module": METER_MODULE[meter],
                "meter": meter, "meter_type": "cumulative",
                "limit": limit, "usage": usage,
                "utilization_pct": round(usage / limit * 100, 1),
            })

        for meter, module in CYCLICAL_METERS.items():
            if module not in acc_modules:
                continue  # plan doesn't unlock this module, no meter exists
            low, high = LIMIT_RANGES[meter][acc["plan"]]
            limit = int(rng.integers(low, high))
            util_pct = np.clip(rng.beta(2, 2.5) * 1.25, 0.02, 1.4)
            usage = int(limit * util_pct)
            rows.append({
                "account_id": acc["account_id"], "plan": acc["plan"],
                "billing_cycle": acc["billing_cycle"], "module": module,
                "meter": meter, "meter_type": "cyclical",
                "limit": limit, "usage": usage,
                "utilization_pct": round(usage / limit * 100, 1),
            })

    return pd.DataFrame(rows)


def generate_usage_trend(account_ids: list[str], seed: int = 42, n_cycles: int = 6) -> pd.DataFrame:
    """
    Per-cycle usage trend for CYCLICAL meters only, over the last n_cycles
    billing cycles. Cycle length is account-specific (Monthly/Quarterly/
    Half-Yearly/Annual), so "Cycle -5 .. Cycle 0" is relative to each
    account's own billing calendar, not a shared calendar month.
    """
    rng = np.random.default_rng(seed + 3)
    snapshot = generate_usage_snapshot(account_ids, seed=seed)
    cyclical = snapshot[snapshot["meter_type"] == "cyclical"]

    rows = []
    for _, r in cyclical.iterrows():
        # Walk backward from current usage with mild random variation per cycle,
        # plus a slight upward drift (most accounts grow usage over time).
        base = r["usage"]
        cycle_usages = [base]
        for _ in range(n_cycles - 1):
            drift = rng.normal(-0.04, 0.12)  # earlier cycles tend slightly lower
            prev = cycle_usages[-1] * (1 + drift)
            cycle_usages.append(max(0, prev))
        cycle_usages = list(reversed(cycle_usages))  # oldest -> newest

        for i, usage_val in enumerate(cycle_usages):
            cycle_label = f"Cycle {-(n_cycles - 1 - i)}" if i < n_cycles - 1 else "Current Cycle"
            rows.append({
                "account_id": r["account_id"], "meter": r["meter"],
                "billing_cycle": r["billing_cycle"], "module": r["module"],
                "cycle_index": i - (n_cycles - 1),  # -5 .. 0
                "cycle_label": cycle_label,
                "usage": round(usage_val, 0),
                "limit": r["limit"],
                "utilization_pct": round(usage_val / r["limit"] * 100, 1) if r["limit"] else 0,
            })

    return pd.DataFrame(rows)


if __name__ == "__main__":
    test_ids = [f"ACC-{1000+i}" for i in range(10)]
    snap = generate_usage_snapshot(test_ids)
    trend = generate_usage_trend(test_ids)
    print(snap.head(15))
    print()
    print(trend.head(15))