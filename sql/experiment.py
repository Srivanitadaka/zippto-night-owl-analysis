import numpy as np
import pandas as pd
from scipy import stats

pd.set_option("display.width", 250)
pd.set_option("display.float_format", lambda x: f"{x:,.4f}")

LAUNCH = pd.Timestamp("2026-09-28")
FD, CT = "free_delivery", "control"
GM = 0.22
rng = np.random.default_rng(42)

o = pd.read_csv("data/orders_clean.csv", parse_dates=["ts_ist", "date"])
exp = pd.read_csv("data/experiment_assignment.csv")
cust = pd.read_csv("data/customers.csv", parse_dates=["signup_date"])
users = exp.merge(cust, on="customer_id", how="left").set_index("customer_id")
g = users["experiment_group"]
n = g.value_counts()

def welch(a, b):
    d = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return d, d - 1.96 * se, d + 1.96 * se, 2 * (1 - stats.norm.cdf(abs(d / se)))

def boot_lift(a, b, reps=2000):
    a, b = a.to_numpy(), b.to_numpy()
    out = np.empty(reps)
    for i in range(reps):
        out[i] = rng.choice(a, len(a)).mean() / rng.choice(b, len(b)).mean() - 1
    return np.percentile(out, [2.5, 97.5]) * 100

print("=== A. RANDOMISATION CHECK ===")
print("group sizes:", n.to_dict(), "| 50/50 chi-square p =", round(stats.chisquare([n[FD], n[CT]]).pvalue, 3))
ct = pd.crosstab(users["city"], g)
print(ct)
print("city mix chi-square p =", round(stats.chi2_contingency(ct)[1], 3))
tenure = (LAUNCH - users["signup_date"]).dt.days
pre = o[~o["since_launch"]]
pre_orders = pre.groupby("customer_id").size().reindex(users.index, fill_value=0).astype(float)
pre_gmv = pre.groupby("customer_id")["gmv"].sum().reindex(users.index, fill_value=0).astype(float)
for name, s in [("days since signup at launch", tenure), ("pre-launch orders per user", pre_orders),
                ("pre-launch GMV per user", pre_gmv)]:
    d, lo, hi, p = welch(s[g == FD], s[g == CT])
    print(f"{name}: control {s[g == CT].mean():.3f} | free {s[g == FD].mean():.3f} | diff {d:.3f} [{lo:.3f}, {hi:.3f}] p={p:.3f}")

sl = o[o["since_launch"]].copy()
sl["cm_leak"] = sl["cm_before_store"] - GM * sl["refund_amt"]
nt, dy = sl[sl["is_night"]], sl[~sl["is_night"]]

def pu(df, col=None):
    s = df.groupby("customer_id").size() if col is None else df.groupby("customer_id")[col].sum()
    return s.reindex(users.index, fill_value=0).astype(float)

M = {
    "NIGHT conversion (share with >=1 night order)": (pu(nt) > 0).astype(float),
    "NIGHT orders per user": pu(nt),
    "NIGHT GMV per user (Rs)": pu(nt, "gmv"),
    "NIGHT contribution before store cost per user (Rs)": pu(nt, "cm_before_store"),
    "DAY orders per user": pu(dy),
    "DAY contribution per user (Rs)": pu(dy, "cm_before_store"),
    "TOTAL orders per user": pu(sl),
    "TOTAL contribution before store cost per user (Rs)": pu(sl, "cm_before_store"),
    "TOTAL contribution after refund leakage per user (Rs)": pu(sl, "cm_leak"),
}
res = []
for name, s in M.items():
    a, b = s[g == FD], s[g == CT]
    d, lo, hi, p = welch(a, b)
    llo, lhi = boot_lift(a, b)
    res.append(dict(metric=name, control=b.mean(), free_delivery=a.mean(), diff=d, ci_lo=lo, ci_hi=hi,
                    p_value=p, lift_pct=(a.mean() / b.mean() - 1) * 100, lift_ci_lo=llo, lift_ci_hi=lhi))
res = pd.DataFrame(res)
print("\n=== B. EFFECTS PER ASSIGNED USER (all assigned users, since launch) ===")
print(res.to_string(index=False))
res.to_csv("report/experiment_results.csv", index=False)

print("\n=== B2. NIGHT ORDER ECONOMICS BY GROUP (per order) ===")
ng = nt.assign(grp=nt["customer_id"].map(g))
print(ng.groupby("grp")[["gmv", "discount", "delivery_fee", "net_revenue", "cm_before_store"]].mean())
d, lo, hi, p = welch(ng.loc[ng.grp == FD, "gmv"], ng.loc[ng.grp == CT, "gmv"])
print(f"night AOV diff (free - control): {d:.2f} [{lo:.2f}, {hi:.2f}] p={p:.3f}")

print("\n=== C. NOVELTY CHECK: weekly night orders per assigned user ===")
wk = ng.groupby(["week", "grp"]).size().unstack()
per = wk.div(n.reindex(wk.columns), axis=1)
per["lift_pct"] = (per[FD] / per[CT] - 1) * 100
print(per)
lr = stats.linregress(per.index.to_numpy(dtype=float), per["lift_pct"].to_numpy())
print(f"trend in weekly lift: {lr.slope:.2f} pp per week (se {lr.stderr:.2f}, p={lr.pvalue:.3f})")
for lbl, idx in [("first 4 weeks", per.index[:4]), ("last 4 weeks", per.index[4:])]:
    lift = (wk.loc[idx, FD].sum() / n[FD]) / (wk.loc[idx, CT].sum() / n[CT]) - 1
    print(f"{lbl} lift: {lift * 100:.2f}%")
