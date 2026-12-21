import pandas as pd

df = pd.read_csv("data/orders.csv", dtype=str)
df["has_z"] = df["created_at"].str.endswith("Z")

print("=== 1. timestamp format by source ===")
print(pd.crosstab(df["source_system"], df["has_z"]))
print(df["created_at"].str.len().value_counts())

print("\n=== 2. how repeated order_ids differ ===")
cols = [c for c in df.columns if c != "has_z"]
dups = df[df.duplicated("order_id", keep=False)].sort_values("order_id")
nonexact = dups[~dups.duplicated(subset=cols, keep=False)]
print("order_ids repeated but not identical:", nonexact["order_id"].nunique())
print("columns that differ within repeated order_ids:")
for c in cols:
    n = dups.groupby("order_id")[c].nunique(dropna=False)
    print(f"  {c}: {(n > 1).sum()}")
print(nonexact.head(10).to_string())

print("\n=== 3. refunds ===")
ref = df[df.status == "REFUNDED"]
deliv_ids = set(df.loc[df.status == "DELIVERED", "order_id"])
print("refund rows:", len(ref), "| unique ids:", ref.order_id.nunique())
print("refund ids also found as DELIVERED:", ref.order_id.isin(deliv_ids).sum())
print(ref.head(6).to_string())
df["gmv_f"] = pd.to_numeric(df["gmv"])
print(df.groupby("status")["gmv_f"].describe())

print("\n=== 4. does Z really mean UTC? ===")
t = pd.to_datetime(df["created_at"].str.replace("Z", "", regex=False))
ist = t.where(~df["has_z"], t + pd.Timedelta(hours=5, minutes=30))
launch = pd.Timestamp("2026-09-28")
pre_conv = ist[ist < launch]
pre_raw = t[t < launch]
print("before launch, hour<4 if Z rows converted to IST:", (pre_conv.dt.hour < 4).sum(), "of", len(pre_conv))
print("before launch, hour<4 if Z rows NOT converted   :", (pre_raw.dt.hour < 4).sum(), "of", len(pre_raw))
print("date range (IST):", ist.min(), "->", ist.max())

print("\n=== 5. missing values and oddities ===")
print(df.drop(columns=["has_z", "gmv_f"]).isna().sum())
print(df.groupby("status")["delivered_minutes"].apply(lambda s: s.isna().sum()))
print(df["delivery_fee"].value_counts().head(8))