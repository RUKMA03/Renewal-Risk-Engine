# Security Notes

This is a public demo app with no login and no real customer data, so the
threat model is intentionally small — but I went through it deliberately
rather than assuming "small app = no risk." Documenting it here both for
transparency and because thinking through this is itself part of the
product/engineering exercise.

## Data exposure

- **No real data anywhere.** All account data is synthetically generated at
  runtime (`data_generator.py`). There is no database, no file storage, and
  no way for this app to leak real customer information, because none
  exists in it.
- **No secrets.** No API keys, tokens, or credentials are used or stored.
  Nothing to leak via a misconfigured `.env` or committed secret.
- **No user accounts, sessions, or auth.** Nothing to hijack.

## Input handling

- The only user inputs are a bounded slider (account count) and a bounded
  number input (seed) — both clamped at the **widget level** (Streamlit
  enforces `min_value`/`max_value`) **and again in code**
  (`load_scored_data()` re-clamps before use). This is deliberate
  defense-in-depth: if the calling code ever changes, the bounds still hold.
- There is **no free-text user input anywhere** in this app, which rules
  out most injection classes (SQL injection, XSS via text fields, prompt
  injection, etc.) by construction, not by sanitization.

## HTML rendering

- The app uses **zero instances of `unsafe_allow_html=True`.** An earlier
  draft used it to render a styled score card; I removed it and replaced it
  with native `st.metric`/`st.caption` components. The data going into that
  HTML was self-generated and safe today, but the pattern itself is a
  liability the moment a real, less-trusted data source (e.g. a live CRM
  import, an editable company name field) gets plugged in later. Removing
  the pattern entirely is safer than trusting today's data to stay
  representative of tomorrow's.

## Dependencies

- `requirements.txt` pins **exact versions**, not open ranges, so a future
  dependency release can't silently change deployed behavior.
- Checked pinned `streamlit==1.58.0` against current public advisories as of
  June 2026:
  - The SSRF (NTLM credential exposure) and path traversal advisories
    affecting older Streamlit versions are **Windows-host-only** —
    Streamlit Community Cloud runs on Linux, so this doesn't apply to the
    deployed app regardless.
  - The arbitrary file-upload vulnerability reported in early 2025 required
    a file-upload feature; this app has no `st.file_uploader` anywhere, so
    that class of attack has no surface here.
  - 1.58.0 is current and includes its own listed security patch.

## Resource usage / availability

- Dataset size is capped (max 1,000 simulated accounts) so the public demo
  can't be pushed into expensive or slow reruns.
- `@st.cache_data` is used so repeated requests with the same
  parameters don't regenerate data unnecessarily.

## What I'd add if this were a real production tool (not a portfolio demo)

- Auth + role-based access (a CSM should only see their own book of
  business, not the whole portfolio)
- Audit logging of who viewed/acted on which account
- Real data would need encryption at rest and in transit, and a data
  retention/deletion policy
- Rate limiting at the infra layer, not just UI-level bounds
- Dependency vulnerability scanning in CI (e.g. `pip-audit` or Dependabot)
  rather than a manual one-time check
