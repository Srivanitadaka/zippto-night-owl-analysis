import json
import pandas as pd

RAW = "data/orders.csv"
LAUNCH = pd.Timestamp("2026-09-28")   # 00:00 IST
START = pd.Timestamp("2026-08-03")
CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
costs = json.load(open("data/cost_sheet.json"))

log = []
def note(step, issue, affected, before, after, fix):
    log.append({"step": step, "issue": issue, "rows_affected": affected,
                "rows_before": before, "rows_after": after, "fix": fix})

raw = pd.read_csv(RAW, dtype=str)
df = raw.copy()
n_raw = len(df)

# 1. UTC vs IST timestamps
is_utc = df["created_at"].str.endswith("Z")
ts = pd.to_datetime(df["created_at"].str.replace("Z", "", regex=False), format="ISO8601")
df["ts_ist"] = ts.where(~is_utc, ts + pd.Timedelta(hours=5, minutes=30))
n_utc = int(is_utc.sum())
note(1, "UTC timestamps (legacy_pos, 'Z') mixed with IST (app)", n_utc, n_raw, n_raw,
     "converted UTC rows to IST (+5:30)")

# 2. City spellings
canon = df["city"].str.strip().str.lower().map(CITY_MAP)
assert canon.notna().all(), df.loc[canon.isna(), "city"].unique()
note(2, "13 city spellings", int((df["city"] != canon).sum()), n_raw, n_raw,
     "mapped to 4 canonical cities")
df["city"] = canon

# 3. Duplicates (by order_id; prefer the app copy)
exact_raw = int(raw.duplicated().sum())
df["_pri"] = (df["source_system"] != "app").astype(int)
df = df.sort_values(["order_id", "_pri"], kind="mergesort")
dup = df.duplicated("order_id", keep="first")
n_dup = int(dup.sum())
before = len(df)
df = df[~dup].drop(columns="_pri")
note(3, f"Duplicate rows ({exact_raw} exact copies + {n_dup - exact_raw} same order in both systems / different city spelling)",
     n_dup, before, len(df), "kept one row per order_id")

# 4. Test orders
test = df["is_test"].str.lower() == "true"
before = len(df)
note(4, "Test orders (is_test = True)", int(test.sum()), before, before - int(test.sum()), "dropped")
df = df[~test].copy()

# numeric columns
for c in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    df[c] = pd.to_numeric(df[c])

# 5. Cancelled orders
canc = df["status"] == "CANCELLED"
note(5, "Cancelled orders (not delivered)", int(canc.sum()), len(df), len(df) - int(canc.sum()), "excluded")
df = df[~canc].copy()
assert df["status"].isin(["DELIVERED", "REFUNDED"]).all()

# 6. Refunds: separate negative rows, id + '-R'
ref = df[df["status"] == "REFUNDED"].copy()
o = df[df["status"] == "DELIVERED"].copy()
ref["order_id_orig"] = ref["order_id"].str.replace(r"-R$", "", regex=True)
assert ref["order_id_orig"].is_unique
unmatched = int((~ref["order_id_orig"].isin(o["order_id"])).sum())
note(6, "Refunds stored as separate negative rows (order_id + '-R')", len(ref), len(df), len(o),
     f"split out and linked to the original order ({unmatched} unmatched)")
o["refund_amt"] = o["order_id"].map(-ref.set_index("order_id_orig")["gmv"]).fillna(0.0)
ref["order_ts_ist"] = ref["order_id_orig"].map(o.set_index("order_id")["ts_ist"])

# derived columns on delivered orders
o["date"] = o["ts_ist"].dt.normalize()
o["hour"] = o["ts_ist"].dt.hour
o["is_night"] = o["hour"] < 4
o["since_launch"] = o["ts_ist"] >= LAUNCH
o["week"] = (o["date"] - START).dt.days // 7 + 1
o["hour_band"] = pd.cut(o["hour"], [-1, 3, 7, 16, 21, 23],
                        labels=["Night 00-03", "Early 04-07", "Day 08-16", "Evening 17-21", "Late 22-23"])
rider = pd.read_csv("data/cost_rider_by_hour.csv")
o = o.merge(rider, on="hour", how="left")
assert o["rider_cost_per_order"].notna().all()
o["net_revenue"] = costs["gross_margin_on_goods"] * (o["gmv"] - o["discount"]) + o["delivery_fee"]
o["cm_before_store"] = o["net_revenue"] - o["rider_cost_per_order"] - costs["packaging_cost_per_order"]
stores = pd.read_csv("data/stores.csv")
o = o.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")

# derived columns on refund rows: use the ORIGINAL order's time
ref["is_night"] = ref["order_ts_ist"].dt.hour < 4
ref["since_launch"] = ref["order_ts_ist"] >= LAUNCH

o.to_csv("data/orders_clean.csv", index=False)
ref.to_csv("data/refunds_clean.csv", index=False)
logdf = pd.DataFrame(log)
logdf.to_csv("report/cleaning_log.csv", index=False)

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 120)
print("=== CLEANING LOG ===")
print(logdf.to_string(index=False))
print("\nQ1  delivered orders after cleaning:", len(o))
print("Q10 duplicate rows removed:", n_dup)
print("Q11 raw rows with UTC timestamps:", n_utc)

print("\n=== CHECKS ===")
print("delivered orders in night hours BEFORE launch (expect ~0):",
      int(((~o["since_launch"]) & o["is_night"]).sum()))
print("delivered orders: first/last:", o["ts_ist"].min(), "->", o["ts_ist"].max())
sl = o[o["since_launch"]]
print("since launch, night orders by night_enabled store:")
print(sl[sl["is_night"]].groupby("night_enabled").size())
print("since launch, night orders by city:")
print(sl[sl["is_night"]].groupby("city").size())
print("max orders per refund id:", ref["order_id_orig"].value_counts().max())