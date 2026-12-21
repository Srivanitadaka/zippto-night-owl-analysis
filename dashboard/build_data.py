import json
import os
import numpy as np
import pandas as pd

o = pd.read_csv("data/orders_clean.csv", parse_dates=["date"])
exp = pd.read_csv("data/experiment_assignment.csv")
cust = pd.read_csv("data/customers.csv")
stores = pd.read_csv("data/stores.csv")
costs = json.load(open("data/cost_sheet.json"))
STORE_NIGHT = costs["night_store_cost_per_store_per_night_inr"]
PACK = costs["packaging_cost_per_order"]

o = o.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

# night store cost: stores x 7 nights x Rs2,300 per city-week, spread over that city-week's night orders
night = o["since_launch"] & o["is_night"]
n_stores = stores[stores["night_enabled"]].groupby("city").size()
cw = o[night].groupby(["city", "week"]).size().rename("n_night").reset_index()
cw["store_cost_per_order"] = cw["city"].map(n_stores) * 7 * STORE_NIGHT / cw["n_night"]
o = o.merge(cw[["city", "week", "store_cost_per_order"]], on=["city", "week"], how="left")
o["store_cost"] = np.where(night, o["store_cost_per_order"], 0.0)
o["cm"] = o["cm_before_store"] - o["store_cost"]
o["packaging"] = PACK
o["on_time"] = (o["delivered_minutes"] <= o["promised_minutes"]).astype("int8")

keep = ["order_id", "customer_id", "store_id", "city", "date", "week", "hour", "hour_band", "is_night",
        "since_launch", "experiment_group", "gmv", "discount", "delivery_fee", "net_revenue",
        "rider_cost_per_order", "packaging", "store_cost", "cm_before_store", "cm", "refund_amt", "on_time"]
slim = o[keep].copy()
for c in ["gmv", "discount", "delivery_fee", "net_revenue", "rider_cost_per_order", "store_cost",
          "cm_before_store", "cm", "refund_amt"]:
    slim[c] = slim[c].round(2)
slim["date"] = slim["date"].dt.strftime("%Y-%m-%d")
slim.to_csv("dashboard/orders_slim.csv.gz", index=False, compression="gzip")

users = cust[["customer_id", "city"]].merge(exp[["customer_id", "experiment_group"]], on="customer_id")
users.to_csv("dashboard/users.csv", index=False)

sl = slim[slim["since_launch"]]
print("rows:", len(slim))
print("total night store cost allocated (expect 2,060,800):", round(slim["store_cost"].sum()))
print("margin per order since launch (expect night -21.52, day 97.17):")
print(sl.groupby("is_night")["cm"].mean().round(2))
print("file size:", round(os.path.getsize("dashboard/orders_slim.csv.gz") / 1e6, 1), "MB")