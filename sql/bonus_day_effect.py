import numpy as np
import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.float_format", lambda x: f"{x:,.4f}")
rng = np.random.default_rng(7)

o = pd.read_csv("data/orders_clean.csv", parse_dates=["ts_ist", "date"])
cust = pd.read_csv("data/customers.csv")
exp = pd.read_csv("data/experiment_assignment.csv")

day = o[~o["is_night"]]
pre = day[~day["since_launch"]].groupby("customer_id").size()      # weeks 1-8
post = day[day["since_launch"]].groupby("customer_id").size()      # weeks 9-16
night_users = set(o[o["since_launch"] & o["is_night"]]["customer_id"])

u = cust[["customer_id"]].copy()
u["pre"] = u["customer_id"].map(pre).fillna(0)
u["post"] = u["customer_id"].map(post).fillna(0)
u["night_user"] = u["customer_id"].isin(night_users)
u["delta"] = u["post"] - u["pre"]

print("=== DAY orders per customer: 8 weeks before vs 8 weeks after launch ===")
t = u.groupby("night_user")[["pre", "post", "delta"]].mean()
t["customers"] = u.groupby("night_user").size()
print(t)

a = u.loc[u.night_user, "delta"].to_numpy()
b = u.loc[~u.night_user, "delta"].to_numpy()
did = a.mean() - b.mean()
boots = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(2000)]
lo, hi = np.percentile(boots, [2.5, 97.5])
print(f"\nDifference-in-differences (night users minus others): {did:.4f} day orders per customer "
      f"(95% bootstrap CI {lo:.4f} to {hi:.4f})")

print("\n=== Within night users: day orders vs night orders ===")
nu = u[u.night_user].copy()
nu["night_orders"] = nu["customer_id"].map(o[o["since_launch"] & o["is_night"]].groupby("customer_id").size())
nu["tercile"] = pd.qcut(nu["night_orders"].rank(method="first"), 3, labels=["light", "medium", "heavy"])
print(nu.groupby("tercile", observed=True)[["night_orders", "pre", "post", "delta"]].mean())

print("\n=== Experiment view: day orders per assigned user since launch ===")
e = u.merge(exp, on="customer_id")
g = e.groupby("experiment_group")["post"].mean()
print(g)
print("note: this is the clean (randomised) test; the difference-in-differences above is observational.")

out = t.reset_index()
out["did"] = did
out["did_ci_lo"] = lo
out["did_ci_hi"] = hi
out.to_csv("report/bonus_day_effect.csv", index=False)