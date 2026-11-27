import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Apollo Hospital | No-Show Analysis", page_icon="🏥", layout="wide")
st.title("🏥 Apollo Hospital Appointment No-Show Analysis")
st.caption("Explore appointment attendance patterns, patient engagement and operational trends.")

@st.cache_data
def load_data(file):
    return pd.read_csv(file)

uploaded_file = st.sidebar.file_uploader("Upload your Apollo appointments CSV", type=["csv"])
if uploaded_file is None:
    st.info("Upload your Apollo appointments CSV from the sidebar to open the dashboard.")
    st.markdown("""
    **Recognised columns when available:** `appointment_id`, `appointment_status`,
    `appointment_type`, `reminders_sent`, `patient_prior_no_shows`, `apollo_member`,
    `membership_type`, `repeat_visit`, `specialty`, `city`, `appointment_date`.

    The dashboard displays analyses supported by the columns in your file.
    """)
    st.stop()

try:
    df = load_data(uploaded_file)
except Exception as exc:
    st.error(f"Could not read this CSV file: {exc}")
    st.stop()

if df.empty:
    st.error("The uploaded file has no rows.")
    st.stop()

st.sidebar.success(f"Loaded {len(df):,} rows and {len(df.columns)} columns")

def find_col(candidates):
    lower_map = {c.lower(): c for c in df.columns}
    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None

status_col = find_col(["appointment_status", "status"])
date_col = find_col(["appointment_date", "booking_date", "visit_date", "date"])
city_col = find_col(["city"])
specialty_col = find_col(["specialty", "department"])
type_col = find_col(["appointment_type"])
reminder_col = find_col(["reminders_sent", "reminder_count"])
history_col = find_col(["patient_prior_no_shows", "previous_no_shows"])
member_col = find_col(["apollo_member"])
membership_type_col = find_col(["membership_type"])
repeat_col = find_col(["repeat_visit"])

if status_col is None:
    st.error("Could not find an appointment status column. Expected `appointment_status` or `status`.")
    st.write("Columns found:", list(df.columns))
    st.stop()

df = df.copy()
df["_status_clean"] = df[status_col].astype(str).str.strip().str.lower()
no_show_values = ["no-show", "no show", "noshow", "no_show"]
cancel_mask = df["_status_clean"].str.contains("cancel", na=False)

st.sidebar.header("Dashboard filters")
exclude_cancelled = st.sidebar.checkbox("Exclude cancelled appointments", value=True)
base = df.loc[~cancel_mask].copy() if exclude_cancelled and cancel_mask.any() else df.copy()

if city_col:
    values = sorted(base[city_col].dropna().astype(str).unique())
    selected = st.sidebar.multiselect("City", values, default=values)
    base = base[base[city_col].astype(str).isin(selected)]
if specialty_col:
    values = sorted(base[specialty_col].dropna().astype(str).unique())
    selected = st.sidebar.multiselect("Specialty", values, default=values)
    base = base[base[specialty_col].astype(str).isin(selected)]
if type_col:
    values = sorted(base[type_col].dropna().astype(str).unique())
    selected = st.sidebar.multiselect("Appointment type", values, default=values)
    base = base[base[type_col].astype(str).isin(selected)]
if date_col:
    parsed_dates = pd.to_datetime(base[date_col], errors="coerce")
    if parsed_dates.notna().any():
        min_date, max_date = parsed_dates.min().date(), parsed_dates.max().date()
        date_range = st.sidebar.date_input("Appointment date range", value=(min_date, max_date))
        if isinstance(date_range, tuple) and len(date_range) == 2:
            base = base.loc[parsed_dates.dt.date.between(date_range[0], date_range[1])]

if base.empty:
    st.warning("No appointments match the selected filters.")
    st.stop()

is_no_show = base["_status_clean"].isin(no_show_values)
total = len(base)
no_shows = int(is_no_show.sum())
rate = no_shows / total * 100 if total else 0

st.subheader("Overview")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total appointments", f"{total:,}")
k2.metric("No-show appointments", f"{no_shows:,}")
k3.metric("No-show rate", f"{rate:.2f}%")
k4.metric("Other appointments", f"{total-no_shows:,}")

