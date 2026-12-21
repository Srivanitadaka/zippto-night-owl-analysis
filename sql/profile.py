import pandas as pd

df = pd.read_csv("data/orders.csv", dtype=str)
print("rows:", len(df))
print("columns:", list(df.columns))

for c in df.columns:
    if c.startswith(("source", "status", "is_test", "promo", "city", "promised")):
        print(f"\n--- {c} ---")
        print(df[c].value_counts(dropna=False).head(25))

src = [c for c in df.columns if c.startswith("source")][0]
ts = [c for c in df.columns if c.startswith("created")][0]
print("\n--- sample timestamps by source ---")
for s, g in df.groupby(src):
    print(s, len(g))
    print(g[ts].head(5).tolist())

print("\nexact duplicate rows:", df.duplicated().sum())
print("duplicate order_id (all rows):", df.duplicated("order_id").sum())
d = df[df.duplicated("order_id", keep=False)]
print("status combos for repeated order_ids:")
print(d.groupby("order_id")["status"].apply(lambda s: "+".join(sorted(s))).value_counts().head(10))