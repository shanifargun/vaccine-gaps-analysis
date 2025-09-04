
import os
import streamlit as st
import pandas as pd

st.set_page_config(page_title="Vaccine Gap Finder (HEDIS-lite)", layout="wide")
st.title("Vaccine Gap Finder (HEDIS-lite)")
st.markdown(
    "Identify members overdue for **flu / Tdap / zoster** based on age and last shot date. "
    "Filter by age range, choose gap types, and estimate potential dollar impact if those gaps are closed. "
    "_Demo logic (HEDIS‑lite); not measure-complete._"
)

# ---- Read connection info from environment ----
HOST = os.getenv("DATABRICKS_HOST", "").replace("https://", "").strip("/")
HTTP_PATH = os.getenv("DATABRICKS_HTTP_PATH", "")
TOKEN = os.getenv("DATABRICKS_TOKEN", "")

missing = [name for name, val in [("DATABRICKS_HOST", HOST), ("DATABRICKS_HTTP_PATH", HTTP_PATH), ("DATABRICKS_TOKEN", TOKEN)] if not val]
if missing:
    st.error("Missing environment variables: " + ", ".join(missing))
    st.write("Set them in the App → Environment tab (or in env within app.yaml):")
    st.code("DATABRICKS_HOST=https://<your-workspace-url>\nDATABRICKS_HTTP_PATH=/sql/1.0/warehouses/<id>\nDATABRICKS_TOKEN=<your-PAT>")
    st.stop()

# Lazy import so app starts even if connector isn't installed yet
try:
    from databricks import sql
except Exception as e:
    st.error("databricks-sql-connector is not installed.")
    st.code(str(e))
    st.info("Add `databricks-sql-connector` to requirements.txt and redeploy.")
    st.stop()

CAT = "vaccine_gap_finder"
SCH = "hls_demo"
VIEW = f"{CAT}.{SCH}.v_vax_care_gaps"

def query_to_df(q: str) -> pd.DataFrame:
    with sql.connect(server_hostname=HOST, http_path=HTTP_PATH, access_token=TOKEN) as conn:
        with conn.cursor() as cur:
            cur.execute(q)
            rows = cur.fetchall()
            cols = [c[0] for c in cur.description]
            return pd.DataFrame(rows, columns=cols)

# ---------------------- Controls ----------------------
colA, colB = st.columns(2)
with colA:
    age_min, age_max = st.slider("Age range", 0, 100, (0, 90))
with colB:
    only_with_gap = st.checkbox("Show only patients with ≥1 gap", True)

which_gaps = st.multiselect(
    "Gap types",
    ["flu","tdap","zoster"],
    default=["flu","tdap","zoster"],
    help="Counts and value will reflect only the gap types selected."
)

with st.expander("Assumptions for $ value per completed vaccination", expanded=False):
    col1, col2, col3 = st.columns(3)
    with col1:
        val_flu = st.number_input("Flu ($/vaccination)", min_value=0, value=100, step=10)
    with col2:
        val_tdap = st.number_input("Tdap ($/vaccination)", min_value=0, value=120, step=10)
    with col3:
        val_zoster = st.number_input("Zoster ($/vaccination)", min_value=0, value=180, step=10)
    st.caption("Use any basis you prefer: estimated avoided medical cost, incentive amount, or contract value.")

# Build WHERE clause
gap_filters = []
if "flu" in which_gaps:
    gap_filters.append("gap_flu = 1")
if "tdap" in which_gaps:
    gap_filters.append("gap_tdap = 1")
if "zoster" in which_gaps:
    gap_filters.append("gap_zoster = 1")

where = f"age BETWEEN {int(age_min)} AND {int(age_max)}"
if only_with_gap and gap_filters:
    where += " AND (" + " OR ".join(gap_filters) + ")"

# ---------------------- Summary ----------------------
st.subheader("Summary")

summary_q = f'''
SELECT
  SUM(gap_flu)    AS due_flu,
  SUM(gap_tdap)   AS due_tdap,
  SUM(gap_zoster) AS due_zoster,
  COUNT(*)        AS members_shown
FROM {VIEW}
WHERE {where}
'''
try:
    summary_df = query_to_df(summary_q).fillna(0)
    due_flu = int(summary_df.iloc[0]["due_flu"] or 0)
    due_tdap = int(summary_df.iloc[0]["due_tdap"] or 0)
    due_zoster = int(summary_df.iloc[0]["due_zoster"] or 0)
    members_shown = int(summary_df.iloc[0]["members_shown"] or 0)
except Exception as e:
    st.error("Query failed (summary). Check that the view exists and your token/warehouse has access.")
    st.code(summary_q)
    st.code(str(e))
    st.stop()

# Value calculation
val_total = 0
if "flu" in which_gaps:    val_total += due_flu * val_flu
if "tdap" in which_gaps:   val_total += due_tdap * val_tdap
if "zoster" in which_gaps: val_total += due_zoster * val_zoster

m1, m2, m3, m4 = st.columns(4)
m1.metric("Patients due: Flu", f"{due_flu:,}")
m2.metric("Patients due: Tdap", f"{due_tdap:,}")
m3.metric("Patients due: Zoster", f"{due_zoster:,}")
m4.metric("Potential value ($)", f"{val_total:,.0f}")

st.caption(
    "Calculation: **Potential value** = "
    "(due_flu × flu $/vaccination) + "
    "(due_tdap × tdap $/vaccination) + "
    "(due_zoster × zoster $/vaccination). "
    "Counts are computed live from the filtered view; dollar values are your assumptions."
)

# Show the raw summary table too
st.dataframe(summary_df, use_container_width=True)

# ---------------------- Members table ----------------------
st.subheader("Members")
members_q = f'''
SELECT patient_id, age, gender, gap_flu, gap_tdap, gap_zoster, last_flu, last_tdap, last_zoster
FROM {VIEW}
WHERE {where}
LIMIT 5000
'''
try:
    members_df = query_to_df(members_q)
    st.dataframe(members_df, use_container_width=True, height=480)
    st.download_button("Download CSV", data=members_df.to_csv(index=False), file_name="vaccine_gaps.csv", mime="text/csv")
except Exception as e:
    st.error("Query failed (members).")
    st.code(members_q)
    st.code(str(e))
