import streamlit as st
import pandas as pd
import numpy as np
from io import BytesIO

st.set_page_config(
    page_title="FMCG Distributor Performance Analyzer",
    page_icon="📦",
    layout="wide"
)

st.title("📦 FMCG Distributor Performance Analyzer")
st.write(
    "Upload distributor sales data to analyze target achievement, outlet productivity, "
    "return risk, and underperforming distributors."
)

st.sidebar.header("⚙️ Business Rule Settings")

achievement_threshold = st.sidebar.slider(
    "Low achievement threshold (%)",
    50,
    100,
    80
)

return_threshold = st.sidebar.slider(
    "High returns threshold (%)",
    1,
    30,
    10
)

productivity_threshold = st.sidebar.slider(
    "Low outlet productivity threshold",
    1000,
    50000,
    10000,
    step=1000
)

uploaded_file = st.file_uploader(
    "Upload CSV or Excel file",
    type=["csv", "xlsx"]
)

required_columns = [
    "Distributor",
    "Region",
    "Product",
    "Sales",
    "Target",
    "OutletCoverage",
    "Returns"
]


def load_file(file):
    if file.name.lower().endswith(".csv"):
        return pd.read_csv(file)
    return pd.read_excel(file, engine="openpyxl")


def clean_numeric_columns(df, numeric_cols):
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def classify_status(row):
    if row["Achievement %"] >= 100:
        return "Green"
    elif row["Achievement %"] >= achievement_threshold:
        return "Amber"
    else:
        return "Red"


def classify_risk(row):
    if row["Achievement %"] < achievement_threshold and row["Return %"] > return_threshold:
        return "High Risk"
    elif row["Achievement %"] < achievement_threshold or row["Return %"] > return_threshold:
        return "Medium Risk"
    else:
        return "Low Risk"


def create_excel_report(summary_df, distributor_df, region_df, product_df, high_risk_df, raw_df):
    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        summary_df.to_excel(writer, index=False, sheet_name="Summary")
        distributor_df.to_excel(writer, index=False, sheet_name="Distributor Analysis")
        region_df.to_excel(writer, index=False, sheet_name="Region Analysis")
        product_df.to_excel(writer, index=False, sheet_name="Product Analysis")
        high_risk_df.to_excel(writer, index=False, sheet_name="High Risk Distributors")
        raw_df.to_excel(writer, index=False, sheet_name="Raw Data")

    output.seek(0)
    return output


if uploaded_file is None:
    st.info(
        "Upload a CSV or Excel file to start. Required columns: "
        "Distributor, Region, Product, Sales, Target, OutletCoverage, Returns"
    )

    st.subheader("📄 Expected File Format")
    st.code(
        "Distributor,Region,Product,Sales,Target,OutletCoverage,Returns",
        language="text"
    )

    st.stop()


try:
    df = load_file(uploaded_file)
except Exception as e:
    st.error(f"Could not read file: {e}")
    st.stop()


missing_cols = [col for col in required_columns if col not in df.columns]

if missing_cols:
    st.error("Missing required columns:")

    for col in missing_cols:
        st.write(f"- {col}")

    st.stop()


raw_df = df.copy()
df = df[required_columns].copy()

df = clean_numeric_columns(
    df,
    ["Sales", "Target", "OutletCoverage", "Returns"]
)

df["Achievement %"] = np.where(
    df["Target"] > 0,
    df["Sales"] / df["Target"] * 100,
    0
).round(2)

df["Return %"] = np.where(
    df["Sales"] > 0,
    df["Returns"] / df["Sales"] * 100,
    0
).round(2)

df["Outlet Productivity"] = np.where(
    df["OutletCoverage"] > 0,
    df["Sales"] / df["OutletCoverage"],
    0
).round(2)

df["Status"] = df.apply(classify_status, axis=1)
df["Risk Flag"] = df.apply(classify_risk, axis=1)


st.sidebar.header("🔎 Filters")

regions = sorted(df["Region"].dropna().unique().tolist())
products = sorted(df["Product"].dropna().unique().tolist())
risk_flags = ["Low Risk", "Medium Risk", "High Risk"]

