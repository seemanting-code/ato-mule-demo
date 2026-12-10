#!/usr/bin/env python3
"""
gen_ato_mule.py - synthetic account-takeover (ATO) -> mule cash-out dataset.

WHY: portfolio demo (project ato-mule-demo) for a SQL + Python fraud-scoring
walkthrough. All data is synthetic and random; no real people, accounts or
wallet addresses. Seeded, so every run produces the same dataset.

OUTPUT (data/ next to this script):
  accounts.csv         300,000 rows: account_id, country, created_date
  security_events.csv   22,703 rows: account_id, time, event_type, device_id, ip_country
  withdrawals.csv      159,459 rows: account_id, time, amount_usd, destination_address

PLANTED SIGNAL (Oct 1 - Dec 31, 2026):
  * 1,000 ATO accounts: a 2fa_reset from a foreign IP country, then 10-60 min
    later the account is drained to a first-time destination.
      - 400 drains go to 57 known mule addresses (each gets 3+ distinct senders)
      - 600 drains go to one-off destinations
  * Decoys: 500 legit 2fa_reset events (home country), 80 new_device events,
    200 large legit withdrawals to OLD (previously used) addresses.
  * Trap: U262063 has a foreign 2fa_reset + new_device, then one large
    withdrawal 5 days later. It looks suspicious but is legit.
  * Background: normal events and 1-3 withdrawals per active account.
  * Mule addresses are the only destinations shared by multiple accounts;
    103,372 unique destinations in total.

Requires: Python 3 + pandas (numpy comes with pandas). Runs in well under a minute.
Usage: python gen_ato_mule.py
"""
import os
import numpy as np
import pandas as pd

SEED = 42
N_ACCOUNTS = 300_000
N_EVENTS = 22_703
N_WITHDRAWALS = 159_459
N_WD_ACCOUNTS = 91_246                      # distinct accounts with a withdrawal
N_ATO, N_ATO_MULE, N_MULES = 1000, 400, 57
N_LEGIT_2FA, N_NEW_DEVICE, N_LARGE_LEGIT = 500, 80, 200
N_UNIQUE_DEST = 103_372
EV_TOTALS = {"2fa_reset": 8229, "new_device": 7283, "password_change": 7191}
BG_FOREIGN_RATE = {"2fa_reset": 0.054, "new_device": 0.11, "password_change": 0.11}
TRAP = "U262063"
START = pd.Timestamp("2026-10-01")
END = pd.Timestamp("2026-12-31 23:59:59")
SPAN = int((END - START).total_seconds())

COUNTRIES = {"SG": 61340, "US": 39088, "GB": 28140, "HK": 22443, "JP": 19516,
             "DE": 16847, "IN": 14129, "AU": 14070, "KR": 11261, "CA": 8635,
             "BR": 8531, "NL": 8513, "FR": 8348, "TR": 5713, "VN": 5678,
             "MY": 5601, "ID": 5568, "NG": 5552, "PH": 5519, "TH": 5508}
CC = list(COUNTRIES)
CP = np.array(list(COUNTRIES.values()), float)
CP /= CP.sum()


def fmt(sec):
    return (START + pd.to_timedelta(sec, unit="s")).dt.strftime("%Y-%m-%d %H:%M:%S")


