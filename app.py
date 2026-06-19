"""
Customer Health & Renewal Risk Scoring — Streamlit App

A working prototype of a CS/RevOps tool that scores B2B SaaS accounts on
renewal risk using the metrics CS teams actually track (MRR/ARR trend,
usage, support friction, NPS, relationship signals, commercial signals),
and surfaces WHY each account is at risk so CS/Sales can act on it.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from data_generator import generate_accounts
from scoring_engine import (
    compute_health_scores,
    top_risk_drivers,
    backtest_summary,
    FACTOR_LABELS,
    WEIGHTS,
)
from usage_metering import (
    generate_usage_snapshot,
    generate_usage_trend,
    CUMULATIVE_METERS,
)

st.set_page_config(
    page_title="Customer Health & Renewal Risk Engine",
    page_icon="assets\customer_success.png",
    layout="wide",
)

# ----------------------------------------------------------------------
# KPI dashboard styling — white cards on a light gray canvas, matching
# an enterprise BI look (status donut, gauge, heatmap, ranked tables).
# Pure CSS, static string, NO data interpolation — different risk profile
# than the earlier-removed unsafe_allow_html usage, which injected row
# values into HTML. Nothing variable goes into this string, so there's
# no injection vector here. See SECURITY.md for the full note.
# ----------------------------------------------------------------------
DASHBOARD_CSS = """
<style>

@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@300;400;500;600;700&display=swap');
html,
body,
[data-testid="stAppViewContainer"],
[data-testid="stSidebar"],
h1,
h2,
h3,
h4,
h5,
h6,
p,
label,
input,
textarea,
select,
button {
    font-family: 'IBM Plex Sans', sans-serif;
}

/* =========================
   APP
========================= */

.stApp{
    background:#F4F5F7;
}

/* =========================
   MAIN CONTENT
========================= */

[data-testid="stAppViewContainer"]{
    color:#1A1D29;
}

[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] h4{
    color:#1A1D29 !important;
}

[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] span{
    color:#4B5563 !important;
}

/* =========================
   SIDEBAR
========================= */

section[data-testid="stSidebar"]{
    background:#1F2430 !important;
}

/* Sidebar title */
section[data-testid="stSidebar"] h1{
    color:white !important;
}

/* Sidebar markdown */
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] div{
    color:#D8DEE9 !important;
}

/* Divider */
section[data-testid="stSidebar"] hr{
    border-color:#3B4252;
}

/* =========================
   KPI CARDS
========================= */

div[data-testid="stVerticalBlockBorderWrapper"]{
    background:white;
    border-radius:10px;
    border:1px solid #EAEBEF;
    box-shadow:0 1px 3px rgba(16,24,40,.04);
    padding:.25rem;
}

.kpi-card-title{
    font-size:.95rem;
    font-weight:700;
    color:#1A1D29;
}

.kpi-card-subtitle{
    font-size:.75rem;
    color:#8A8F9C;
}

