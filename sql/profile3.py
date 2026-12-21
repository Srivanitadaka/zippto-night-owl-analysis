import pandas as pd

df = pd.read_csv("data/orders.csv", dtype=str)
df["has_z"] = df["created_at"].str.endswith("Z")
t = pd.to_datetime(df["created_at"].str.replace("Z", "", regex=False), format="ISO8601")
df["ts_ist"] = t.where(~df["has_z"], t + pd.Timedelta(hours=5, minutes=30))
launch = pd.Timestamp("2026-09-28")

print("=== 4. does Z really mean UTC? ===")
pre = df[df["ts_ist"] < launch]
print("night-hour (0-3) rows before launch, Z converted to IST:", (pre["ts_ist"].dt.hour < 4).sum(), "of", len(pre))
pre_raw = t[t < launch]
print("same, if Z rows were NOT converted:", (pre_raw.dt.hour < 4).sum(), "of", len(pre_raw))
print("date range (IST):", df["ts_ist"].min(), "->", df["ts_ist"].max())
d = df[df.duplicated("order_id", keep=False)]
g = d.groupby("order_id")["ts_ist"].nunique()
print("repeated order_ids whose IST times still differ:", (g > 1).sum(), "of", len(g))
post = df[df["ts_ist"] >= launch]
print("night-hour rows since launch by source:")
print(post[post["ts_ist"].dt.hour < 4].groupby("source_system").size())

print("\n=== 5. refunds linked to orders ===")
ref = df[df["status"] == "REFUNDED"].drop_duplicates("order_id").copy()
ref["base_id"] = ref["order_id"].str.replace("-R", "", regex=False)
orig = df[df["status"] == "DELIVERED"].drop_duplicates("order_id").set_index("order_id")
m = ref.join(orig[["gmv", "ts_ist", "store_id", "city"]], on="base_id", rsuffix="_orig")
print("refunds with a matching delivered order:", m["gmv_orig"].notna().sum(), "of", len(m))
ratio = -pd.to_numeric(m["gmv"]) / pd.to_numeric(m["gmv_orig"])
print("refund as share of original GMV:")
print(ratio.describe())
lag = (m["ts_ist"] - m["ts_ist_orig"]).dt.total_seconds() / 3600
print("refund time minus order time (hours):")
print(lag.describe())
print("refunds with a different store than the order:", (m["store_id"] != m["store_id_orig"]).sum())

print("\n=== 6. test orders and missing values ===")
print(df.groupby(["is_test", "status"]).size())
print(df.drop(columns=["has_z", "ts_ist"]).isna().sum())
print(df["delivery_fee"].value_counts().head(8))