selected_regions = st.sidebar.multiselect(
    "Select Region",
    regions,
    default=regions
)

selected_products = st.sidebar.multiselect(
    "Select Product",
    products,
    default=products
)

selected_risks = st.sidebar.multiselect(
    "Select Risk Flag",
    risk_flags,
    default=risk_flags
)

filtered_df = df[
    df["Region"].isin(selected_regions)
    & df["Product"].isin(selected_products)
    & df["Risk Flag"].isin(selected_risks)
].copy()

if filtered_df.empty:
    st.warning("No records available for selected filters.")
    st.stop()


total_sales = filtered_df["Sales"].sum()
total_target = filtered_df["Target"].sum()
total_returns = filtered_df["Returns"].sum()

overall_achievement = (
    total_sales / total_target * 100
    if total_target > 0
    else 0
)

overall_return_pct = (
    total_returns / total_sales * 100
    if total_sales > 0
    else 0
)

unique_distributors = filtered_df["Distributor"].nunique()

high_risk_count = filtered_df[
    filtered_df["Risk Flag"] == "High Risk"
]["Distributor"].nunique()


st.subheader("📊 Executive Summary")

col1, col2, col3, col4, col5, col6 = st.columns(6)

col1.metric("Total Sales", f"₹{total_sales:,.0f}")
col2.metric("Total Target", f"₹{total_target:,.0f}")
col3.metric("Achievement %", f"{overall_achievement:.1f}%")
col4.metric("Return %", f"{overall_return_pct:.1f}%")
col5.metric("Distributors", unique_distributors)
col6.metric("High Risk", high_risk_count)


summary_df = pd.DataFrame({
    "Metric": [
        "Total Sales",
        "Total Target",
        "Overall Achievement %",
        "Total Returns",
        "Overall Return %",
        "Unique Distributors",
        "High Risk Distributors"
    ],
    "Value": [
        total_sales,
        total_target,
        round(overall_achievement, 2),
        total_returns,
        round(overall_return_pct, 2),
        unique_distributors,
        high_risk_count
    ]
})


st.divider()


distributor_df = filtered_df.groupby(
    ["Distributor", "Region"],
    as_index=False
).agg({
    "Sales": "sum",
    "Target": "sum",
    "OutletCoverage": "sum",
    "Returns": "sum"
})

distributor_df["Achievement %"] = np.where(
    distributor_df["Target"] > 0,
    distributor_df["Sales"] / distributor_df["Target"] * 100,
    0
).round(2)

distributor_df["Return %"] = np.where(
    distributor_df["Sales"] > 0,
    distributor_df["Returns"] / distributor_df["Sales"] * 100,
    0
).round(2)

distributor_df["Outlet Productivity"] = np.where(
    distributor_df["OutletCoverage"] > 0,
    distributor_df["Sales"] / distributor_df["OutletCoverage"],
    0
).round(2)

distributor_df["Status"] = distributor_df.apply(classify_status, axis=1)
distributor_df["Risk Flag"] = distributor_df.apply(classify_risk, axis=1)

distributor_df = distributor_df.sort_values("Achievement %")


region_df = filtered_df.groupby(
    "Region",
    as_index=False
).agg({
    "Sales": "sum",
    "Target": "sum",
    "Returns": "sum",
    "OutletCoverage": "sum"
})

region_df["Achievement %"] = np.where(
    region_df["Target"] > 0,
    region_df["Sales"] / region_df["Target"] * 100,
    0
).round(2)

region_df["Return %"] = np.where(
    region_df["Sales"] > 0,
    region_df["Returns"] / region_df["Sales"] * 100,
    0
).round(2)

region_df["Outlet Productivity"] = np.where(
    region_df["OutletCoverage"] > 0,
    region_df["Sales"] / region_df["OutletCoverage"],
    0
).round(2)

region_df = region_df.sort_values("Sales", ascending=False)


product_df = filtered_df.groupby(
    "Product",
    as_index=False
).agg({
    "Sales": "sum",
    "Target": "sum",
    "Returns": "sum",
    "OutletCoverage": "sum"
})