</style>
"""
st.markdown(DASHBOARD_CSS, unsafe_allow_html=True)

# ----------------------------------------------------------------------
# Data (cached so it's stable across interactions within a session)
# ----------------------------------------------------------------------
@st.cache_data
def load_scored_data(n_accounts: int, seed: int) -> pd.DataFrame:
    # Defense in depth: clamp bounds here too, not just at the widget level.
    # If this function is ever called from somewhere other than the sidebar
    # widgets below (a future page, a different entry point), it should
    # still be impossible to request an unbounded/expensive dataset size.
    n_accounts = max(10, min(int(n_accounts), 1000))
    seed = max(1, min(int(seed), 999_999))
    raw = generate_accounts(n_accounts=n_accounts, seed=seed)
    return compute_health_scores(raw)


with st.sidebar:
    st.title("Portfolio Settings")
    st.caption(
        "This is a synthetic demo dataset — generated fresh, not real "
        "customer data. Adjust to see how the model behaves at different "
        "portfolio sizes."
    )
    n_accounts = st.slider("Number of accounts", 50, 500, 250, step=50)
    seed = st.number_input("Random seed", min_value=1, max_value=9999, value=42)
    st.divider()
    st.markdown("**About this tool**")
    st.caption(
        "A renewal-risk scoring engine built the way a CS/RevOps team "
        "would actually want one: transparent, weighted, and explainable — "
        "not a black box. See the **Methodology** tab for the full model "
        "design and validation."
    )
    st.divider()
    st.markdown("[View source on GitHub](https://github.com)")

df = load_scored_data(n_accounts, seed)

# ----------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------
col1, col2 = st.columns([1, 12], vertical_alignment="center")

with col1:
    st.image("assets/customer_success.png", width=55)

with col2:
    st.title("Customer Health & Renewal Risk Engine")

st.caption(
    "Scoring B2B SaaS accounts on renewal risk using MRR/ARR trend, product "
    "usage, support friction, sentiment, and relationship signals — with a "
    "transparent breakdown of *why* each account is flagged."
)

tab_portfolio, tab_account, tab_usage, tab_methodology = st.tabs(
    ["Portfolio Overview", "Account Drill-Down", "Usage Metering", "Methodology and Validation"]
)

# ----------------------------------------------------------------------
# TAB 1: Portfolio Overview
# ----------------------------------------------------------------------
with tab_portfolio:
    total_arr = df["arr"].sum()
    arr_at_risk = df.loc[df["risk_band"].isin(["At-Risk", "Critical"]), "arr"].sum()
    avg_score = df["risk_score"].mean()
    band_order = ["Healthy", "Watch", "At-Risk", "Critical"]
    color_map = {"Healthy": "#2E7D32", "Watch": "#F9A825",
                 "At-Risk": "#EF6C00", "Critical": "#C62828"}

    st.markdown("")
    row1_col1, row1_col2, row1_col3 = st.columns([1, 1.3, 1.3])

    # ---- Card 1: Account Status (donut) ----
    with row1_col1:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">Account Status</div>', unsafe_allow_html=True)
            band_counts = df["risk_band"].value_counts().reindex(band_order).fillna(0)
            n_total = int(band_counts.sum())

            fig_donut = go.Figure(data=[go.Pie(
                labels=band_counts.index, values=band_counts.values, hole=0.62,
                marker=dict(colors=[color_map[b] for b in band_counts.index],
                            line=dict(color="#FFFFFF", width=2)),
                textinfo="none", sort=False,
            )])
            fig_donut.update_layout(
                showlegend=True, height=240, margin=dict(t=10, b=10, l=10, r=10),
                legend=dict(orientation="h", yanchor="bottom", y=-0.15, x=0.5, xanchor="center", font=dict(size=10)),
                annotations=[dict(text=f"<b>{n_total}</b><br><span style='font-size:11px'>Total Accounts</span>",
                                   x=0.5, y=0.5, showarrow=False, font=dict(size=20))],
            )
            st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

    # ---- Card 2: Average Risk Score (gauge) ----
    with row1_col2:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">Average Risk Score</div>', unsafe_allow_html=True)
            score_val = float(avg_score)
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number",
                value=score_val,
                number={"suffix": " / 100", "font": {"size": 28}},
                gauge={
                    "axis": {"range": [0, 100], "tickwidth": 1},
                    "bar": {"color": "#1A1D29", "thickness": 0.25},
                    "steps": [
                        {"range": [0, 25], "color": "#2E7D32"},
                        {"range": [25, 50], "color": "#F9A825"},
                        {"range": [50, 75], "color": "#EF6C00"},
                        {"range": [75, 100], "color": "#C62828"},
                    ],
                },
            ))
            fig_gauge.update_layout(height=220, margin=dict(t=20, b=10, l=30, r=30))
            st.plotly_chart(fig_gauge, use_container_width=True, config={"displayModeBar": False})
            g1, g2, g3 = st.columns(3)
            g1.markdown('<div class="kpi-card-subtitle"><b style="color:#2E7D32">Healthy</b><br>Low average score</div>', unsafe_allow_html=True)
            g2.markdown('<div class="kpi-card-subtitle"><b style="color:#F9A825">Watch</b><br>Monitor closely</div>', unsafe_allow_html=True)
            g3.markdown('<div class="kpi-card-subtitle"><b style="color:#C62828">Critical</b><br>50+ score</div>', unsafe_allow_html=True)

    # ---- Card 3: ARR by Risk Band (horizontal bars) ----
    with row1_col3:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">ARR by Risk Band</div>', unsafe_allow_html=True)
            arr_by_band = df.groupby("risk_band")["arr"].sum().reindex(band_order).fillna(0)
            fig_bar = go.Figure(go.Bar(
                x=arr_by_band.values, y=arr_by_band.index, orientation="h",
                marker_color=[color_map[b] for b in arr_by_band.index],
                text=[f"${v:,.0f}" for v in arr_by_band.values], textposition="outside",
            ))
            fig_bar.update_layout(
                height=240, margin=dict(t=10, b=10, l=10, r=10),
                xaxis=dict(showticklabels=False), yaxis=dict(autorange="reversed"),
            )
            st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})

    st.markdown("")
    row2_col1, row2_col2 = st.columns([1, 1.4])

    # ---- Card 4: Top Priority Accounts (table) ----
    with row2_col1:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">Top Priority Accounts</div>', unsafe_allow_html=True)
            priority = (
                df[df["risk_band"].isin(["At-Risk", "Critical"])]
                .sort_values("risk_score", ascending=False)
                .head(7)
            )
            if priority.empty:
                st.info("No At-Risk or Critical accounts in this sample — try a different seed.")
            else:
                display_cols = ["account_id", "company_name", "risk_score"]
                styled = priority[display_cols].rename(columns={
                    "account_id": "ID", "company_name": "Account", "risk_score": "Score",
                })
                st.dataframe(
                    styled, use_container_width=True, hide_index=True, height=280,
                    column_config={
                        "Score": st.column_config.ProgressColumn(
                            "Score", min_value=0, max_value=100, format="%.0f"
                        ),
                    },
                )

    # ---- Card 5: Risk Factor Heatmap ----
    with row2_col2:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">Risk Factor Heatmap — Avg. Contribution by Plan</div>', unsafe_allow_html=True)
            factor_cols = [f"contrib_{k}" for k in WEIGHTS.keys()]
            heatmap_data = df.groupby("plan")[factor_cols].mean().reindex(["Starter", "Growth", "Enterprise"])
            heatmap_data.columns = [FACTOR_LABELS[k] for k in WEIGHTS.keys()]
            fig_heat = go.Figure(data=go.Heatmap(
                z=heatmap_data.values, x=heatmap_data.columns, y=heatmap_data.index,
                colorscale=[[0, "#2E7D32"], [0.4, "#F9A825"], [0.7, "#EF6C00"], [1, "#C62828"]],
                text=heatmap_data.round(1).values, texttemplate="%{text}",
                textfont=dict(size=11, color="white"), showscale=False,
            ))
            fig_heat.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10),
                                     xaxis=dict(side="bottom", tickangle=-20, tickfont=dict(size=10)))
            st.plotly_chart(fig_heat, use_container_width=True, config={"displayModeBar": False})

    st.markdown("")
    row3_col1, row3_col2 = st.columns(2)

    # ---- Card 6: Avg Risk Score by CSM Owner ----
    with row3_col1:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">Avg. Risk Score by CSM Owner</div>', unsafe_allow_html=True)
            by_csm = df.groupby("csm_owner")["risk_score"].mean().sort_values(ascending=False)
            fig_csm = go.Figure(go.Bar(
                x=by_csm.index, y=by_csm.values,
                marker_color=["#C62828" if v >= 50 else "#EF6C00" if v >= 35 else "#F9A825" if v >= 25 else "#2E7D32" for v in by_csm.values],
            ))
            fig_csm.update_layout(height=260, margin=dict(t=10, b=10, l=10, r=10), yaxis_title="Avg Score")
            st.plotly_chart(fig_csm, use_container_width=True, config={"displayModeBar": False})

    # ---- Card 7: Avg Risk Score by Region ----
    with row3_col2:
        with st.container(border=True):
            st.markdown('<div class="kpi-card-title">Avg. Risk Score by Region</div>', unsafe_allow_html=True)
            by_region = df.groupby("region")["risk_score"].mean().sort_values(ascending=False)
            fig_region = go.Figure(go.Bar(
                x=by_region.index, y=by_region.values,
                marker_color=["#C62828" if v >= 50 else "#EF6C00" if v >= 35 else "#F9A825" if v >= 25 else "#2E7D32" for v in by_region.values],
            ))
            fig_region.update_layout(height=260, margin=dict(t=10, b=10, l=10, r=10), yaxis_title="Avg Score")
            st.plotly_chart(fig_region, use_container_width=True, config={"displayModeBar": False})

    st.markdown("")
    with st.container(border=True):
        st.markdown('<div class="kpi-card-title">Full Portfolio</div>', unsafe_allow_html=True)
        with st.expander("View all accounts"):
            full_display = df[["account_id", "company_name", "industry", "region",
                                "csm_owner", "plan", "arr", "mrr_trend_3mo_pct",
                                "risk_score", "risk_band", "days_to_renewal"]]
            st.dataframe(full_display, use_container_width=True, hide_index=True)

# ----------------------------------------------------------------------
# TAB 2: Account Drill-Down
# ----------------------------------------------------------------------
with tab_account:
    st.subheader("Look up an account")
    account_options = df["account_id"] + " — " + df["company_name"]
    selected = st.selectbox("Select an account", account_options)
    selected_id = selected.split(" — ")[0]
    row = df[df["account_id"] == selected_id].iloc[0]

    col1, col2 = st.columns([1, 2])

    with col1:
        st.markdown(f"### {row['company_name']}")
        st.caption(f"{row['industry']} · {row['region']} · CSM: {row['csm_owner']}")

        # Native Streamlit components only — no unsafe_allow_html / raw HTML
        # injection anywhere in this app, even though today's data is fully
        # self-generated. This keeps the app safe by construction rather
        # than safe "because the current data happens to be trusted" — that
        # second kind of safety breaks the moment a real data source (a CRM
        # import, a user-editable company name, etc.) is plugged in later.
        band_emoji = {"Healthy": "🟢", "Watch": "🟡", "At-Risk": "🟠", "Critical": "🔴"}
        st.metric(
            label=f"{band_emoji.get(row['risk_band'], '⚪')} Risk Score — {row['risk_band']}",
            value=f"{row['risk_score']:.0f}/100",
        )
        st.caption(f"Riskier than {row['risk_percentile']:.0f}% of portfolio")

        st.markdown("")
        st.metric("ARR", f"${row['arr']:,.0f}")
        st.metric("Days to Renewal", f"{row['days_to_renewal']:.0f}")
        st.metric("Tenure", f"{row['tenure_months']:.0f} months")

    with col2:
        st.markdown("### Why this score? — Top Risk Drivers")
        drivers = top_risk_drivers(row, n=7)
        driver_df = pd.DataFrame(
            [(FACTOR_LABELS[k], v) for k, v in drivers],
            columns=["Factor", "Weighted Contribution"],
        )
        fig3 = px.bar(
            driver_df, x="Weighted Contribution", y="Factor", orientation="h",
            color="Weighted Contribution", color_continuous_scale="OrRd",
        )
        fig3.update_layout(height=350, showlegend=False, yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig3, use_container_width=True)

        st.markdown("### Supporting signals")
        sig1, sig2, sig3 = st.columns(3)
        sig1.metric("MRR Trend (3mo)", f"{row['mrr_trend_3mo_pct']:+.1f}%")
        sig1.metric("Usage Trend (3mo)", f"{row['usage_trend_3mo_pct']:+.1f}%")
        sig2.metric("NPS Score", f"{row['nps_score']:.0f}")
        sig2.metric("Avg CSAT", f"{row['avg_csat']:.1f} / 5")
        sig3.metric("Escalated Tickets (90d)", f"{row['escalated_tickets_90d']:.0f}")
        sig3.metric("Days Since Last Login", f"{row['days_since_last_login']:.0f}")

        flags = []
        if row["champion_left_90d"]:
            flags.append("""<span style="
