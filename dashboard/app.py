from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
HERE = Path(__file__).parent
BANDS = ["Night 00-03", "Early 04-07", "Day 08-16", "Evening 17-21", "Late 22-23"]
KEYS = ["Orders", "GMV (Rs)", "AOV (Rs)", "Margin / order (Rs)", "Repeat rate %", "On-time %",
        "Refund rate %", "Total margin (Rs)"]


@st.cache_data
def load():
    o = pd.read_csv(HERE / "orders_slim.csv.gz", parse_dates=["date"],
                    dtype={"city": "category", "experiment_group": "category", "store_id": "category"})
    o["hour_band"] = pd.Categorical(o["hour_band"], BANDS, ordered=True)
    return o, pd.read_csv(HERE / "users.csv")


orders, users = load()


def kpis(d):
    if len(d) == 0:
        return {k: float("nan") for k in KEYS}
    per_cust = d.groupby("customer_id").size()
    return {
        "Orders": len(d),
        "GMV (Rs)": d["gmv"].sum(),
        "AOV (Rs)": d["gmv"].mean(),
        "Margin / order (Rs)": d["cm"].mean(),
        "Repeat rate %": (per_cust >= 2).mean() * 100,
        "On-time %": d["on_time"].mean() * 100,
        "Refund rate %": d["refund_amt"].sum() / d["gmv"].sum() * 100,
        "Total margin (Rs)": d["cm"].sum(),
    }


st.title("Zippto Night Owl: are late-night orders making or losing money?")
st.sidebar.header("Filters")
all_cities = sorted(orders["city"].cat.categories)
cities = st.sidebar.multiselect("City", all_cities, default=all_cities)
bands = st.sidebar.multiselect("Hour band", BANDS, default=BANDS)
wmin, wmax = st.sidebar.slider("Week (night launched in week 9)", 1, 16, (1, 16))
grp = st.sidebar.radio("Experiment group", ["All", "free_delivery", "control"])

d = orders[orders["city"].isin(cities) & orders["hour_band"].isin(bands) & orders["week"].between(wmin, wmax)]
if grp != "All":
    d = d[d["experiment_group"] == grp]
if d.empty:
    st.warning("No orders match these filters.")
    st.stop()

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Overview", "Unit economics", "Experiment", "Drill-down", "Notes"])

with tab1:
    k = kpis(d)
    c = st.columns(6)
    c[0].metric("Orders", f"{k['Orders']:,}")
    c[1].metric("GMV (Rs)", f"{k['GMV (Rs)'] / 1e6:,.2f} M")
    c[2].metric("AOV (Rs)", f"{k['AOV (Rs)']:,.1f}")
    c[3].metric("Margin / order (Rs)", f"{k['Margin / order (Rs)']:,.1f}")
    c[4].metric("Repeat rate", f"{k['Repeat rate %']:.1f}%")
    c[5].metric("On-time", f"{k['On-time %']:.1f}%")
    st.subheader("Night vs day (same filters)")
    st.dataframe(pd.DataFrame({"Night": kpis(d[d["is_night"]]), "Day": kpis(d[~d["is_night"]])}).round(2))
    d2 = d.assign(period=d["is_night"].map({True: "Night", False: "Day"}))
    a, b = st.columns(2)
    a.caption("Orders per week")
    a.bar_chart(d2.groupby(["week", "period"]).size().unstack(fill_value=0))
    b.caption("Margin per order (Rs) per week")
    b.line_chart(d2.groupby(["week", "period"])["cm"].mean().unstack())

with tab2:
    cols_ = ["gmv", "discount", "delivery_fee", "net_revenue", "rider_cost_per_order", "packaging", "store_cost", "cm"]
    st.subheader("Per-order build-up by hour band (Rs)")
    bt = d.groupby("hour_band", observed=True)[cols_].mean()
    bt.insert(0, "orders", d.groupby("hour_band", observed=True).size())
    st.dataframe(bt.round(2))
    st.bar_chart(bt["cm"])
    st.subheader("Night orders: margin per order by city (Rs)")
    dn = d[d["is_night"]]
    if len(dn):
        ct = dn.groupby("city", observed=True).agg(
            night_orders=("order_id", "size"), margin_per_order=("cm", "mean"),
            margin_before_store=("cm_before_store", "mean"), store_cost_per_order=("store_cost", "mean"))
        st.dataframe(ct.round(2))
        st.bar_chart(ct["margin_per_order"])
    else:
        st.info("No night orders in this selection.")

