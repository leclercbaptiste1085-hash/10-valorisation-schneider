"""Valorisation de Schneider Electric : DCF (flux de trésorerie actualisés) et comparables boursiers.

Premier lancement : télécharge les données Yahoo Finance et les fige dans donnees/ (CSV).
Lancements suivants : relit ces CSV, donc le résultat est reproductible hors ligne.
Supprimer donnees/ pour mettre à jour.
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ICI = Path(__file__).parent
DONNEES, SORTIES = ICI / "donnees", ICI / "sorties"
SORTIES.mkdir(exist_ok=True)
BLEU, VERT, GRIS = "#1F5A8C", "#2E8B57", "#9AA5B1"
plt.rcParams.update({"font.family": "Calibri", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

SOCIETE, INDICE = "SU.PA", "^FCHI"
PAIRS = ["LR.PA", "SIE.DE", "ABBN.SW", "ETN", "EMR"]  # Legrand, Siemens, ABB, Eaton, Emerson

# Hypothèses de marché et de prévision : ce sont elles qu'on défend en entretien
HYP = {
    "taux_sans_risque": 0.035,   # OAT 10 ans, ordre de grandeur fin 2026 : à actualiser
    "prime_risque": 0.055,       # prime de risque du marché actions
    "cout_dette_avant_is": 0.035,
    "is": 0.25,
    "croissance": [0.07, 0.065, 0.06, 0.05, 0.04],  # croissance du CA sur 5 ans
    "g_infini": 0.025,           # croissance à l'infini (valeur terminale de Gordon)
}


def charger():
    """Télécharge une fois, puis relit les CSV figés."""
    if not (DONNEES / "comptes.csv").exists():
        import yfinance as yf
        DONNEES.mkdir(exist_ok=True)
        t = yf.Ticker(SOCIETE)
        lignes = {
            "chiffre_affaires": (t.financials, "Operating Revenue"),
            "ebit": (t.financials, "EBIT"),
            "ebitda": (t.financials, "Normalized EBITDA"),
            "amortissements": (t.cashflow, "Depreciation And Amortization"),
            "investissements": (t.cashflow, "Capital Expenditure"),
            "variation_bfr": (t.cashflow, "Change In Working Capital"),
            "dette_nette": (t.balance_sheet, "Net Debt"),
            "minoritaires": (t.balance_sheet, "Minority Interest"),
            "nb_actions": (t.balance_sheet, "Ordinary Shares Number"),
        }
        comptes = pd.DataFrame({k: df.loc[lig] for k, (df, lig) in lignes.items()}).sort_index().dropna(how="all") / 1e6
        comptes.index = comptes.index.year
        comptes.to_csv(DONNEES / "comptes.csv")
        cours = yf.download([SOCIETE, INDICE], start="2020-12-01", interval="1wk", auto_adjust=True, progress=False)["Close"]
        cours.to_csv(DONNEES / "cours_hebdo.csv")
        pairs = {p: {k: yf.Ticker(p).info.get(k) for k in ("enterpriseToEbitda", "forwardPE", "shortName")} for p in PAIRS}
        info = t.info
        marche = {"cours": info["currentPrice"], "bpa_prevu": info["forwardEps"], "pairs": pairs,
                  "date": str(cours.index[-1].date())}
        (DONNEES / "marche.json").write_text(json.dumps(marche, indent=1, ensure_ascii=False), encoding="utf-8")
    comptes = pd.read_csv(DONNEES / "comptes.csv", index_col=0)
    cours = pd.read_csv(DONNEES / "cours_hebdo.csv", index_col=0, parse_dates=True)
    marche = json.loads((DONNEES / "marche.json").read_text(encoding="utf-8"))
    return comptes, cours, marche


def beta(cours):
    """Bêta = covariance(action, marché) / variance(marché), rendements hebdomadaires sur 5 ans."""
    r = cours.pct_change().dropna().iloc[-260:]
    return r[SOCIETE].cov(r[INDICE]) / r[INDICE].var()


def cmpc(b, capi, dette_nette):
    ke = HYP["taux_sans_risque"] + b * HYP["prime_risque"]          # MEDAF
    kd = HYP["cout_dette_avant_is"] * (1 - HYP["is"])
    poids_fp = capi / (capi + dette_nette)
    return poids_fp * ke + (1 - poids_fp) * kd, ke, poids_fp


def dcf(comptes, wacc, g):
    """Prévision sur 5 ans à partir des ratios moyens des 3 derniers exercices."""
    d = comptes.iloc[-3:]
    ca = d["chiffre_affaires"]
    marge_ebit = (d["ebit"] / ca).mean()
    amort_ca = (d["amortissements"] / ca).mean()
    invest_ca = (-d["investissements"] / ca).mean()
    bfr_delta_ca = (-d["variation_bfr"] / ca.diff()).mean()  # BFR absorbé par euro de CA supplémentaire
    ca_prev, flux = comptes["chiffre_affaires"].iloc[-1], []
    for c in HYP["croissance"]:
        ca_n = ca_prev * (1 + c)
        fcff = ca_n * marge_ebit * (1 - HYP["is"]) + ca_n * (amort_ca - invest_ca) - (ca_n - ca_prev) * bfr_delta_ca
        flux.append(fcff)
        ca_prev = ca_n
    flux = np.array(flux)
    act = (1 + wacc) ** -np.arange(1, 6)
    vt = flux[-1] * (1 + g) / (wacc - g)                           # Gordon-Shapiro
    vu_flux, vu_vt = (flux * act).sum(), vt * act[-1]
    return {"flux": flux, "vu_flux": vu_flux, "vu_vt": vu_vt, "ve": vu_flux + vu_vt,
            "marge_ebit": marge_ebit, "invest_ca": invest_ca, "amort_ca": amort_ca, "bfr": bfr_delta_ca}


def par_action(ve, comptes):
    d = comptes.iloc[-1]
    return (ve - d["dette_nette"] - d["minoritaires"]) / d["nb_actions"]


if __name__ == "__main__":
    comptes, cours, marche = charger()
    derniers = comptes.iloc[-1]
    b = beta(cours)
    capi = marche["cours"] * derniers["nb_actions"]
    wacc, ke, poids = cmpc(b, capi, derniers["dette_nette"])
    base = dcf(comptes, wacc, HYP["g_infini"])
    prix_dcf = par_action(base["ve"], comptes)

    # DCF inversé : quel CMPC fait coller la valeur au cours ? (dichotomie)
    lo, hi = HYP["g_infini"] + 0.001, 0.20
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if par_action(dcf(comptes, mid, HYP["g_infini"])["ve"], comptes) > marche["cours"] else (lo, mid)
    wacc_implicite = mid

    # Table de sensibilité CMPC x g
    w_grid = wacc + np.array([-0.01, -0.005, 0, 0.005, 0.01])
    g_grid = np.array([0.015, 0.02, 0.025, 0.03, 0.035])
    table = pd.DataFrame([[par_action(dcf(comptes, w, g)["ve"], comptes) for g in g_grid] for w in w_grid],
                         index=[f"{w:.1%}" for w in w_grid], columns=[f"{g:.1%}" for g in g_grid])
    table.round(0).to_csv(SORTIES / "sensibilite_cmpc_g.csv", sep=";")

    # Comparables : multiples médians des pairs appliqués à Schneider
    ve_ebitda = [v["enterpriseToEbitda"] for v in marche["pairs"].values() if v["enterpriseToEbitda"]]
    per = [v["forwardPE"] for v in marche["pairs"].values() if v["forwardPE"]]
    prix_ve_ebitda = [par_action(m * derniers["ebitda"], comptes) for m in (min(ve_ebitda), np.median(ve_ebitda), max(ve_ebitda))]
    prix_per = [m * marche["bpa_prevu"] for m in (min(per), np.median(per), max(per))]

    # Graphique 1 : terrain de football (fourchettes de valeur par méthode)
    barres = [
        ("DCF (CMPC ±1 pt, g 1,5–3,5 %)", table.values.min(), table.values.max(), prix_dcf),
        ("VE/EBITDA des pairs", prix_ve_ebitda[0], prix_ve_ebitda[2], prix_ve_ebitda[1]),
        ("PER prévisionnel des pairs", prix_per[0], prix_per[2], prix_per[1]),
    ]
    fig, ax = plt.subplots(figsize=(8, 3))
    for i, (lib, lo, hi, mid) in enumerate(barres):
        ax.barh(i, hi - lo, left=lo, color=[BLEU, VERT, GRIS][i], height=0.5)
        ax.plot(mid, i, "k|", ms=18)
    ax.axvline(marche["cours"], color="firebrick", ls="--")
    ax.text(marche["cours"], -0.45, f" cours {marche['cours']:.0f} €", color="firebrick")
    ax.set_yticks(range(3), [x[0] for x in barres])
    ax.set(xlabel="€ par action", title="Schneider Electric : fourchettes de valeur par méthode")
    fig.tight_layout(); fig.savefig(SORTIES / "1_terrain_de_football.png", dpi=300); plt.close(fig)

    # Graphique 2 : composition de la valeur d'entreprise
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.bar(["Flux 5 ans", "Valeur terminale"], [base["vu_flux"] / 1e3, base["vu_vt"] / 1e3], color=[BLEU, GRIS])
    ax.set(ylabel="Md€", title=f"La valeur terminale pèse {base['vu_vt']/base['ve']:.0%} de la valeur")
    fig.tight_layout(); fig.savefig(SORTIES / "2_poids_valeur_terminale.png", dpi=300); plt.close(fig)

    # Contrôles
    assert 0 < wacc < ke, "le CMPC doit être inférieur au coût des fonds propres"
    assert table.iloc[0, -1] > table.iloc[-1, 0], "valeur plus haute quand CMPC bas et g haut"
    assert abs(par_action(derniers["dette_nette"] + derniers["minoritaires"], comptes)) < 1e-9

    print(f"Données au {marche['date']}, cours {marche['cours']} €")
    print(f"Bêta {b:.2f} ; coût des fonds propres {ke:.2%} ; poids fonds propres {poids:.0%} ; CMPC {wacc:.2%}")
    print(f"Marge EBIT {base['marge_ebit']:.1%}, invest. {base['invest_ca']:.1%} du CA, amort. {base['amort_ca']:.1%}, BFR {base['bfr']:.1%} du CA en plus")
    print("Flux FCFF prévus (M€) :", base["flux"].round(0))
    print(f"VE {base['ve']/1e3:.1f} Md€ dont VT {base['vu_vt']/base['ve']:.0%} ; valeur DCF {prix_dcf:.0f} €/action")
    print(f"VE/EBITDA pairs {np.round(ve_ebitda,1)} -> {prix_ve_ebitda[1]:.0f} € ; PER pairs {np.round(per,1)} -> {prix_per[1]:.0f} €")
    print(f"DCF inversé : le cours implique un CMPC de {wacc_implicite:.2%} (g = {HYP['g_infini']:.1%})")
    print(table.round(0))