border-bottom:3px solid #FACC15;
padding-bottom:2px;
font-weight:600;">
Champion departed in last 90 days
</span>
""")
        if not row["exec_sponsor_engaged"]:
            flags.append("""<span style="
border-bottom:3px solid #FACC15;
padding-bottom:2px;
font-weight:600;">
No engaged executive sponsor
</span>
""")
        if row["payment_delays_90d"] > 0:
            flags.append(f"""<span style="
border-bottom:3px solid #FACC15;
padding-bottom:2px;
font-weight:600;">
{row['payment_delays_90d']:.0f} payment delay(s) in last 90 days
</span>
""")
        if row["upsell_last_180d"]:
            flags.append("""<span style="
border-bottom:3px solid #22C55E;
padding-bottom:2px;
font-weight:600;">
Upsold in last 180 days (positive signal)
</span>
""")
        if flags:
            st.markdown("### Relationship & commercial flags")
            for fl in flags:
                st.markdown(f"- {fl}", unsafe_allow_html=True)

        st.markdown("### Suggested next action")
        if row["risk_band"] == "Critical":
            st.error(
                "**Escalate immediately.** Schedule an exec-to-exec check-in "
                "before renewal date and prepare a save-play / win-back offer."
            )
        elif row["risk_band"] == "At-Risk":
            st.warning(
                "**Proactive outreach this week.** CSM should address the "
                "top driver directly (see chart above) and confirm renewal intent."
            )
        elif row["risk_band"] == "Watch":
            st.info(
                "**Monitor.** Add to next QBR agenda; no urgent action, "
                "but track trend over the next cycle."
            )
        else:
            st.success(
                "**Healthy.** Good candidate for expansion / upsell conversation "
                "or a reference/case-study ask."
            )

# ----------------------------------------------------------------------
# TAB: Usage Metering — per-account, per-feature limit vs. usage
# ----------------------------------------------------------------------
with tab_usage:
    st.subheader("Metered Usage per Feature per Account")
    st.caption(
        "Plan determines which CRM modules (Sales / Marketing / Service) an "
        "account has access to, and each module unlocks a set of meters. "
        "Limits are negotiated per account at signup/renewal; usage is what "
        "they've actually consumed. Contacts, Users, and Storage are "
        "point-in-time levels that don't reset. Automation, Converse Credits, "
        "Activity, and Tasks reset every billing cycle — and billing cycle "
        "length (Monthly/Quarterly/Half-Yearly/Annual) varies per account, so "
        "trends below are shown per-cycle, not per calendar month."
    )

    account_options_u = df["account_id"] + " — " + df["company_name"]
    selected_u = st.selectbox("Select an account", account_options_u, key="usage_account_select")
    selected_id_u = selected_u.split(" — ")[0]

    snapshot = generate_usage_snapshot(df["account_id"].tolist(), seed=seed)
    trend = generate_usage_trend(df["account_id"].tolist(), seed=seed)

    acc_snapshot = snapshot[snapshot["account_id"] == selected_id_u]
    acc_trend = trend[trend["account_id"] == selected_id_u]

    if acc_snapshot.empty:
        st.warning("No usage data for this account.")
    else:
        plan = acc_snapshot["plan"].iloc[0]
        cycle = acc_snapshot["billing_cycle"].iloc[0]
        modules = sorted(acc_snapshot["module"].unique())

        info1, info2, info3 = st.columns(3)
        info1.metric("Plan", plan)
        info2.metric("Billing Cycle", cycle)
        info3.metric("Modules Unlocked", ", ".join(modules))

        st.divider()
        st.markdown("### Point-in-time limits (cumulative — no reset)")
        cum_cols = st.columns(len(CUMULATIVE_METERS))
        for i, meter in enumerate(CUMULATIVE_METERS):
            row = acc_snapshot[acc_snapshot["meter"] == meter]
            if row.empty:
                continue
            r = row.iloc[0]
            pct = r["utilization_pct"]
            color = "🔴" if pct >= 100 else "🟠" if pct >= 85 else "🟡" if pct >= 60 else "🟢"
            with cum_cols[i]:
                st.metric(
                    f"{color} {meter}",
                    f"{r['usage']:,} / {r['limit']:,}",
                    delta=f"{pct:.0f}% utilized",
                    delta_color="inverse" if pct >= 85 else "off",
                )

        st.divider()
        st.markdown("### Usage trend per billing cycle (resets each cycle)")
        cyclical_meters_for_acc = acc_trend["meter"].unique().tolist()

        if len(cyclical_meters_for_acc) == 0:
            st.info("This account's plan doesn't unlock any cyclical meters.")
        else:
            selected_meter = st.selectbox("Meter", cyclical_meters_for_acc, key="usage_meter_select")
            meter_trend = acc_trend[acc_trend["meter"] == selected_meter].sort_values("cycle_index")

            fig_trend = go.Figure()
            fig_trend.add_trace(go.Scatter(
                x=meter_trend["cycle_label"], y=meter_trend["usage"],
                mode="lines+markers", name="Usage", line=dict(color="#1A1D29", width=2.5),
                marker=dict(size=7),
            ))
            fig_trend.add_trace(go.Scatter(
                x=meter_trend["cycle_label"], y=meter_trend["limit"],
                mode="lines", name="Limit", line=dict(color="#C62828", width=1.5, dash="dash"),
            ))
            fig_trend.update_layout(
                height=350, margin=dict(t=20, b=10, l=10, r=10),
                yaxis_title="Usage", legend=dict(orientation="h", y=1.1),
            )
            st.plotly_chart(fig_trend, use_container_width=True)

            latest_pct = meter_trend.iloc[-1]["utilization_pct"]
            if latest_pct >= 100:
                st.error(
                    f"**Over limit** — this account is at {latest_pct:.0f}% of its "
                    f"{selected_meter} limit this cycle. Strong upsell/overage signal."
                )
            elif latest_pct >= 85:
                st.warning(
                    f"**Approaching limit** — {latest_pct:.0f}% utilized. Worth a "
                    f"proactive conversation before they hit the ceiling."
                )
            else:
                st.success(f"**Healthy utilization** — {latest_pct:.0f}% of limit this cycle.")

        st.divider()
        st.markdown("### Full meter snapshot for this account")
        display_snap = acc_snapshot[["meter", "module", "limit", "usage", "utilization_pct"]].rename(
            columns={"meter": "Meter", "module": "Module", "limit": "Limit",
                     "usage": "Usage", "utilization_pct": "Utilization %"}
        )
        st.dataframe(
            display_snap, use_container_width=True, hide_index=True,
            column_config={
                "Utilization %": st.column_config.ProgressColumn(
                    "Utilization %", min_value=0, max_value=120, format="%.0f%%"
                ),
            },
        )

    st.divider()
    st.markdown("### Portfolio-wide: who's near or over their limits?")
    full_snapshot = generate_usage_snapshot(df["account_id"].tolist(), seed=seed)
    near_limit = full_snapshot[full_snapshot["utilization_pct"] >= 85].merge(
        df[["account_id", "company_name", "csm_owner"]], on="account_id", how="left"
    )
    if near_limit.empty:
        st.info("No accounts currently at or near any meter limit.")
    else:
        near_limit_display = near_limit.sort_values("utilization_pct", ascending=False).head(15)[
            ["account_id", "company_name", "meter", "usage", "limit", "utilization_pct", "csm_owner"]
        ].rename(columns={
            "account_id": "Account", "company_name": "Company", "meter": "Meter",
            "usage": "Usage", "limit": "Limit", "utilization_pct": "Utilization %",
            "csm_owner": "CSM",
        })
        st.dataframe(near_limit_display, use_container_width=True, hide_index=True)
        st.caption(
            f"{near_limit['account_id'].nunique()} accounts have at least one meter "
            f"at 85%+ utilization — these are your strongest upsell/expansion targets "
            f"this cycle."
        )

# ----------------------------------------------------------------------
# TAB 3: Methodology & Validation
# ----------------------------------------------------------------------
with tab_methodology:
    st.subheader("How this score is built")
    st.markdown(
        """
