import json
import numpy as np
import pandas as pd
from scipy import stats

pd.set_option("display.width", 220)
pd.set_option("display.float_format", lambda x: f"{x:,.1f}")

FD, CT = "free_delivery", "control"
costs = json.load(open("data/cost_sheet.json"))
STORE_NIGHT = costs["night_store_cost_per_store_per_night_inr"]

o = pd.read_csv("data/orders_clean.csv", parse_dates=["ts_ist", "date"])
cust = pd.read_csv("data/customers.csv")
exp = pd.read_csv("data/experiment_assignment.csv")
stores = pd.read_csv("data/stores.csv")

users = cust.merge(exp, on="customer_id")
users_n = users.groupby(["city", "experiment_group"]).size().unstack()
nt = o[o["since_launch"] & o["is_night"]].copy()
nt["grp"] = nt["customer_id"].map(users.set_index("customer_id")["experiment_group"])
weeks = sorted(nt["week"].unique())          # 9..16
future = [weeks[-1] + i for i in range(1, 5)]  # 17..20
stores_city = stores[stores["night_enabled"]].groupby("city").size()
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

wk = nt.groupby(["city", "week"]).size().unstack(fill_value=0)
print("=== Observed weekly night orders by city ===")
print(wk.loc[cities])

print("\n=== A. TREND FORECAST (linear trend on weeks 9-16, 80% prediction range) ===")
rows = []
x = np.array(weeks, dtype=float)
for c in cities:
    y = wk.loc[c, weeks].to_numpy(dtype=float)
    b, a = np.polyfit(x, y, 1)
    res = y - (a + b * x)
    s = np.sqrt((res ** 2).sum() / (len(x) - 2))
    sxx = ((x - x.mean()) ** 2).sum()
    tq = stats.t.ppf(0.9, len(x) - 2)
    for f in future:
        mid = a + b * f
        se = s * np.sqrt(1 + 1 / len(x) + (f - x.mean()) ** 2 / sxx)
        rows.append(dict(city=c, week=f, forecast=max(mid, 0), low=max(mid - tq * se, 0), high=mid + tq * se))
fa = pd.DataFrame(rows)
print(fa.pivot(index="city", columns="week", values="forecast").loc[cities])
tot = fa.groupby("week")[["forecast", "low", "high"]].sum()
print("\nAll cities (forecast / low / high):")
print(tot)
print("last observed week total:", int(wk[weeks[-1]].sum()), "| 4-week trend total:", round(tot["forecast"].sum()))

print("\n=== B. GROUP-BASED FORECAST (4 weeks, weeks 17-20) ===")
g = nt.groupby(["city", "week", "grp"]).size().unstack(fill_value=0)
last4 = weeks[-4:]
ctrl_rate, fd_rate = {}, {}
for c in cities:
    ctrl_rate[c] = g.loc[c].loc[last4, CT].sum() / 4 / users_n.loc[c, CT]
    fd_rate[c] = g.loc[c].loc[last4, FD].sum() / 4 / users_n.loc[c, FD]
base, hold, fee = {}, {}, {}
for c in cities:
    nC, nF = users_n.loc[c, CT], users_n.loc[c, FD]
    base[c] = (nC + nF) * ctrl_rate[c]                       # lift fades to 0
    hold[c] = nC * ctrl_rate[c] + nF * fd_rate[c]            # lift stays at last-4-week level
    fee[c] = (nC + nF) * ctrl_rate[c]                        # fee restored for everyone
last_lift = (nt[nt.week.isin(last4) & (nt.grp == FD)].shape[0] / users_n[FD].sum()) / \
            (nt[nt.week.isin(last4) & (nt.grp == CT)].shape[0] / users_n[CT].sum()) - 1
fb = pd.DataFrame({"last_week_actual": wk[weeks[-1]], "base: lift fades to 0": pd.Series(base),
                   "hold: lift stays": pd.Series(hold)}).loc[cities]
print(fb)
print(f"(lift in last 4 weeks: {last_lift * 100:.1f}%; per-week orders; 4 weeks = x4)")
print("totals per week - last actual:", int(wk[weeks[-1]].sum()), "| base:", round(sum(base.values())),
      "| hold:", round(sum(hold.values())))

print("\n=== C. 4-WEEK NIGHT PROFIT (Rs), weeks 17-20 ===")
cm = nt.groupby(["city", "grp"])["cm_before_store"].mean().unstack()
store_week = stores_city * 7 * STORE_NIGHT
out = []
for c in cities:
    nC, nF = users_n.loc[c, CT], users_n.loc[c, FD]
    # status quo: both groups keep their group's margin per order; lift fades to 0 (base) or holds
    sq_base = 4 * (nC * ctrl_rate[c] * cm.loc[c, CT] + nF * ctrl_rate[c] * cm.loc[c, FD] - store_week[c])
    sq_hold = 4 * (nC * ctrl_rate[c] * cm.loc[c, CT] + nF * fd_rate[c] * cm.loc[c, FD] - store_week[c])
    restore = 4 * ((nC + nF) * ctrl_rate[c] * cm.loc[c, CT] - store_week[c])
    out.append(dict(city=c, status_quo_lift_fades=sq_base, status_quo_lift_holds=sq_hold, restore_fee=restore,
                    store_cost_4wk=4 * store_week[c]))
pf = pd.DataFrame(out).set_index("city")
pf.loc["TOTAL"] = pf.sum()
pf["restore_fee_and_pause_HYD_GUR"] = [
    pf.loc[c, "restore_fee"] if c in ("Bengaluru", "Mumbai") else 0 for c in pf.index[:-1]] + [np.nan]
pf.loc["TOTAL", "restore_fee_and_pause_HYD_GUR"] = pf.loc[["Bengaluru", "Mumbai"], "restore_fee"].sum()
print(pf.round(0))

fa.assign(method="trend").to_csv("report/bonus_forecast_trend.csv", index=False)
pf.round(0).to_csv("report/bonus_forecast_profit.csv")