def main():
    rng = np.random.default_rng(SEED)

    # ---------------- accounts ----------------
    ids = np.array([f"U{i:06d}" for i in range(1, N_ACCOUNTS + 1)])
    country = rng.choice(CC, N_ACCOUNTS, p=CP)
    ndays = (pd.Timestamp("2026-09-30") - pd.Timestamp("2019-01-01")).days
    off = (ndays * np.sqrt(rng.random(N_ACCOUNTS))).astype(int)  # more recent signups
    created = pd.Timestamp("2019-01-01") + pd.to_timedelta(off, unit="D")
    accounts = pd.DataFrame({"account_id": ids, "country": country,
                             "created_date": created.strftime("%Y-%m-%d")})
    trap_idx = int(TRAP[1:]) - 1

    def foreign_of(h):
        out = rng.choice(CC, len(h), p=CP)
        bad = out == h
        while bad.any():
            out[bad] = rng.choice(CC, int(bad.sum()), p=CP)
            bad = out == h
        return out

    def devices(n):
        return np.array([f"D{x:06d}" for x in rng.integers(0, 1_000_000, n)])

    # ---------------- ATO accounts ----------------
    pool = np.delete(np.arange(N_ACCOUNTS), trap_idx)
    ato_idx = rng.choice(pool, N_ATO, replace=False)
    ato_ids = ids[ato_idx]
    ato_t = rng.integers(0, SPAN - 3600, N_ATO)           # leaves room for the drain
    ato_dt = rng.integers(10 * 60, 60 * 60, N_ATO)         # drain 10-60 min later

    # ---------------- security events ----------------
    ev = []

    def add(acc, t, typ, ip, dev=None):
        ev.append(pd.DataFrame({"account_id": acc, "t": t, "event_type": typ,
                                "device_id": devices(len(acc)) if dev is None else dev,
                                "ip_country": ip}))

    add(ato_ids, ato_t, "2fa_reset", foreign_of(country[ato_idx]))   # the ATO signal

    rest = np.setdiff1d(pool, ato_idx)
    dec = rng.choice(rest, N_LEGIT_2FA - 1, replace=False)           # legit 2fa decoys
    add(ids[dec], rng.integers(0, SPAN, len(dec)), "2fa_reset", country[dec])
    trap_t = int((pd.Timestamp("2026-11-05 04:47:32") - START).total_seconds())
    trap_dev = np.array(["D488733"])
    add(np.array([TRAP]), np.array([trap_t]), "2fa_reset", np.array(["NL"]), trap_dev)
    add(np.array([TRAP]), np.array([trap_t + 120]), "new_device", np.array(["NL"]), trap_dev)
    nd = rng.choice(rest, N_NEW_DEVICE - 1, replace=False)           # new_device decoys
    add(ids[nd], rng.integers(0, SPAN, len(nd)), "new_device", country[nd])

    have = pd.concat(ev).event_type.value_counts()
    for typ, total in EV_TOTALS.items():                             # background noise
        n = total - int(have.get(typ, 0))
        idx = rng.integers(0, N_ACCOUNTS, n)
        ip = country[idx].copy()
        f = rng.random(n) < BG_FOREIGN_RATE[typ]
        ip[f] = foreign_of(country[idx][f])
        add(ids[idx], rng.integers(0, SPAN, n), typ, ip)

    sec = pd.concat(ev, ignore_index=True).sort_values("t", kind="stable")
    sec["time"] = fmt(sec.pop("t"))
    sec = sec[["account_id", "time", "event_type", "device_id", "ip_country"]].reset_index(drop=True)
    assert len(sec) == N_EVENTS, len(sec)

    # ---------------- destinations ----------------
    used = set()

    def addrs(n):
        out = []
        while len(out) < n:
            a = f"0x{int(rng.integers(0, 2**32)):08x}"
            if a not in used:
                used.add(a)
                out.append(a)
        return np.array(out, dtype=object)

    mules = addrs(N_MULES)
    wts = rng.lognormal(0, 0.8, N_MULES)
    extra = rng.choice(N_MULES, N_ATO_MULE - 3 * N_MULES, p=wts / wts.sum())
    mule_assign = np.concatenate([np.repeat(np.arange(N_MULES), 3), extra])  # each mule >= 3
    perm = rng.permutation(N_ATO)
    ato_dest = np.empty(N_ATO, object)
    ato_dest[perm[:N_ATO_MULE]] = mules[rng.permutation(mule_assign)]
    ato_dest[perm[N_ATO_MULE:]] = addrs(N_ATO - N_ATO_MULE)
    drain = pd.DataFrame({"account_id": ato_ids, "t": ato_t + ato_dt,
                          "amount_usd": np.round(rng.uniform(500, 24600, N_ATO), 2),
                          "destination_address": ato_dest})

    # ---------------- background withdrawals ----------------
    R = N_WITHDRAWALS - N_ATO - N_LARGE_LEGIT - 1            # background rows (1 = trap)
    n_acc = N_WD_ACCOUNTS - N_ATO - 1
    bg_acc = rng.choice(rest, n_acc, replace=False)
    cnt = np.ones(n_acc, int)                                # 1..3 withdrawals each
    extra_rows = R - n_acc
    k3 = int(round(extra_rows * 0.25 / 2))
    k2 = extra_rows - 2 * k3
    sh = rng.permutation(n_acc)
    cnt[sh[:k3]] = 3
    cnt[sh[k3:k3 + k2]] = 2
    assert cnt.sum() == R
    amt = np.empty(R)
    todo = np.ones(R, bool)
    while todo.any():                                        # lognormal, 50 <= amt < 5000
        amt[todo] = rng.lognormal(5.71, 1.05, int(todo.sum()))
        todo = (amt < 50) | (amt >= 5000)
    bg = pd.DataFrame({"account_id": np.repeat(bg_acc, cnt), "t": rng.integers(0, SPAN, R),
                       "amount_usd": np.round(amt, 2)})
    bg = bg.sort_values(["account_id", "t"], kind="stable").reset_index(drop=True)
    bg["k"] = bg.groupby("account_id").cumcount()
    # Some 2nd/3rd withdrawals reuse the account's first address; hit the unique total exactly.
    n_fresh = N_UNIQUE_DEST - N_MULES - (N_ATO - N_ATO_MULE) - 1
    reuse = np.zeros(R, bool)
    reuse[rng.choice(np.flatnonzero(bg.k.values > 0), R - n_fresh, replace=False)] = True
    dest = np.empty(R, object)
    dest[~reuse] = addrs(int((~reuse).sum()))
    bg["destination_address"] = dest
    first = bg.groupby("account_id").destination_address.transform("first")
    bg.loc[reuse, "destination_address"] = first[reuse]
    sizes = bg.groupby("account_id").account_id.transform("size")

    # 200 large legit withdrawals to OLD addresses (used earlier by the same account)
    firsts = bg[(bg.k == 0) & (sizes <= 2)]
    pick = firsts.iloc[rng.choice(len(firsts), N_LARGE_LEGIT, replace=False)]
    lt = np.minimum(pick.t.values + rng.integers(86400, 40 * 86400, N_LARGE_LEGIT), SPAN)
    lt = np.maximum(lt, pick.t.values + 3600)
    large = pd.DataFrame({"account_id": pick.account_id.values, "t": lt,
                          "amount_usd": np.round(rng.uniform(5000, 20000, N_LARGE_LEGIT), 2),
                          "destination_address": pick.destination_address.values})

    # trap: foreign 2fa_reset + new_device, large withdrawal 5 days later, legit
    trap = pd.DataFrame({"account_id": [TRAP], "t": [trap_t + 5 * 86400],
                         "amount_usd": [13177.6], "destination_address": addrs(1)})

    wd = pd.concat([bg.drop(columns="k"), drain, large, trap], ignore_index=True)
    wd = wd.sort_values("t", kind="stable")
    wd["time"] = fmt(wd.pop("t"))
    wd = wd[["account_id", "time", "amount_usd", "destination_address"]].reset_index(drop=True)
    assert len(wd) == N_WITHDRAWALS, len(wd)
    assert wd.destination_address.nunique() == N_UNIQUE_DEST, wd.destination_address.nunique()

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(out, exist_ok=True)
    accounts.to_csv(os.path.join(out, "accounts.csv"), index=False)
    sec.to_csv(os.path.join(out, "security_events.csv"), index=False)
    wd.to_csv(os.path.join(out, "withdrawals.csv"), index=False)
    print(f"accounts={len(accounts):,} security_events={len(sec):,} "
          f"withdrawals={len(wd):,} -> {out}")


if __name__ == "__main__":
    main()
