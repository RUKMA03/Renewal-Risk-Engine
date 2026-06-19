"""
Customer Health & Renewal Risk Scoring Engine.

Design philosophy (important for the PM write-up / interview talking points):

- DELIBERATELY rule-based + weighted, not a black-box ML model. CS and Sales
  leaders need to trust and act on a score, which means they need to see
  WHY an account is at risk, not just THAT it is. A logistic regression or
  gradient-boosted model could likely squeeze out a few more points of
  accuracy, but it would cost almost all of the explainability that makes
  this actionable day-to-day. This is a common real-world PM tradeoff:
  optimizing for "actionability" over "max predictive power."
- Each input is normalized to a 0-100 "risk contribution" so weights are
  comparable and the breakdown is human-readable.
- Weights are configurable (see WEIGHTS below) so this can be tuned per
  business without changing code - exactly how a real health-score config
  would be exposed to a RevOps admin.
"""

import numpy as np
import pandas as pd

# Relative importance of each risk factor. Must sum to 1.0.
# These are the kind of weights a CS Ops lead would tune based on what
# actually predicts churn in backtests (see backtest() below).
WEIGHTS = {
    "usage_decline": 0.20,        # usage_trend_3mo_pct + days_since_last_login
    "revenue_contraction": 0.15,  # mrr_trend_3mo_pct
    "support_friction": 0.15,     # escalated tickets + ticket volume + low CSAT
    "sentiment": 0.15,            # NPS score
    "relationship_risk": 0.15,    # exec sponsor engagement + champion departure
    "commercial_risk": 0.10,      # payment delays + no upsell
    "renewal_proximity": 0.10,    # days to renewal (urgency multiplier, not standalone risk)
}

RISK_BANDS = [
    (0, 25, "Healthy", "#2E7D32"),
    (25, 50, "Watch", "#F9A825"),
    (50, 75, "At-Risk", "#EF6C00"),
    (75, 101, "Critical", "#C62828"),
]  # kept for reference; bands are actually assigned via BAND_PERCENTILES below

# Risk bands are assigned by PERCENTILE WITHIN THE CURRENT PORTFOLIO, not a
# fixed absolute score. This mirrors how real health-score tools work in
# practice: "is this account riskier than most of my book of business right
# now" is a more stable, more actionable question for a CS leader than an
# arbitrary fixed threshold, and it self-recalibrates as the portfolio's
# overall health shifts quarter to quarter.
BAND_PERCENTILES = [
    (0.0, 0.55, "Healthy", "#2E7D32"),
    (0.55, 0.80, "Watch", "#F9A825"),
    (0.80, 0.93, "At-Risk", "#EF6C00"),
    (0.93, 1.0, "Critical", "#C62828"),
]


def _scale(series: pd.Series, low, high, invert=False) -> pd.Series:
    """Clip and scale a series to a 0-100 risk contribution."""
    clipped = series.clip(lower=low, upper=high)
    scaled = (clipped - low) / (high - low) * 100
    return 100 - scaled if invert else scaled


def compute_risk_factors(df: pd.DataFrame) -> pd.DataFrame:
    """Returns a DataFrame of 0-100 risk sub-scores per factor, per account."""
    f = pd.DataFrame(index=df.index)

    # Usage decline: falling usage trend + days since last login both bad
    usage_trend_risk = _scale(df["usage_trend_3mo_pct"], -35, 35, invert=True)
    inactivity_risk = _scale(df["days_since_last_login"], 0, 30)
    f["usage_decline"] = (0.6 * usage_trend_risk + 0.4 * inactivity_risk)

    # Revenue contraction
    f["revenue_contraction"] = _scale(df["mrr_trend_3mo_pct"], -25, 25, invert=True)

    # Support friction
    escalation_risk = _scale(df["escalated_tickets_90d"], 0, 3)
    volume_risk = _scale(df["support_tickets_90d"], 0, 6)
    csat_risk = _scale(df["avg_csat"], 2.5, 4.5, invert=True)
    f["support_friction"] = (0.5 * escalation_risk + 0.2 * volume_risk + 0.3 * csat_risk)

    # Sentiment
    f["sentiment"] = _scale(df["nps_score"], -20, 70, invert=True)

    # Relationship risk
    sponsor_risk = (1 - df["exec_sponsor_engaged"]) * 100
    champion_risk = df["champion_left_90d"] * 100
    f["relationship_risk"] = (0.5 * sponsor_risk + 0.5 * champion_risk)

    # Commercial risk
    payment_risk = _scale(df["payment_delays_90d"], 0, 2)
    no_upsell_risk = (1 - df["upsell_last_180d"]) * 100
    f["commercial_risk"] = (0.6 * payment_risk + 0.4 * no_upsell_risk)

    # Renewal proximity: closer renewal = higher urgency weight
    f["renewal_proximity"] = _scale(df["days_to_renewal"], 0, 120, invert=True)

    return f.round(1)


