import json
import numpy as np
import pandas as pd

pd.set_option("display.width", 250)
pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

LAUNCH = pd.Timestamp("2026-09-28")
FD, CT = "free_delivery", "control"
costs = json.load(open("data/cost_sheet.json"))
STORE_NIGHT = costs["night_store_cost_per_store_per_night_inr"]

o = pd.read_csv("data/orders_clean.csv", parse_dates=["ts_ist", "date"])
stores = pd.read_csv("data/stores.csv")
exp = pd.read_csv("data/experiment_assignment.csv")
cust = pd.read_csv("data/customers.csv", parse_dates=["signup_date"])
users = exp.merge(cust, on="customer_id", how="left").set_index("customer_id")
g = users["experiment_group"]

sl = o[o["since_launch"]].copy()
nt = sl[sl["is_night"]].copy()
nt["grp"] = nt["customer_id"].map(g)
nt["home_city"] = nt["customer_id"].map(users["city"])
n_nights = (o["date"].max() - LAUNCH).days + 1
stores_by_city = stores[stores["night_enabled"]].groupby("city").size()
store_cost_city = stores_by_city * n_nights * STORE_NIGHT

print("=== A. BREAK-EVEN ORDERS PER STORE-NIGHT ===")
a = pd.DataFrame({
    "night_orders": nt.groupby("city").size(),
    "orders_per_store_night": nt.groupby("city").size() / (stores_by_city * n_nights),
    "cm_before_store": nt.groupby("city")["cm_before_store"].mean(),
})
a["break_even_orders_per_store_night"] = STORE_NIGHT / a["cm_before_store"]
print(a)
print("night orders placed outside the customer's home city:", round((nt["home_city"] != nt["city"]).mean() * 100, 2), "%")

print("\n=== B. PROFIT SCENARIOS (night only, since launch, Rs) ===")
p0 = nt.groupby("city")["cm_before_store"].sum() - store_cost_city
ctrl = nt[nt["grp"] == CT]
ctrl_users = users[g == CT].groupby("city").size()
ctrl_rate = ctrl.groupby("home_city").size() / ctrl_users
ctrl_cm = ctrl.groupby("city")["cm_before_store"].mean()
orders1 = users.groupby("city").size() * ctrl_rate
p1 = orders1 * ctrl_cm - store_cost_city
closed = ["Hyderabad", "Gurugram"]
p2, p3 = p0.copy(), p1.copy()
p2[closed] = 0
p3[closed] = 0
sc = pd.DataFrame({
    "S0 status quo": p0,
    "S1 restore Rs25 fee, demand back to control": p1,
    "S2 close Hyderabad+Gurugram": p2,
    "S3 both": p3,
})
sc.loc["TOTAL"] = sc.sum()
print(sc)

print("\n=== C. REGRESSION-ADJUSTED EXPERIMENT CHECK ===")
pre = o[~o["since_launch"]].groupby("customer_id").size().reindex(users.index, fill_value=0)
tenure = (LAUNCH - users["signup_date"]).dt.days
X = pd.concat([
    pd.Series(1.0, index=users.index, name="const"),
    (g == FD).astype(float).rename("fd"),
    tenure.rename("tenure"),
    pre.rename("pre_orders"),
    pd.get_dummies(users["city"], drop_first=True).astype(float),
], axis=1).to_numpy(dtype=float)

def ols_hc1(y, X):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ beta
    xtxi = np.linalg.inv(X.T @ X)
    meat = (X * e[:, None]).T @ (X * e[:, None])
    n, k = X.shape
    V = xtxi @ meat @ xtxi * n / (n - k)
    return beta, np.sqrt(np.diag(V))

def pu(df, col=None):
    s = df.groupby("customer_id").size() if col is None else df.groupby("customer_id")[col].sum()
    return s.reindex(users.index, fill_value=0).astype(float)

for name, s in {
    "NIGHT orders per user": pu(nt),
    "NIGHT contribution before store per user": pu(nt, "cm_before_store"),
    "TOTAL contribution before store per user": pu(sl, "cm_before_store"),
}.items():
    beta, se = ols_hc1(s.to_numpy(), X)
    base = s[g == CT].mean()
    print(f"{name}: adjusted diff {beta[1]:.4f} [{beta[1] - 1.96 * se[1]:.4f}, {beta[1] + 1.96 * se[1]:.4f}] "
          f"= {beta[1] / base * 100:.2f}% of control mean")