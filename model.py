"""Tax wedge and payback model for solar equipment used by small businesses.

For each country and system, the tax-inclusive price is the reference (tax-exclusive)
price times a weighted tax factor:

    factor = sum_i share_i * (1 + duty_i + other_levies) * (1 + vat_i)
    wedge  = factor - 1
    payback_with_tax = reference_price * factor / annual_savings

Reference prices and annual savings come from the capstone dataset. Component cost
shares are assumptions and are varied in a Monte Carlo run, together with every rate
that has a low/high range in data/tax_rates.csv.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
RNG = np.random.default_rng(2026)
N_SIM = 10_000
CONCENTRATION = 15  # low concentration = wide spread of cost shares around the assumption
BASE_PAYBACK_YRS = 3.0  # illustrative payback used to express the tax effect in months

COUNTRIES = ["Cameroon", "Nigeria", "Ghana", "Kenya", "Zambia"]

# Assumed cost shares of the tax-exclusive system price (sum to 1).
SHARES = {
    "Solar Refrigeration": {"fridge": 0.60, "panel": 0.25, "battery": 0.10, "bos": 0.05},
    "Solar Water Pump": {"pump": 0.55, "panel": 0.35, "inverter_controller": 0.05, "bos": 0.05},
    "Larger SHS (50Wp+)": {"panel": 0.30, "battery": 0.35, "inverter_controller": 0.20, "bos": 0.15},
    "Small SHS (3-49Wp)": {"panel": 0.30, "battery": 0.30, "inverter_controller": 0.15, "bos": 0.25},
}
SHORT = {
    "Solar Refrigeration": "Solar fridge",
    "Solar Water Pump": "Solar water pump",
    "Larger SHS (50Wp+)": "Larger home system",
    "Small SHS (3-49Wp)": "Small home system",
}

rates = pd.read_csv(ROOT / "data" / "tax_rates.csv")
levies = pd.read_csv(ROOT / "data" / "other_levies_and_vat.csv").set_index("country")
cap = pd.read_csv(ROOT / "data" / "capstone_solar_financial_impact.csv")
cap = cap[cap.Country.isin(COUNTRIES)].copy()


def rate(country, comp, col):
    row = rates[(rates.country == country) & (rates.component == comp)]
    return float(row.iloc[0][col]) / 100


def factor(country, system, duty_col="duty_pct", drop=(), shares=None, overrides=None):
    """Weighted tax factor. drop: subset of {'duty','vat','levies'} set to zero."""
    shares = shares or SHARES[system]
    other = 0 if "levies" in drop else levies.loc[country, "other_levies_pct"] / 100
    total = 0.0
    for comp, s in shares.items():
        d = 0 if "duty" in drop else rate(country, comp, duty_col)
        v = 0 if "vat" in drop else rate(country, comp, "vat_pct")
        if overrides and comp in overrides:
            d, v = overrides[comp]
        total += s * (1 + d + other) * (1 + v)
    return total


rows = []
for _, r in cap.iterrows():
    c, sys_ = r.Country, r.System_Type
    price, sav = r.Avg_System_Price_USD, r.Annual_Savings_USD
    pb0 = price / sav
    f = factor(c, sys_)
    f_lo = factor(c, sys_, "duty_low")
    f_hi = factor(c, sys_, "duty_high")
    std_vat = levies.loc[c, "standard_vat_pct"] / 100
    # Illustrative lapse of all exemptions: standard VAT everywhere and at least 10% duty.
    lapse = {comp: (max(rate(c, comp, "duty_pct"), 0.10), std_vat) for comp in SHARES[sys_]}
    f_lapse = factor(c, sys_, overrides=lapse)
    # Policy test: exempt productive-use appliances (fridge, pump) like panels.
    f_pue = factor(c, sys_, overrides={"fridge": (0, 0), "pump": (0, 0)})
    rows.append({
        "country": c, "system": SHORT[sys_], "sme_type": r.SME_Type,
        "reference_price_usd": price, "annual_savings_usd": round(sav, 2),
        "payback_single_price_yrs": round(pb0, 2),
        "tax_wedge_pct": round((f - 1) * 100, 1),
        "extra_months_at_3yr_payback": round(BASE_PAYBACK_YRS * (f - 1) * 12, 1),
        "wedge_vat_registered_pct": round((factor(c, sys_, drop=("vat",)) - 1) * 100, 1),
        "tax_wedge_low_pct": round((f_lo - 1) * 100, 1),
        "tax_wedge_high_pct": round((f_hi - 1) * 100, 1),
        "price_with_tax_usd": round(price * f, 0),
        "payback_with_tax_yrs": round(pb0 * f, 2),
        "extra_years": round(pb0 * (f - 1), 2),
        "extra_months": round(pb0 * (f - 1) * 12, 1),
        "wedge_no_duty_pct": round((factor(c, sys_, drop=("duty",)) - 1) * 100, 1),
        "wedge_no_vat_pct": round((factor(c, sys_, drop=("vat",)) - 1) * 100, 1),
        "wedge_no_levies_pct": round((factor(c, sys_, drop=("levies",)) - 1) * 100, 1),
        "wedge_if_exemptions_lapse_pct": round((f_lapse - 1) * 100, 1),
        "payback_if_exemptions_lapse_yrs": round(pb0 * f_lapse, 2),
        "wedge_if_appliances_exempt_pct": round((f_pue - 1) * 100, 1),
        "payback_if_appliances_exempt_yrs": round(pb0 * f_pue, 2),
    })
res = pd.DataFrame(rows)

# Validation against published price effects (same model, scenario matching each study).
val = []
for sys_ in ["Small SHS (3-49Wp)", "Larger SHS (50Wp+)"]:
    # Kenya 2020-21: VAT (16%) reinstated on stand-alone solar; duty unchanged.
    f0 = factor("Kenya", sys_)
    f1 = factor("Kenya", sys_, overrides={k: (rate("Kenya", k, "duty_pct"), 0.16) for k in SHARES[sys_]})
    val.append({"check": "Kenya: VAT reinstated on solar kits", "system": SHORT[sys_],
                "model_price_rise_pct": round((f1 / f0 - 1) * 100, 1),
                "published_pct": "10-24 (KEREA and GOGLA 2021)"})
    # Nigeria 2021: importers report paying duty and VAT despite exemptions (high case).
    val.append({"check": "Nigeria: taxes as charged at port (high case)", "system": SHORT[sys_],
                "model_price_rise_pct": round((factor("Nigeria", sys_, "duty_high",
                    overrides={k: (rate("Nigeria", k, "duty_high"), 0.075) for k in SHARES[sys_]}) - 1) * 100, 1),
                "published_pct": "15-40 (ACE TAF 2021)"})
val = pd.DataFrame(val)
val.to_csv(OUT / "validation.csv", index=False)

# Monte Carlo: shares ~ Dirichlet(centred on assumption, concentration 50); rates ~ U(low, high).
mc = []
for c in COUNTRIES:
    for sys_, base in SHARES.items():
        comps = list(base)
        alpha = np.array([base[k] for k in comps]) * CONCENTRATION
        sh = RNG.dirichlet(alpha, N_SIM)
        other = levies.loc[c, "other_levies_pct"] / 100
        tot = np.zeros(N_SIM)
        for j, comp in enumerate(comps):
            lo, hi = rate(c, comp, "duty_low"), rate(c, comp, "duty_high")
            d = RNG.uniform(lo, hi, N_SIM) if hi > lo else np.full(N_SIM, lo)
            v = rate(c, comp, "vat_pct")
            tot += sh[:, j] * (1 + d + other) * (1 + v)
        r = cap[(cap.Country == c) & (cap.System_Type == sys_)].iloc[0]
        pb = r.Avg_System_Price_USD / r.Annual_Savings_USD * tot
        mc.append({"country": c, "system": SHORT[sys_],
                   "wedge_p5_pct": round((np.percentile(tot, 5) - 1) * 100, 1),
                   "wedge_median_pct": round((np.median(tot) - 1) * 100, 1),
                   "wedge_p95_pct": round((np.percentile(tot, 95) - 1) * 100, 1),
                   "payback_p5_yrs": round(np.percentile(pb, 5), 2),
                   "payback_median_yrs": round(np.median(pb), 2),
                   "payback_p95_yrs": round(np.percentile(pb, 95), 2)})
mc = pd.DataFrame(mc)

res.to_csv(OUT / "results_by_country_system.csv", index=False)
mc.to_csv(OUT / "monte_carlo_ranges.csv", index=False)

# ---- Figures -----------------------------------------------------------------
order = list(SHORT.values())
colors = {"Cameroon": "#4C2A85", "Nigeria": "#1B7F5C", "Ghana": "#C9871F", "Kenya": "#B23A48", "Zambia": "#2C6FB7"}

fig, ax = plt.subplots(figsize=(9, 4.8))
w = 0.16
x = np.arange(len(order))
for i, c in enumerate(COUNTRIES):
    sub = res[res.country == c].set_index("system").loc[order]
    m = mc[mc.country == c].set_index("system").loc[order]
    ax.bar(x + (i - 2) * w, sub.tax_wedge_pct, w, label=c, color=colors[c])
    ax.errorbar(x + (i - 2) * w, sub.tax_wedge_pct,
                yerr=[sub.tax_wedge_pct - m.wedge_p5_pct, m.wedge_p95_pct - sub.tax_wedge_pct],
                fmt="none", ecolor="#333", elinewidth=0.8, capsize=2)
ax.set_xticks(x, order)
ax.set_ylabel("Taxes as % of tax-exclusive price")
ax.set_title("Tax wedge by system and country (bars: central rates; lines: 5th-95th percentile)")
ax.legend(frameon=False, ncol=5, fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig1_tax_wedge.png", dpi=200)

fig, ax = plt.subplots(figsize=(9, 4.8))
for i, c in enumerate(COUNTRIES):
    sub = res[res.country == c].set_index("system").loc[order]
    ax.bar(x + (i - 2) * w, sub.extra_months_at_3yr_payback, w, label=c, color=colors[c])
ax.set_xticks(x, order)
ax.set_ylabel("Extra months (system that pays back in 3 years tax-free)")
ax.set_title("Extra payback time caused by taxes, for a system with a 3-year tax-free payback")
ax.legend(frameon=False, ncol=5, fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig2_extra_payback_months.png", dpi=200)

fridge = res[res.system == "Solar fridge"].set_index("country").loc[COUNTRIES]
fig, ax = plt.subplots(figsize=(9, 4.5))
cols = [("tax_wedge_pct", "All taxes (central)"), ("wedge_no_duty_pct", "Without import duty"),
        ("wedge_no_vat_pct", "Without VAT"), ("wedge_if_appliances_exempt_pct", "Fridge exempted like panels")]
for i, (col, lab) in enumerate(cols):
    ax.bar(np.arange(5) + (i - 1.5) * 0.2, fridge[col], 0.2, label=lab)
ax.set_xticks(np.arange(5), COUNTRIES)
ax.set_ylabel("Taxes as % of tax-exclusive price")
ax.set_title("Solar fridge: removing one tax at a time")
ax.legend(frameon=False, fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(OUT / "fig3_fridge_ablation.png", dpi=200)

pd.set_option("display.width", 220)
print(res[["country", "system", "payback_single_price_yrs", "tax_wedge_pct", "tax_wedge_low_pct",
           "tax_wedge_high_pct", "payback_with_tax_yrs", "extra_months", "wedge_if_exemptions_lapse_pct",
           "payback_if_appliances_exempt_yrs"]].to_string(index=False))
print()
print(mc.to_string(index=False))