with tab3:
    st.caption("All assigned users in the selected cities and weeks. The hour-band and group filters do not apply here.")
    u = users[users["city"].isin(cities)]
    n_users = u.groupby("experiment_group").size()
    nt = orders[orders["since_launch"] & orders["is_night"] & orders["city"].isin(cities)
                & orders["week"].between(wmin, wmax)]
    nt = nt.assign(experiment_group=nt["experiment_group"].astype(str))
    if nt.empty:
        st.info("Select weeks 9-16: night delivery launched in week 9.")
    else:
        g = nt.groupby("experiment_group").agg(night_orders=("order_id", "size"), contribution=("cm_before_store", "sum"))
        g["users"] = n_users
        g["night_orders_per_user"] = g["night_orders"] / g["users"]
        g["night_contribution_per_user_Rs"] = g["contribution"] / g["users"]
        st.dataframe(g.round(4))
        lift = g.loc["free_delivery", "night_orders_per_user"] / g.loc["control", "night_orders_per_user"] - 1
        mdiff = g.loc["free_delivery", "night_contribution_per_user_Rs"] - g.loc["control", "night_contribution_per_user_Rs"]
        m1, m2 = st.columns(2)
        m1.metric("Night orders per user: lift", f"{lift * 100:+.1f}%")
        m2.metric("Night contribution per user (free - control)", f"Rs {mdiff:+.1f}")
        wk = nt.groupby(["week", "experiment_group"]).size().unstack(fill_value=0)
        per = wk.div(n_users.reindex(wk.columns), axis=1)
        per["lift %"] = (per["free_delivery"] / per["control"] - 1) * 100
        st.subheader("Weekly night orders per assigned user (novelty check)")
        st.dataframe(per.round(4))
        st.line_chart(per[["control", "free_delivery"]])
        st.caption("Significance tests and confidence intervals are in the report.")

with tab4:
    st.subheader("Drill down: city, then store, then day")
    city = st.selectbox("City", cities)
    dc = d[d["city"] == city]
    if dc.empty:
        st.info("No orders for this city in the current filters.")
    else:
        stbl = dc.groupby("store_id", observed=True).agg(
            orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
            margin_per_order=("cm", "mean"), on_time=("on_time", "mean"))
        stbl["on_time"] = stbl["on_time"] * 100
        stbl = stbl[stbl["orders"] > 0]
        st.dataframe(stbl.round(2))
        store = st.selectbox("Store", list(stbl.index))
        ds = dc[dc["store_id"] == store]
        daily = ds.groupby("date").agg(orders=("order_id", "size"), margin=("cm", "sum"))
        x, y = st.columns(2)
        x.caption("Orders per day")
        x.line_chart(daily[["orders"]])
        y.caption("Margin per day (Rs)")
        y.bar_chart(daily[["margin"]])
        st.caption("Latest 200 orders for this store")
        st.dataframe(ds.sort_values("date").tail(200)[["order_id", "customer_id", "date", "hour", "gmv",
                                                       "net_revenue", "cm", "on_time"]])

with tab5:
    st.markdown("""
**Definitions**
- Night = orders placed 00:00-04:00 IST. Since launch = on or after 28 Sep 2026 (week 9).
- Data: delivered, de-duplicated, non-test orders, timestamps in IST. Refunds are linked to the original order.
- Net revenue = 22% x (GMV - discount) + delivery fee. Margin = net revenue - rider cost - Rs7 packaging - night store cost.
- Night store cost = night-enabled stores x 7 nights x Rs2,300 per city-week, spread over that city-week's night orders.
- Repeat rate = share of customers with 2+ orders within the current filter. On-time = delivered minutes <= promised minutes.
- Refund rate = refunded GMV / GMV, refunds attributed to the original order's time.
""")