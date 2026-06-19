"""
Synthetic SaaS customer account data generator.

Simulates a realistic B2B SaaS customer base with the metrics CS/RevOps
teams actually track: MRR, ARR, GRR/NRR signals, product usage, support
tickets, NPS, and contract timelines. Churn outcome is generated from a
"ground truth" weighted formula plus noise, so the scoring model can later
be backtested against it (see scoring_engine.py).
"""

import numpy as np
import pandas as pd

RNG_SEED = 42

INDUSTRIES = ["SaaS/Tech", "Retail", "Healthcare", "Financial Services",
              "Manufacturing", "Education", "Media", "Logistics"]
PLANS = ["Starter", "Growth", "Enterprise"]
REGIONS = ["North America", "Europe", "APAC", "LATAM", "MEA"]
CSM_OWNERS = ["Aisha Khan", "Daniel Cho", "Priya Nair", "Marcus Lee",
              "Elena Petrova", "Tom Becker"]


def generate_accounts(n_accounts: int = 250, seed: int = RNG_SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    account_id = [f"ACC-{1000 + i}" for i in range(n_accounts)]
    company_names = [f"Customer {i+1}" for i in range(n_accounts)]

    plan = rng.choice(PLANS, size=n_accounts, p=[0.45, 0.35, 0.20])
    plan_base_mrr = {"Starter": 500, "Growth": 2500, "Enterprise": 12000}
    mrr = np.array([
        max(99, rng.normal(plan_base_mrr[p], plan_base_mrr[p] * 0.35))
        for p in plan
    ])

    # MRR trend over last 3 months as % change (negative = contraction)
    mrr_trend_3mo_pct = rng.normal(0, 12, size=n_accounts)

    arr = mrr * 12

    # Usage signals
    seat_count = np.maximum(1, (mrr / rng.uniform(40, 90, size=n_accounts)).astype(int))
    logins_per_week_per_seat = np.clip(rng.normal(4.5, 2.2, size=n_accounts), 0, None)
    feature_adoption_pct = np.clip(rng.normal(55, 25, size=n_accounts), 2, 100)
    days_since_last_login = np.clip(rng.exponential(6, size=n_accounts), 0, 120).astype(int)
    usage_trend_3mo_pct = rng.normal(0, 18, size=n_accounts)  # change in overall usage

    # Support signals
    support_tickets_90d = rng.poisson(2.2, size=n_accounts)
    escalated_tickets_90d = np.array([
        rng.binomial(t, 0.12) for t in support_tickets_90d
    ])
    avg_csat = np.clip(rng.normal(4.0, 0.9, size=n_accounts), 1, 5)

    # Relationship / sentiment signals
    nps_score = np.clip(rng.normal(30, 35, size=n_accounts), -100, 100).astype(int)
    exec_sponsor_engaged = rng.choice([1, 0], size=n_accounts, p=[0.55, 0.45])
    champion_left_90d = rng.choice([1, 0], size=n_accounts, p=[0.12, 0.88])

    # Commercial / contract signals
    days_to_renewal = rng.integers(5, 365, size=n_accounts)
    contract_length_months = rng.choice([12, 24, 36], size=n_accounts, p=[0.6, 0.3, 0.1])
    payment_delays_90d = rng.poisson(0.3, size=n_accounts)
    discount_pct_at_signup = rng.choice([0, 5, 10, 15, 20], size=n_accounts,
                                          p=[0.3, 0.25, 0.2, 0.15, 0.1])
    upsell_last_180d = rng.choice([1, 0], size=n_accounts, p=[0.18, 0.82])

    industry = rng.choice(INDUSTRIES, size=n_accounts)
    region = rng.choice(REGIONS, size=n_accounts)
    csm_owner = rng.choice(CSM_OWNERS, size=n_accounts)
    tenure_months = rng.integers(1, 60, size=n_accounts)

    df = pd.DataFrame({
        "account_id": account_id,
        "company_name": company_names,
        "industry": industry,
        "region": region,
        "csm_owner": csm_owner,
        "plan": plan,
        "tenure_months": tenure_months,
        "mrr": mrr.round(0),
        "arr": arr.round(0),
        "mrr_trend_3mo_pct": mrr_trend_3mo_pct.round(1),
        "seat_count": seat_count,
        "logins_per_week_per_seat": logins_per_week_per_seat.round(2),
        "feature_adoption_pct": feature_adoption_pct.round(1),
        "days_since_last_login": days_since_last_login,
        "usage_trend_3mo_pct": usage_trend_3mo_pct.round(1),
        "support_tickets_90d": support_tickets_90d,
        "escalated_tickets_90d": escalated_tickets_90d,
        "avg_csat": avg_csat.round(2),
        "nps_score": nps_score,
        "exec_sponsor_engaged": exec_sponsor_engaged,
        "champion_left_90d": champion_left_90d,
        "days_to_renewal": days_to_renewal,
        "contract_length_months": contract_length_months,
        "payment_delays_90d": payment_delays_90d,
        "discount_pct_at_signup": discount_pct_at_signup,
        "upsell_last_180d": upsell_last_180d,
    })

    df["churned"] = _generate_ground_truth_churn(df, rng)
    return df


def _generate_ground_truth_churn(df: pd.DataFrame, rng: np.random.Generator) -> np.ndarray:
    """
    Generates a 'ground truth' churn outcome from a hidden weighted formula
    plus random noise. This lets us later backtest the transparent scoring
    model in scoring_engine.py against realistic outcomes, the same way a
    CS team would validate a health score against actual renewal results.
    """
    risk_logit = (
        -0.04 * df["usage_trend_3mo_pct"]
        - 0.03 * df["mrr_trend_3mo_pct"]
        + 0.05 * df["days_since_last_login"]
        + 0.35 * df["escalated_tickets_90d"]
        - 0.015 * df["nps_score"]
        - 0.5 * df["exec_sponsor_engaged"]
        + 1.1 * df["champion_left_90d"]
        + 0.4 * df["payment_delays_90d"]
        - 0.6 * df["upsell_last_180d"]
        - 0.25 * df["avg_csat"]
        + rng.normal(0, 1.0, size=len(df))
    )
    prob = 1 / (1 + np.exp(-(risk_logit - risk_logit.mean()) / risk_logit.std()))
    return (prob > np.quantile(prob, 0.78)).astype(int)  # ~22% base churn rate


if __name__ == "__main__":
    data = generate_accounts()
    data.to_csv("accounts.csv", index=False)
    print(f"Generated {len(data)} accounts. Churn rate: {data['churned'].mean():.1%}")
    print(data.head())
