import json
import pandas as pd

pd.set_option("display.width", 250)
pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

LAUNCH = pd.Timestamp("2026-09-28")
costs = json.load(open("data/cost_sheet.json"))
STORE_NIGHT = costs["night_store_cost_per_store_per_night_inr"]
GM = costs["gross_margin_on_goods"]
PACK = costs["packaging_cost_per_order"]
BANDS = ["Night 00-03", "Early 04-07", "Day 08-16", "Evening 17-21", "Late 22-23"]

o = pd.read_csv("data/orders_clean.csv", parse_dates=["ts_ist", "date"])
stores = pd.read_csv("data/stores.csv")
exp = pd.read_csv("data/experiment_assignment.csv")

sl = o[o["since_launch"]].copy()
sl["period"] = sl["is_night"].map({True: "Night", False: "Day"})
sl["hour_band"] = pd.Categorical(sl["hour_band"], BANDS, ordered=True)
nt = sl[sl["is_night"]]

print("=== Q2 net GMV by city since launch (GMV minus refunds) ===")
q2 = sl.groupby("city").agg(gmv=("gmv", "sum"), refunds=("refund_amt", "sum"))
q2["net_gmv"] = q2["gmv"] - q2["refunds"]
q2 = q2.sort_values("net_gmv", ascending=False)
q2.insert(0, "rank", range(1, len(q2) + 1))
print(q2)

print("\n=== Q3 night share of orders since launch ===")
print(f"night orders {len(nt):,} of {len(sl):,} = {len(nt) / len(sl) * 100:.2f}%")

print("\n=== Q4 average order value (GMV) since launch ===")
print(sl.groupby("period")["gmv"].mean())

print("\n=== Q5 on-time % (delivered <= promised) since launch ===")
sl["on_time"] = sl["delivered_minutes"] <= sl["promised_minutes"]
print(sl.groupby("period")["on_time"].mean() * 100)

# ---- store cost: every night-enabled store x every night since launch ----
n_nights = (o["date"].max() - LAUNCH).days + 1
night_stores = stores[stores["night_enabled"]]
store_cost_city = night_stores.groupby("city").size() * n_nights * STORE_NIGHT
total_store_cost = store_cost_city.sum()
pairs = nt.groupby(["store_id", "date"]).ngroups
total_store_nights = len(night_stores) * n_nights
print(f"\nnights since launch: {n_nights} | night stores: {len(night_stores)} | store-nights: {total_store_nights}")
print(f"store-nights with at least one order: {pairs} | with NO orders: {total_store_nights - pairs}")
print(f"total night store cost: Rs {total_store_cost:,.0f}")

alloc = store_cost_city / nt.groupby("city").size()
sl["store_cost"] = 0.0
m = sl["is_night"]
sl.loc[m, "store_cost"] = sl.loc[m, "city"].map(alloc)
sl["cm"] = sl["cm_before_store"] - sl["store_cost"]
sl["cm_after_refund_leak"] = sl["cm"] - GM * sl["refund_amt"]
sl["packaging"] = PACK

print("\n=== Q6 contribution margin per order since launch ===")
cols = ["gmv", "discount", "delivery_fee", "net_revenue", "rider_cost_per_order", "packaging", "store_cost", "cm", "cm_after_refund_leak"]
print(sl.groupby("period")[cols].mean().T)

print("\n=== Q7 night CM per order by city ===")
q7 = nt.groupby("city").size().rename("night_orders").to_frame()
q7["cm_per_night_order"] = sl[sl["is_night"]].groupby("city")["cm"].mean()
q7["cm_before_store"] = sl[sl["is_night"]].groupby("city")["cm_before_store"].mean()
q7["store_cost_per_order"] = alloc
print(q7.sort_values("cm_per_night_order"))

print("\n=== Q8 night repeat rate since launch ===")
cnt = nt.groupby("customer_id").size()
print(f"customers with a night order: {len(cnt):,}")
print(f"placed 2+ NIGHT orders: {(cnt >= 2).sum():,} = {(cnt >= 2).mean() * 100:.2f}%")
allcnt = sl.groupby("customer_id").size().reindex(cnt.index)
print(f"(alt) placed 2+ orders of ANY kind: {(allcnt >= 2).mean() * 100:.2f}%")

print("\n=== Q9 refund rate since launch (refunded GMV / GMV) ===")
r = sl.groupby("period").agg(gmv=("gmv", "sum"), refunded=("refund_amt", "sum"))
r["refund_rate_pct"] = r["refunded"] / r["gmv"] * 100
print(r)

print("\n=== Q12 experiment: night orders per assigned user since launch ===")
users = exp.groupby("experiment_group").size()
ng = nt.merge(exp, on="customer_id", how="left")
print("night orders from customers not in assignment:", int(ng["experiment_group"].isna().sum()))
per = ng.groupby("experiment_group").size() / users
print(pd.DataFrame({"users": users, "night_orders": ng.groupby("experiment_group").size(), "orders_per_user": per}))
print(f"lift: {(per['free_delivery'] / per['control'] - 1) * 100:.2f}%")
print("night delivery fee by group (mean, share of orders with fee 0):")
print(ng.groupby("experiment_group")["delivery_fee"].agg(["mean", lambda s: (s == 0).mean()]))

print("\n=== M2 margin by hour band ===")
agg = dict(orders=("order_id", "size"), aov=("gmv", "mean"), net_rev=("net_revenue", "mean"),
           rider=("rider_cost_per_order", "mean"), packaging=("packaging", "mean"),
           store=("store_cost", "mean"), cm=("cm", "mean"))
print(sl.groupby("hour_band", observed=True).agg(**agg))
bc = sl.groupby(["hour_band", "city"], observed=True).agg(**agg)
bc.to_csv("report/margin_by_band_city.csv")
print("\n(hour band x city table saved to report/margin_by_band_city.csv)")