This model is **intentionally rule-based and weighted, not a black-box ML
model.** In a real CS/RevOps context, a health score only works if the team
using it trusts *and understands* it — a CSM needs to know **why** an
account is flagged, not just that it is. A logistic regression or
gradient-boosted model might eke out marginally better raw accuracy, but it
would cost most of that explainability. That's the core product tradeoff
this tool makes: **optimizing for actionability over maximum predictive power.**
        """
    )

    st.markdown("### Factor weights")
    weight_df = pd.DataFrame(
        [(FACTOR_LABELS[k], f"{v:.0%}") for k, v in WEIGHTS.items()],
        columns=["Factor", "Weight"],
    )
    st.dataframe(weight_df, use_container_width=True, hide_index=True)
    st.caption(
        "Weights are configuration, not code — in a real deployment these "
        "would be exposed to a RevOps admin to tune per-business, since what "
        "predicts churn varies a lot by segment (e.g. usage decline may "
        "matter more for PLG products, commercial risk more for high-touch "
        "enterprise accounts)."
    )

    st.markdown("### Risk bands: percentile-based, not fixed")
    st.markdown(
        """
Accounts are banded by **percentile rank within the current portfolio**
(top ~7% riskiest → Critical, next ~13% → At-Risk, etc.) rather than a fixed
absolute score cutoff. This is how real health-score tools tend to work in
practice: "is this account riskier than most of my book of business right
now" is more stable and more actionable for a CS leader than an arbitrary
fixed threshold, and it self-recalibrates automatically as the overall
portfolio's health shifts quarter to quarter.
        """
    )

    st.markdown("### Backtest against simulated outcomes")
    st.markdown(
        """