def compute_health_scores(df: pd.DataFrame) -> pd.DataFrame:
    """
    Main entry point. Takes raw account data, returns the original df with
    risk_score (0-100, higher = riskier), risk_band, and per-factor
    contribution columns appended.
    """
    factors = compute_risk_factors(df)

    risk_score = sum(factors[k] * w for k, w in WEIGHTS.items())
    result = df.copy()
    result["risk_score"] = risk_score.round(1)

    # Assign bands by percentile rank within this portfolio (see
    # BAND_PERCENTILES comment above for why).
    pct_rank = result["risk_score"].rank(pct=True)
    bands = []
    colors = []
    for p in pct_rank:
        for low, high, label, color in BAND_PERCENTILES:
            if low <= p <= high:
                bands.append(label)
                colors.append(color)
                break
    result["risk_band"] = bands
    result["risk_color"] = colors
    result["risk_percentile"] = (pct_rank * 100).round(0)

    # Weighted contribution (not raw factor score) -> what actually drove the score
    for k, w in WEIGHTS.items():
        result[f"contrib_{k}"] = (factors[k] * w).round(1)

    result["arr_at_risk"] = np.where(
        result["risk_band"].isin(["At-Risk", "Critical"]), result["arr"], 0
    )

    return result


def top_risk_drivers(row: pd.Series, n: int = 3) -> list[tuple[str, float]]:
    """Returns the top N risk factors (by weighted contribution) for one account."""
    contribs = {k: row[f"contrib_{k}"] for k in WEIGHTS.keys()}
    sorted_factors = sorted(contribs.items(), key=lambda x: x[1], reverse=True)
    return sorted_factors[:n]


FACTOR_LABELS = {
    "usage_decline": "Usage Decline",
    "revenue_contraction": "Revenue Contraction",
    "support_friction": "Support Friction",
    "sentiment": "Negative Sentiment (NPS)",
    "relationship_risk": "Relationship Risk",
    "commercial_risk": "Commercial Risk",
    "renewal_proximity": "Renewal Proximity",
}


def backtest_summary(df_scored: pd.DataFrame) -> dict:
    """
    Validates the scoring model against the ground-truth 'churned' outcome.
    This is the kind of validation a CS Ops / Data team would run before
    trusting a health score enough to act on it - and it's a strong thing
    to speak to in an interview: "I didn't just build a score, I backtested
    it against actual outcomes."
    """
    df = df_scored
    high_risk = df["risk_band"].isin(["At-Risk", "Critical"])

    precision = df.loc[high_risk, "churned"].mean() if high_risk.sum() > 0 else 0
    recall = df.loc[df["churned"] == 1, "risk_band"].isin(["At-Risk", "Critical"]).mean()

    # Simple AUC-like separation check: avg score of churned vs retained
    avg_score_churned = df.loc[df["churned"] == 1, "risk_score"].mean()
    avg_score_retained = df.loc[df["churned"] == 0, "risk_score"].mean()

    return {
        "precision_at_risk_bands": round(precision * 100, 1),
        "recall_of_churners_flagged": round(recall * 100, 1),
        "avg_score_churned_accounts": round(avg_score_churned, 1),
        "avg_score_retained_accounts": round(avg_score_retained, 1),
        "separation": round(avg_score_churned - avg_score_retained, 1),
    }
