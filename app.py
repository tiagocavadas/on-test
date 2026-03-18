
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

st.set_page_config(page_title="ON – Allocation & Fulfilment", layout="wide")
sns.set_theme(style="whitegrid", palette="muted")

@st.cache_data
def load_data():
    xls = pd.ExcelFile('/content/ON_Case_Dataset.xlsx')
    inv    = pd.read_excel(xls, "Inventory_Snapshot")
    orders = pd.read_excel(xls, "Orders_Fulfillment")
    alloc  = pd.read_excel(xls, "Allocation_Plan_vs_Actual")
    kpi    = pd.read_excel(xls, "KPI_Summary")
    return inv, orders, alloc, kpi

inv, orders, alloc, kpi = load_data()

st.sidebar.title("Filters")
regions  = ["All"] + sorted(orders["Region"].unique().tolist())
channels = ["All"] + sorted(orders["Channel"].unique().tolist())
cats     = ["All"] + sorted(orders["Category"].unique().tolist())
sel_region  = st.sidebar.selectbox("Region",   regions)
sel_channel = st.sidebar.selectbox("Channel",  channels)
sel_cat     = st.sidebar.selectbox("Category", cats)

def filter_orders(df):
    if sel_region  != "All": df = df[df["Region"]   == sel_region]
    if sel_channel != "All": df = df[df["Channel"]  == sel_channel]
    if sel_cat     != "All": df = df[df["Category"] == sel_cat]
    return df

orders_f = filter_orders(orders)

st.title("ON – Allocation & Fulfilment Analysis")
st.caption("Q1 2025 — Global Operations Review")

avg_fill = orders_f["Fill_Rate_%"].mean()
total_ord = len(orders_f)
unful = (orders_f["Fulfillment_Status"] == "Unfulfilled").sum()
unalloc = (inv["Available_Units"].sum() / inv["Total_Stock"].sum() * 100)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg Fill Rate",      f"{avg_fill:.1f}%", f"{avg_fill-95:.1f}pp vs target")
c2.metric("Total Orders",       f"{total_ord:,}")
c3.metric("Unfulfilled Orders", f"{unful}")
c4.metric("Stock Unallocated",  f"{unalloc:.1f}%",  "of global inventory")

st.divider()
st.subheader("01 · Fill Rate by Region & Channel")
col1, col2 = st.columns(2)

with col1:
    fill_region = (orders_f.groupby("Region")["Fill_Rate_%"]
                   .mean().round(1).sort_values().reset_index())
    fig, ax = plt.subplots(figsize=(6,3))
    colors = ["#E07B54" if v < 95 else "#006A6A" for v in fill_region["Fill_Rate_%"]]
    ax.barh(fill_region["Region"], fill_region["Fill_Rate_%"], color=colors)
    ax.axvline(95, color="red", linestyle="--", label="Target 95%")
    ax.set_xlabel("Fill Rate (%)")
    ax.set_title("Fill Rate by Region")
    ax.legend()
    st.pyplot(fig); plt.close()

with col2:
    pivot = orders_f.pivot_table(values="Fill_Rate_%", index="Region",
                                  columns="Channel", aggfunc="mean").round(1)
    fig, ax = plt.subplots(figsize=(6,3))
    sns.heatmap(pivot, annot=True, fmt=".1f", cmap="RdYlGn",
                vmin=70, vmax=100, ax=ax, linewidths=0.5)
    ax.set_title("Fill Rate — Region × Channel")
    st.pyplot(fig); plt.close()

st.divider()
st.subheader("02 · Allocation Activation Gap")
alloc_region = (inv.groupby("Region")
                .agg(Total_Stock=("Total_Stock","sum"),
                     Allocated=("Allocated_Units","sum"),
                     Available=("Available_Units","sum"))
                .reset_index())
alloc_region["Unallocated_%"] = (alloc_region["Available"] /
                                  alloc_region["Total_Stock"] * 100).round(1)

col1, col2 = st.columns(2)
with col1:
    fig, ax = plt.subplots(figsize=(6,3))
    alloc_region.set_index("Region")[["Allocated","Available"]].plot(
        kind="bar", ax=ax, color=["#E07B54","#5b8db8"])
    ax.set_title("Allocated vs Available by Region")
    ax.tick_params(axis="x", rotation=0)
    ax.legend(["Allocated","Available"])
    st.pyplot(fig); plt.close()
with col2:
    st.dataframe(alloc_region[["Region","Total_Stock","Allocated",
                                "Available","Unallocated_%"]],
                 use_container_width=True)

st.divider()
st.subheader("03 · Allocation Variance by Category")
alloc_cat = (alloc.groupby("Category")
             .agg(Planned=("Planned_Allocation","sum"),
                  Actual=("Actual_Allocation","sum"),
                  Variance_Range=("Variance_%", lambda x: x.max()-x.min()))
             .round(1).reset_index()
             .sort_values("Variance_Range", ascending=False))

col1, col2 = st.columns(2)
with col1:
    fig, ax = plt.subplots(figsize=(6,3))
    colors = ["#C0392B","#E07B54","#006A6A","#2C5F8A"]
    ax.barh(alloc_cat["Category"], alloc_cat["Variance_Range"], color=colors)
    ax.set_title("Variance Range by Category (pp)")
    ax.set_xlabel("pp")
    st.pyplot(fig); plt.close()
with col2:
    top10 = (alloc.assign(Abs=alloc["Variance_%"].abs())
             .sort_values("Abs", ascending=False)
             .head(10)[["Category","Region","Channel",
                         "Planned_Allocation","Actual_Allocation","Variance_%"]])
    st.dataframe(top10, use_container_width=True)

st.divider()
st.subheader("04 · Safety Stock & KPI Anomaly")
col1, col2 = st.columns(2)

with col1:
    st.markdown("**SKUs below safety stock**")
    below = inv[inv["Available_Units"] < inv["Safety_Stock"]].copy()
    below["Shortfall"] = below["Safety_Stock"] - below["Available_Units"]
    if len(below) == 0:
        st.success("No SKUs below safety stock")
    else:
        st.warning(f"{len(below)} SKU(s) below safety stock")
        st.dataframe(below[["SKU","Product","Region","Available_Units",
                             "Safety_Stock","Shortfall"]], use_container_width=True)

with col2:
    st.markdown("**APAC Fill Rate Anomaly**")
    fig, ax = plt.subplots(figsize=(6,3))
    for region in kpi["Region"].unique():
        data = kpi[kpi["Region"] == region]
        lw = 3 if region == "APAC" else 1.2
        ax.plot(data["Month"], data["Fill_Rate_%"],
                marker="o", label=region, linewidth=lw)
    ax.axhline(95, color="red", linestyle="--", linewidth=0.8, label="Target")
    ax.set_title("Fill Rate % by Region — Jan to Mar 2025")
    ax.legend(fontsize=8)
    ax.tick_params(axis="x", rotation=15)
    st.pyplot(fig); plt.close()

st.divider()
st.caption("ON Allocation & Fulfilment Case Study — Q1 2025")