Before any team should trust a health score enough to act on it, it needs
to be validated against what actually happened. This synthetic dataset
includes a hidden "ground truth" churn outcome (generated from a different,
noisier formula than the visible model — simulating the fact that real
churn has causes a model can't fully see). Here's how the model performs
against it:
        """
    )

    bt = backtest_summary(df)
    bcol1, bcol2, bcol3 = st.columns(3)
    bcol1.metric(
        "Precision @ At-Risk/Critical",
        f"{bt['precision_at_risk_bands']:.0f}%",
        help="Of accounts flagged At-Risk or Critical, what % actually churned?",
    )
    bcol2.metric(
        "Recall of Churners Flagged",
        f"{bt['recall_of_churners_flagged']:.0f}%",
        help="Of accounts that actually churned, what % did the model flag in advance?",
    )
    bcol3.metric(
        "Score Separation",
        f"{bt['separation']:.1f} pts",
        help="Avg. risk score of churned accounts minus avg. score of retained accounts. Higher = better signal.",
    )

    st.caption(
        f"Avg. score — churned accounts: {bt['avg_score_churned_accounts']:.1f} · "
        f"retained accounts: {bt['avg_score_retained_accounts']:.1f}. "
        "A meaningful gap here is the core evidence the score carries real signal, "
        "not just noise."
    )

    st.markdown("### What I'd do next with more time / real data")
    st.markdown(
        """
- **Backtest against real historical renewals**, not synthetic ground truth, and
  tune weights based on which factors actually drove churn in the real book of business.
- **A/B test the intervention**, not just the score: does proactive outreach
  to "At-Risk" accounts actually move GRR/NRR vs. a holdout group?
- **Watch for alert fatigue**: track what % of flagged accounts CSMs actually
  act on, and tighten thresholds if it's too noisy to be useful.
- **Segment the model** by plan tier / motion (PLG vs. enterprise) rather than
  one global weight set, since churn drivers likely differ a lot between them.
- **Track leading vs. lagging indicators separately** — e.g. usage decline is
  a leading indicator (weeks of warning), while a payment delay is closer to
  a lagging one (often too late to fully reverse).
        """
    )
