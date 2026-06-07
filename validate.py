"""Reference implementation for Question 2 — validate math before C++ submission."""

import csv
import math
from pathlib import Path

NOTIONAL = 100.0
SEMI_ANNUAL_DAYS = 180


def dcf(t1, t2):
    return (t2 - t1) / 360.0


def parse_tenor(s):
    s = s.strip()
    n = int(s[:-1])
    unit = s[-1]
    if unit == "D":
        return n
    if unit == "W":
        return n * 7
    if unit == "M":
        return n * 30
    if unit == "Y":
        return n * 360
    raise ValueError(f"Unknown tenor: {s}")


def parse_freq(s):
    return int(s.strip()[:-1])


def read_input(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    n = int(rows[0][0].strip())
    quotes = []
    for row in rows[1 : 1 + n]:
        quotes.append(
            {
                "tenor": row[0],
                "days": parse_tenor(row[0]),
                "cash": float(row[1]) / 100.0,
                "swap": float(row[2]) / 100.0,
            }
        )
    eval_t = int(rows[1 + n][0])
    swap_row = rows[2 + n]
    swap = {
        "fixed_rate": float(swap_row[0]) / 100.0,
        "maturity_days": parse_tenor(swap_row[1]),
        "fixed_freq_months": parse_freq(swap_row[2]),
        "float_freq_months": parse_freq(swap_row[3]),
    }
    return quotes, eval_t, swap


def bootstrap_cash(quotes):
    return [1.0 / (1.0 + q["cash"] * dcf(0, q["days"])) for q in quotes]


def semi_annual_schedule(maturity):
    if maturity < SEMI_ANNUAL_DAYS:
        return [maturity]
    dates = []
    t = SEMI_ANNUAL_DAYS
    while t < maturity:
        dates.append(t)
        t += SEMI_ANNUAL_DAYS
    dates.append(maturity)
    return dates


def forward_rate(df_fn, t1, t2):
    return (df_fn(t1) / df_fn(t2) - 1.0) / dcf(t1, t2)


def interp_pillar_log_df(pillars, t):
    """Linear on log(DF) using bootstrapped pillars only."""
    days = [p[0] for p in pillars]
    log_dfs = [math.log(p[1]) for p in pillars]
    if t <= days[0]:
        return math.exp(log_dfs[0])
    if t >= days[-1]:
        return math.exp(log_dfs[-1])
    for i in range(len(days) - 1):
        if days[i] <= t <= days[i + 1]:
            w = (t - days[i]) / (days[i + 1] - days[i])
            return math.exp(log_dfs[i] + w * (log_dfs[i + 1] - log_dfs[i]))
    return math.exp(log_dfs[-1])


def bootstrap_swap(quotes):
    pillars = [(0, 1.0)]

    def get_df(t):
        if t == 0:
            return 1.0
        for d, df in pillars:
            if d == t:
                return df
        return interp_pillar_log_df(pillars, t)

    for q in quotes:
        T = q["days"]
        p = q["swap"]
        schedule = semi_annual_schedule(T)

        if T < SEMI_ANNUAL_DAYS:
            pillars.append((T, 1.0 / (1.0 + p * dcf(0, T))))
            continue

        # Telescoping sum: floating leg PV = 1 - DF(T) for aligned semi-annual legs
        a_known = 0.0
        prev = 0
        for pay in schedule[:-1]:
            a_known += get_df(pay) * dcf(prev, pay)
            prev = pay

        dcf_n = dcf(prev, schedule[-1])
        pillars.append((T, (1.0 - p * a_known) / (p * dcf_n + 1.0)))

    pillar_map = dict(pillars)
    return [pillar_map[q["days"]] for q in quotes]


def find_segment(days, t):
    if t <= days[0]:
        return 0
    if t >= days[-1]:
        return len(days) - 2
    for i in range(len(days) - 1):
        if days[i] <= t <= days[i + 1]:
            return i
    return len(days) - 2


def lagrange_quad(t, x0, y0, x1, y1, x2, y2):
    l0 = (t - x1) * (t - x2) / ((x0 - x1) * (x0 - x2))
    l1 = (t - x0) * (t - x2) / ((x1 - x0) * (x1 - x2))
    l2 = (t - x0) * (t - x1) / ((x2 - x0) * (x2 - x1))
    return y0 * l0 + y1 * l1 + y2 * l2


def interp_log_df(days, log_dfs, t, method):
    if t <= days[0]:
        return math.exp(log_dfs[0])
    if t >= days[-1]:
        return math.exp(log_dfs[-1])

    i = find_segment(days, t)
    use_linear = method == "linear" or i == 0 or i >= len(days) - 2
    if use_linear:
        t0, t1 = days[i], days[i + 1]
        w = (t - t0) / (t1 - t0)
        return math.exp(log_dfs[i] + w * (log_dfs[i + 1] - log_dfs[i]))

    t_left, t_right = days[i], days[i + 1]
    w = (t_right - t) / (t_right - t_left)
    q_i = lagrange_quad(
        t, days[i - 1], log_dfs[i - 1], days[i], log_dfs[i], days[i + 1], log_dfs[i + 1]
    )
    q_ip1 = lagrange_quad(
        t, days[i], log_dfs[i], days[i + 1], log_dfs[i + 1], days[i + 2], log_dfs[i + 2]
    )
    return math.exp(w * q_i + (1.0 - w) * q_ip1)


def make_df_fn(days, pillar_dfs, method):
    log_dfs = [math.log(df) for df in pillar_dfs]
    return lambda t: interp_log_df(days, log_dfs, t, method)


def payment_schedule(maturity_days, freq_months):
    step = freq_months * 30
    dates = []
    t = step
    while t < maturity_days:
        dates.append(t)
        t += step
    dates.append(maturity_days)
    return dates


def price_swap(df_fn, swap):
    fixed_sched = payment_schedule(swap["maturity_days"], swap["fixed_freq_months"])
    float_sched = payment_schedule(swap["maturity_days"], swap["float_freq_months"])

    pv_fixed = 0.0
    prev = 0
    for t in fixed_sched:
        pv_fixed += NOTIONAL * swap["fixed_rate"] * dcf(prev, t) * df_fn(t)
        prev = t

    pv_float = 0.0
    prev = 0
    for t in float_sched:
        accrual = dcf(prev, t)
        f = forward_rate(df_fn, prev, t)
        pv_float += NOTIONAL * f * accrual * df_fn(t)
        prev = t

    annuity = 0.0
    prev = 0
    for t in fixed_sched:
        annuity += df_fn(t) * dcf(prev, t)
        prev = t

    float_pv = 0.0
    prev = 0
    for t in float_sched:
        accrual = dcf(prev, t)
        f = forward_rate(df_fn, prev, t)
        float_pv += f * accrual * df_fn(t)
        prev = t

    par = float_pv / annuity
    return pv_float - pv_fixed, par


def d_lagrange_d_yj(t, x_nodes, j):
    x0, x1, x2 = x_nodes
    if j == 0:
        return (t - x1) * (t - x2) / ((x0 - x1) * (x0 - x2))
    if j == 1:
        return (t - x0) * (t - x2) / ((x1 - x0) * (x1 - x2))
    return (t - x0) * (t - x1) / ((x2 - x0) * (x2 - x1))


def d_df_d_pillar(days, log_dfs, t, method):
    n = len(days)
    pillar_dfs = [math.exp(y) for y in log_dfs]
    d = [0.0] * n
    if t <= days[0]:
        d[0] = 1.0
        return d
    if t >= days[-1]:
        d[-1] = 1.0
        return d

    for k in range(n):
        if t == days[k]:
            d[k] = 1.0
            return d

    i = find_segment(days, t)
    use_linear = method == "linear" or i == 0 or i >= len(days) - 2
    if use_linear:
        alpha = (t - days[i]) / (days[i + 1] - days[i])
        df_t = math.exp(log_dfs[i] + alpha * (log_dfs[i + 1] - log_dfs[i]))
        d[i] = (1.0 - alpha) * df_t / pillar_dfs[i]
        d[i + 1] = alpha * df_t / pillar_dfs[i + 1]
        return d

    t_left, t_right = days[i], days[i + 1]
    w = (t_right - t) / (t_right - t_left)
    nodes_i = [days[i - 1], days[i], days[i + 1]]
    nodes_ip1 = [days[i], days[i + 1], days[i + 2]]

    d_ln = [0.0] * n
    for local_j in range(3):
        d_ln[i - 1 + local_j] += w * d_lagrange_d_yj(t, nodes_i, local_j)
        d_ln[i + local_j] += (1.0 - w) * d_lagrange_d_yj(t, nodes_ip1, local_j)

    df_t = interp_log_df(days, log_dfs, t, "aq")
    for j in range(n):
        if d_ln[j] != 0.0:
            d[j] = df_t * d_ln[j] / pillar_dfs[j]
    return d


def cash_bootstrap_jacobian(quotes):
    n = len(quotes)
    jac = [[0.0] * n for _ in range(n)]
    for i, q in enumerate(quotes):
        df = 1.0 / (1.0 + q["cash"] * dcf(0, q["days"]))
        jac[i][i] = -dcf(0, q["days"]) * df * df
    return jac


def interp_with_jacobian(node_days, node_dfs, d_node_dfs, t):
    """Linear on log(DF). node_dfs[j] is scalar, d_node_dfs[j] is vector length n."""
    n = len(d_node_dfs[0])
    if t <= node_days[0]:
        return node_dfs[0], d_node_dfs[0][:]
    if t >= node_days[-1]:
        return node_dfs[-1], d_node_dfs[-1][:]

    for i in range(len(node_days) - 1):
        if node_days[i] <= t <= node_days[i + 1]:
            alpha = (t - node_days[i]) / (node_days[i + 1] - node_days[i])
            ln_df = math.log(node_dfs[i]) + alpha * (math.log(node_dfs[i + 1]) - math.log(node_dfs[i]))
            df_t = math.exp(ln_df)
            d_df = [0.0] * n
            coeff_i = (1.0 - alpha) * df_t / node_dfs[i]
            coeff_ip1 = alpha * df_t / node_dfs[i + 1]
            for q in range(n):
                d_df[q] = coeff_i * d_node_dfs[i][q] + coeff_ip1 * d_node_dfs[i + 1][q]
            return df_t, d_df
    return node_dfs[-1], d_node_dfs[-1][:]


def swap_bootstrap_jacobian(quotes):
    n = len(quotes)
    days = [q["days"] for q in quotes]
    dfs = [0.0] * n
    d_dfs_d_p = [[0.0] * n for _ in range(n)]
    d_dfs_d_dfs = [[0.0] * n for _ in range(n)]

    for k, q in enumerate(quotes):
        T = q["days"]
        p = q["swap"]
        schedule = semi_annual_schedule(T)

        if T < SEMI_ANNUAL_DAYS:
            dfs[k] = 1.0 / (1.0 + p * dcf(0, T))
            d_dfs_d_p[k][k] = -dcf(0, T) * dfs[k] ** 2
            continue

        node_days = [0] + days[:k]
        node_dfs = [1.0] + dfs[:k]
        d_node = [[0.0] * n for _ in range(k + 1)]
        for j in range(k):
            d_node[j + 1][j] = 1.0

        a_known = 0.0
        d_ak = [0.0] * n
        prev = 0

        for pay in schedule[:-1]:
            dcf_p = dcf(prev, pay)
            df_p, d_df_p = interp_with_jacobian(node_days, node_dfs, d_node, pay)
            a_known += df_p * dcf_p
            for q in range(n):
                d_ak[q] += dcf_p * d_df_p[q]
            prev = pay

        dcf_n = dcf(prev, schedule[-1])
        num = 1.0 - p * a_known
        den = p * dcf_n + 1.0
        dfs[k] = num / den
        d_dfs_d_p[k][k] = (-a_known * den - num * dcf_n) / (den * den)

        for j in range(k):
            d_dfs_d_dfs[k][j] = -p * d_ak[j] / den

    return d_dfs_d_p, d_dfs_d_dfs, dfs


def compute_risk(quotes, pillar_dfs, curve_type, method, swap):
    n = len(quotes)
    days = [q["days"] for q in quotes]
    log_dfs = [math.log(df) for df in pillar_dfs]

    if curve_type == "cash":
        quote_to_pillar = cash_bootstrap_jacobian(quotes)
    else:
        d_pillar_d_q, d_dfs_d_dfs, _ = swap_bootstrap_jacobian(quotes)
        quote_to_pillar = [[0.0] * n for _ in range(n)]
        for k in range(n):
            for q in range(n):
                quote_to_pillar[k][q] = d_pillar_d_q[k][q]
                for j in range(k):
                    quote_to_pillar[k][q] += d_dfs_d_dfs[k][j] * quote_to_pillar[j][q]

    fixed_sched = payment_schedule(swap["maturity_days"], swap["fixed_freq_months"])
    float_sched = payment_schedule(swap["maturity_days"], swap["float_freq_months"])

    d_pv_d_df = {}

    prev = 0
    for t in fixed_sched:
        d_pv_d_df[t] = d_pv_d_df.get(t, 0.0) - NOTIONAL * swap["fixed_rate"] * dcf(prev, t)
        prev = t

    prev = 0
    for t in float_sched:
        d_pv_d_df[t] = d_pv_d_df.get(t, 0.0) - NOTIONAL
        if prev > 0:
            d_pv_d_df[prev] = d_pv_d_df.get(prev, 0.0) + NOTIONAL
        prev = t

    risks = [0.0] * n
    for t, d_pv in d_pv_d_df.items():
        d_interp = d_df_d_pillar(days, log_dfs, t, method)
        for q_idx in range(n):
            d_df_d_q = sum(d_interp[j] * quote_to_pillar[j][q_idx] for j in range(n))
            risks[q_idx] += d_pv * d_df_d_q

    return risks


def bump_check_central(quotes, pillar_dfs, curve_type, method, swap, bump=1e-6):
    """Central-difference bump — debug only, never used in C++ submission."""
    n = len(quotes)
    days = [q["days"] for q in quotes]
    bumped = []
    for i in range(n):
        q_up = [dict(q) for q in quotes]
        q_dn = [dict(q) for q in quotes]
        if curve_type == "cash":
            q_up[i]["cash"] += bump
            q_dn[i]["cash"] -= bump
            dfs_up = bootstrap_cash(q_up)
            dfs_dn = bootstrap_cash(q_dn)
        else:
            q_up[i]["swap"] += bump
            q_dn[i]["swap"] -= bump
            dfs_up = bootstrap_swap(q_up)
            dfs_dn = bootstrap_swap(q_dn)
        pv_up, _ = price_swap(make_df_fn(days, dfs_up, method), swap)
        pv_dn, _ = price_swap(make_df_fn(days, dfs_dn, method), swap)
        bumped.append((pv_up - pv_dn) / (2.0 * bump))
    return bumped


def run():
    base = Path(__file__).parent
    quotes, eval_t, swap = read_input(base / "Input.csv")
    days = [q["days"] for q in quotes]

    cash_dfs = bootstrap_cash(quotes)
    swap_dfs = bootstrap_swap(quotes)

    q1, pv, par = [], [], []
    for pillar_dfs in [cash_dfs, swap_dfs]:
        for method in ["linear", "aq"]:
            df_fn = make_df_fn(days, pillar_dfs, method)
            q1.append(df_fn(eval_t))
            p, r = price_swap(df_fn, swap)
            pv.append(p)
            par.append(r)

    risks = {
        "cash_lin": compute_risk(quotes, cash_dfs, "cash", "linear", swap),
        "cash_aq": compute_risk(quotes, cash_dfs, "cash", "aq", swap),
        "swap_lin": compute_risk(quotes, swap_dfs, "swap", "linear", swap),
        "swap_aq": compute_risk(quotes, swap_dfs, "swap", "aq", swap),
    }

    print("Q1 DF(784):", q1)
    print("PV:", pv)
    print("Par:", par)

    for key in risks:
        ana = risks[key]
        bum = bump_check_central(
            quotes,
            cash_dfs if "cash" in key else swap_dfs,
            "cash" if "cash" in key else "swap",
            "linear" if "lin" in key else "aq",
            swap,
        )
        max_err = max(abs(a - b) for a, b in zip(ana, bum))
        print(f"Risk {key} max central-diff error: {max_err:.2e}")
        for i, q in enumerate(quotes):
            if abs(ana[i] - bum[i]) > 1.0:
                print(f"  {q['tenor']}: ana={ana[i]:.3f} central={bum[i]:.3f}")

    write_output(base / "Output.csv", q1, pv, par, risks)
    return q1, pv, par, risks


def write_output(path, q1, pv, par, risks):
    rows = [q1, pv, par]
    for i in range(14):
        rows.append(
            [
                risks["cash_lin"][i],
                risks["cash_aq"][i],
                risks["swap_lin"][i],
                risks["swap_aq"][i],
            ]
        )
    with open(path, "w", newline="") as f:
        for row in rows:
            f.write(",".join(f"{v:.15f}" for v in row) + "\n")


if __name__ == "__main__":
    run()
