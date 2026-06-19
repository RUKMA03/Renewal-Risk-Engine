# 📊 Customer Health & Renewal Risk Scoring Engine

A working prototype of a CS/RevOps tool that scores B2B SaaS accounts on
**renewal risk** using the metrics CS teams actually track — MRR/ARR trend,
product usage, support friction, NPS, relationship signals, and commercial
risk — with a fully transparent breakdown of *why* each account is flagged.

**🔗 Live demo: [add your Streamlit Cloud link here after deploying]**

---

## Why this project

CS and RevOps teams usually find out an account is at risk **too late** —
at the QBR, or at the renewal call itself. This tool pulls the signals that
actually predict churn into a single, explainable score so CSMs know which
accounts to prioritize *and what to say* before the renewal date.

Built off real CS/RevOps concepts (MRR, ARR, GRR/NRR, account health) rather
than a generic toy dataset. Full reasoning on the product decisions is in
[`PRD.md`](./PRD.md).

## What it does

- **Portfolio dashboard** — total ARR at risk, accounts by risk band,
  prioritized weekly action list ranked by revenue impact
- **Account drill-down** — per-account risk score, top risk drivers
  (explainability, not a black box), and a suggested next action
- **Methodology & validation tab** — the model is backtested against
  simulated churn outcomes with precision/recall reported live in-app

## Key design decision

The scoring model is **deliberately rule-based and weighted, not a
black-box ML model.** A CSM needs to trust and understand *why* a score is
what it is in order to act on it — that explainability is worth more in
this workflow than squeezing out marginal extra accuracy from an opaque
model. Full reasoning in [`PRD.md`](./PRD.md) and the app's Methodology tab.

## Tech stack

- **Python** — data generation & scoring logic
- **Streamlit** — app/dashboard layer
- **Plotly** — charts
- **Pandas / NumPy** — data handling & model math

## Project structure

```
renewal-risk-engine/
├── app.py              # Streamlit app (3 tabs: portfolio, drill-down, methodology)
├── scoring_engine.py   # Core weighted risk scoring model + backtest validation
├── data_generator.py   # Synthetic but realistic B2B SaaS account dataset
├── requirements.txt
├── PRD.md              # 1-page PRD / case study write-up
├── SECURITY.md          # Threat model & security considerations
└── README.md
```

## Security

No real data, no auth, no secrets — but I still went through the threat
model deliberately rather than assuming a small app has no risk surface.
See [`SECURITY.md`](./SECURITY.md) for the full breakdown (input bounds,
HTML injection avoidance, pinned dependencies, what I'd add for production).

## Run it locally

```bash
git clone <this-repo-url>
cd renewal-risk-engine
pip install -r requirements.txt
streamlit run app.py
```

Opens at `http://localhost:8501`. The sidebar lets you regenerate the
synthetic dataset at different portfolio sizes/seeds to see how the model
behaves.

## Deploy your own copy (Streamlit Community Cloud, free)

1. Push this folder to a public GitHub repo
2. Go to [share.streamlit.io](https://share.streamlit.io) → sign in with
   GitHub → "New app"
3. Select your repo, set main file path to `app.py` → Deploy
4. You'll get a public `https://<something>.streamlit.app` link anyone can
   open, no login required

## Note on data

All data is **synthetically generated** (`data_generator.py`) — there is no
real customer data anywhere in this project. The generator creates
realistic account profiles and a separate "hidden" churn outcome so the
scoring model can be honestly backtested, the same way you'd validate a
model against real historical renewals before trusting it in production.

## What I'd build next

See the "What I'd do next" section in [`PRD.md`](./PRD.md) — covers
real-data backtesting, A/B testing the intervention (not just the score),
per-segment model tuning, and alerting.