def make_rate_table(data, group_col):
    temp = data.copy()
    temp["_is_no_show"] = temp["_status_clean"].isin(no_show_values)
    result = temp.groupby(group_col, dropna=False).agg(
        Total_Appointments=("_is_no_show", "size"),
        No_Show_Count=("_is_no_show", "sum")
    ).reset_index()
    result["No_Show_Rate"] = result["No_Show_Count"] / result["Total_Appointments"] * 100
    result[group_col] = result[group_col].astype("string").fillna("Unknown")
    return result.sort_values("No_Show_Rate", ascending=False)

def show_rate_chart(data, column, title):
    if not column:
        return
    table = make_rate_table(data, column)
    fig = px.bar(table, x=column, y="No_Show_Rate",
                 hover_data=["Total_Appointments", "No_Show_Count"],
                 title=title,
                 labels={column: column.replace("_", " ").title(), "No_Show_Rate": "No-show rate (%)"})
    fig.update_layout(xaxis_tickangle=-25)
    st.plotly_chart(
    fig,
    use_container_width=True,
    key=f"{column}_{title}"
)
    with st.expander(f"View table — {title}"):
        display = table.copy()
        display["No_Show_Rate"] = display["No_Show_Rate"].round(2)
        st.dataframe(display, use_container_width=True, hide_index=True)

overview_tab, engagement_tab, patterns_tab, data_tab = st.tabs(
    ["Overview", "Patient engagement", "Appointment patterns", "Data"]
)

with overview_tab:
    a, b = st.columns(2)
    with a:
        counts = base[status_col].astype(str).value_counts().rename_axis("Appointment status").reset_index(name="Count")
        fig = px.pie(counts, names="Appointment status", values="Count",
                     title="Appointment status distribution", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)
    with b:
        if city_col:
            show_rate_chart(base, city_col, "No-show rate by city")
        elif specialty_col:
            show_rate_chart(base, specialty_col, "No-show rate by specialty")
        else:
            st.info("A city or specialty column is needed for this comparison.")
    c, d = st.columns(2)
    with c:
        if specialty_col:
            show_rate_chart(base, specialty_col, "No-show rate by specialty")
    with d:
        if type_col:
            show_rate_chart(base, type_col, "No-show rate by appointment type")

with engagement_tab:
    st.markdown("Compare attendance patterns across patient engagement indicators.")
    engagement = [
        (reminder_col, "No-show rate by reminders sent"),
        (history_col, "No-show rate by previous no-shows"),
        (member_col, "No-show rate by Apollo membership"),
        (membership_type_col, "No-show rate by membership type"),
        (repeat_col, "No-show rate by repeat visits")
    ]
    available = [(col, title) for col, title in engagement if col]
    if not available:
        st.info("No recognised patient engagement columns were found.")
    for i in range(0, len(available), 2):
        columns = st.columns(2)
        for j, (col, title) in enumerate(available[i:i+2]):
            with columns[j]:
                show_rate_chart(base, col, title)

with patterns_tab:
    if date_col:
        dates = pd.to_datetime(base[date_col], errors="coerce")
        dated = base.loc[dates.notna()].copy()
        dated["_date"] = dates.loc[dates.notna()].dt.date
        if not dated.empty:
            daily = dated.groupby("_date").agg(
                Total_Appointments=(status_col, "size"),
                No_Show_Count=("_status_clean", lambda x: x.isin(no_show_values).sum())
            ).reset_index()
            daily["No_Show_Rate"] = daily["No_Show_Count"] / daily["Total_Appointments"] * 100
            fig = px.line(daily, x="_date", y="No_Show_Rate", markers=True,
                          title="Daily no-show rate",
                          labels={"_date": "Appointment date", "No_Show_Rate": "No-show rate (%)"})
            st.plotly_chart(fig, use_container_width=True)
    if type_col:
        show_rate_chart(base, type_col, "No-show rate by appointment type - Patterns")
    if not date_col and not type_col:
        st.info("Add an appointment date or appointment type column to explore appointment patterns.")

with data_tab:
    st.subheader("Filtered appointment records")
    visible = base.drop(columns=["_status_clean"])
    st.dataframe(visible, use_container_width=True, hide_index=True)
    st.download_button("Download filtered data as CSV",
                       data=visible.to_csv(index=False).encode("utf-8"),
                       file_name="apollo_filtered_appointments.csv",
                       mime="text/csv")

st.divider()
st.caption("No-show rate differences show associations in this dataset; they do not by themselves establish causation.")