product_df["Achievement %"] = np.where(
    product_df["Target"] > 0,
    product_df["Sales"] / product_df["Target"] * 100,
    0
).round(2)

product_df["Return %"] = np.where(
    product_df["Sales"] > 0,
    product_df["Returns"] / product_df["Sales"] * 100,
    0
).round(2)

product_df["Outlet Productivity"] = np.where(
    product_df["OutletCoverage"] > 0,
    product_df["Sales"] / product_df["OutletCoverage"],
    0
).round(2)

product_df = product_df.sort_values("Sales", ascending=False)


high_risk_df = distributor_df[
    distributor_df["Risk Flag"] == "High Risk"
].copy()


tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Distributor View",
    "Region View",
    "Product View",
    "Risk Summary",
    "Raw Data"
])


with tab1:
    st.subheader("🏪 Distributor Performance")
    st.dataframe(distributor_df, use_container_width=True)

    st.write("Top 10 Distributors by Sales")
    top_sales = distributor_df.sort_values(
        "Sales",
        ascending=False
    ).head(10).set_index("Distributor")

    st.bar_chart(top_sales["Sales"])

    st.write("Bottom 10 Distributors by Achievement %")
    bottom_achievement = distributor_df.sort_values(
        "Achievement %",
        ascending=True
    ).head(10).set_index("Distributor")

    st.bar_chart(bottom_achievement["Achievement %"])


with tab2:
    st.subheader("🌍 Region Performance")
    st.dataframe(region_df, use_container_width=True)

    st.write("Region-wise Sales")
    st.bar_chart(region_df.set_index("Region")["Sales"])


with tab3:
    st.subheader("🧃 Product Performance")
    st.dataframe(product_df, use_container_width=True)

    st.write("Product-wise Sales")
    st.bar_chart(product_df.set_index("Product")["Sales"])


with tab4:
    st.subheader("🚨 Risk Summary")

    risk_summary = distributor_df.groupby(
        "Risk Flag",
        as_index=False
    ).agg({
        "Distributor": "count",
        "Sales": "sum",
        "Returns": "sum"
    }).rename(columns={
        "Distributor": "Distributor Count"
    })

    st.dataframe(risk_summary, use_container_width=True)

    if high_risk_df.empty:
        st.success("No high-risk distributors found based on current rules.")
    else:
        st.error(
            "High-risk distributors found. Suggested action: review beat plan, "
            "stock availability, scheme execution, and retailer coverage."
        )
        st.dataframe(high_risk_df, use_container_width=True)


with tab5:
    st.subheader("📄 Processed Raw Data")
    st.dataframe(filtered_df, use_container_width=True)


st.divider()


st.subheader("💡 Business Recommendations")

recommendations = []

if overall_achievement < achievement_threshold:
    recommendations.append(
        "Overall achievement is below threshold. Review regional targets, "
        "distributor capacity, and beat planning."
    )

if overall_return_pct > return_threshold:
    recommendations.append(
        "Return percentage is high. Check product expiry, damaged stock, "
        "wrong dispatches, and retailer-level demand planning."
    )

if high_risk_count > 0:
    recommendations.append(
        "High-risk distributors need immediate review. Prioritize field audit "
        "and distributor-level action plan."
    )

if distributor_df["Outlet Productivity"].mean() < productivity_threshold:
    recommendations.append(
        "Outlet productivity is low. Improve outlet coverage quality and focus "
        "on high-potential retail points."
    )

if not recommendations:
    recommendations.append(
        "Performance looks stable. Continue monitoring achievement, returns, "
        "and outlet productivity."
    )

for rec in recommendations:
    st.write(f"- {rec}")


st.divider()


st.subheader("⬇️ Download Report")

excel_report = create_excel_report(
    summary_df,
    distributor_df,
    region_df,
    product_df,
    high_risk_df,
    filtered_df
)

st.download_button(
    label="Download FMCG Distributor Analysis Report",
    data=excel_report,
    file_name="fmcg_distributor_performance_report.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
