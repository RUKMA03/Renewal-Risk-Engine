# PRD: Customer Health & Renewal Risk Scoring Engine

**Author:** [Your Name] · **Status:** Prototype / Demo · **Last updated:** June 2026

---

## 1. Problem

CS and Sales teams typically find out an account is at risk of churning
**too late** — usually at the QBR, or worse, at the renewal conversation
itself. The signals that predict churn (usage decline, support escalations,
sentiment drops, champion turnover) are scattered across product analytics,
the support tool, and the CRM, and nobody is synthesizing them into a single,
trusted view *before* the renewal date arrives.

**Why this matters in revenue terms:** for a SaaS business, a few points of
GRR (Gross Revenue Retention) lost to preventable churn is often larger than
the entire cost of the CS team trying to prevent it. Catching risk 60-90
days earlier turns a "save" into a much easier conversation than a
last-minute one.

## 2. Goal

Give CS/RevOps a single, **explainable** risk score per account — built from
the metrics they already track (MRR/ARR trend, usage, support, NPS,
relationship signals) — that surfaces *which* accounts to prioritize this
week and *why*, so outreach happens early enough to matter.

**Explicit non-goal:** this is not trying to be the most statistically
accurate churn-prediction model possible. It's optimizing for a CSM to look
at a score and immediately understand and trust the "why" — see
Methodology for the reasoning behind that tradeoff.

## 3. Target users

- **CSM (primary):** needs to know which of their accounts to call this
  week, and what to say when they do.
- **CS/RevOps Leader (secondary):** needs portfolio-level visibility — total
  ARR at risk, trends by segment/CSM, to staff and prioritize the team.
- **Sales/Account Exec (tertiary):** wants visibility ahead of renewal
  conversations and upsell timing.

## 4. Scope (v1, this prototype)

**In scope:**
- Weighted risk score (0–100) per account across 7 factors: usage decline,
  revenue contraction, support friction, sentiment, relationship risk,
  commercial risk, renewal proximity
- Per-account explainability: top risk drivers + suggested next action
- Portfolio dashboard: ARR at risk, accounts by band, prioritized action list
- Model validation against backtested outcomes (precision/recall, score
  separation)

**Out of scope (v1):**
- Live CRM/product-analytics integrations (this prototype uses realistic
  synthetic data — see Methodology)
- Automated alerting/Slack notifications (noted as a "next" item)
- Per-segment model tuning (flagged as a clear v2 extension)

## 5. Success metrics (how I'd measure this in production)

| Metric | What it tells us |
|---|---|
| **GRR / NRR lift** (primary) | Did proactive flagging actually reduce churn vs. a holdout group? |
| **Time-to-intervention** | Days between risk flag and first CSM outreach — are people acting on it? |
| **Precision @ At-Risk/Critical** | Of accounts flagged, what % actually needed intervention? (avoid crying wolf) |
| **Recall of churners** | Of accounts that churned, what % did we flag in advance? |
| **Alert fatigue rate** | % of flagged accounts CSMs actually act on — if low, thresholds are too loose |

## 6. Key product tradeoff

**Explainable, weighted scoring vs. a black-box ML model.** A logistic
regression or gradient-boosted tree could likely outperform this on raw
accuracy. I chose the weighted/transparent approach because in this
workflow, trust and actionability are the bottleneck, not raw predictive
power — a CSM won't act on a score they can't explain to their manager or
to the customer's champion. This is a tradeoff I'd revisit with real data:
if the precision gap to an ML model were large enough, a hybrid (ML score +
auto-generated plain-language explanation) would be worth testing.

## 7. Validation approach

Built a synthetic dataset with a hidden "ground truth" churn outcome
(generated independently of the visible scoring model, with noise) to
backtest against — same logic as testing a model against real historical
renewals before trusting it. Current backtest: **~60% precision** and
**~55% recall** at the At-Risk/Critical threshold, with a meaningful score
separation between churned and retained accounts. See the app's
"Methodology & Validation" tab for live numbers and full reasoning.

## 8. What I'd do next with more time / real data

- Backtest against actual historical renewals, retune weights based on what
  really drove churn (not assumed weights)
- A/B test the *intervention*, not just the score — does earlier outreach
  measurably move GRR?
- Segment the model by plan tier/motion (PLG self-serve vs. high-touch
  enterprise likely have very different churn drivers)
- Add Slack/email alerting when an account crosses into At-Risk, with a
  configurable threshold to manage alert fatigue
- Expose factor weights to a RevOps admin as configuration, not code
