"""Mini-projet : prévision de consommation électrique (France) + intervalles + Monte-Carlo + export Excel.
Données publiques : éCO2mix national (RTE / ODRE, licence ouverte).
Usage :  python prevision_conso.py            (télécharge les données)
         python prevision_conso.py --demo     (données synthétiques, pour tester le code)
Installation : pip install pandas numpy scikit-learn openpyxl requests
"""
import sys, io, numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

URL = ("https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/"
       "eco2mix-national-cons-def/exports/csv?select=date_heure,consommation"
       "&where=date_heure%3E%3D%222022-01-01%22&limit=-1&delimiter=%3B")

def charger(demo):
    if demo:
        idx = pd.date_range("2022-01-01", "2024-12-31 23:30", freq="30min", tz="UTC")
        h = idx.hour + idx.minute/60
        y = 50000 + 9000*np.cos(2*np.pi*(idx.day_of_year-15)/365) + 6000*np.sin(2*np.pi*(h-6)/24) \
            - 4000*(idx.day_of_week>=5) + np.random.default_rng(0).normal(0, 900, len(idx))
        return pd.Series(y, index=idx, name="conso_MW")
    import requests
    r = requests.get(URL, timeout=120); r.raise_for_status()
    d = pd.read_csv(io.StringIO(r.text), sep=";")
    d["date_heure"] = pd.to_datetime(d["date_heure"], utc=True)
    return d.dropna().set_index("date_heure")["consommation"].sort_index().rename("conso_MW")

def horaire(s):
    return s.resample("1h").mean().dropna()

def features(s):
    df = pd.DataFrame({"y": s})
    df["heure"] = df.index.hour; df["jour_sem"] = df.index.day_of_week
    df["mois"] = df.index.month; df["jour_an"] = df.index.day_of_year
    df["lag_24h"] = s.shift(24); df["lag_168h"] = s.shift(168)
    df["moy_24h"] = s.shift(24).rolling(24).mean()
    return df.dropna()

def main():
    demo = "--demo" in sys.argv
    s = horaire(charger(demo)); df = features(s)
    cut = df.index.max() - pd.Timedelta(days=90)         # test = 90 derniers jours
    tr, te = df[df.index <= cut], df[df.index > cut]
    X = [c for c in df.columns if c != "y"]

    # 1) Référence naïve : même heure la semaine précédente
    mape = lambda a, b: float(np.mean(np.abs((a-b)/a))*100)
    m_naif = mape(te["y"], te["lag_168h"])

    # 2) Modèle + intervalles de prévision (régression quantile 5 % / 95 %)
    mod = GradientBoostingRegressor(n_estimators=300, max_depth=4, random_state=0).fit(tr[X], tr["y"])
    p50 = mod.predict(te[X]); m_mod = mape(te["y"], p50)
    q = {a: GradientBoostingRegressor(loss="quantile", alpha=a, n_estimators=200, max_depth=3,
         random_state=0).fit(tr[X], tr["y"]).predict(te[X]) for a in (0.05, 0.95)}
    couv = float(np.mean((te["y"] >= q[0.05]) & (te["y"] <= q[0.95]))*100)

    # 3) Monte-Carlo : distribution du volume à approvisionner sur les 7 prochains jours
    res = (tr["y"] - mod.predict(tr[X])).values
    rng = np.random.default_rng(1); n = 168
    base = p50[:n]
    sims = np.array([ (base + rng.choice(res, n)).sum() for _ in range(10000)]) / 1e3  # GWh
    p10, p50v, p90 = np.percentile(sims, [10, 50, 90])

    print(f"MAPE référence naïve (J-7) : {m_naif:.2f} %")
    print(f"MAPE modèle                : {m_mod:.2f} %  (amélioration {100*(m_naif-m_mod)/m_naif:.0f} %)")
    print(f"Couverture intervalle 90 % : {couv:.1f} %")
    print(f"Volume 7 jours (GWh) P10/P50/P90 : {p10:.0f} / {p50v:.0f} / {p90:.0f}")

    out = te[["y"]].copy(); out["prevision"] = p50; out["bas_5"] = q[0.05]; out["haut_95"] = q[0.95]
    out["naif_J7"] = te["lag_168h"]; out.index = out.index.tz_localize(None)
    out = out.reset_index().rename(columns={"index": "date_heure", "date_heure": "date_heure", "y": "reel_MW"})
    with pd.ExcelWriter("prevision_conso.xlsx", engine="openpyxl") as w:
        out.to_excel(w, sheet_name="Donnees", index=False)
        ws = w.book["Donnees"]
        ws["H1"], ws["I1"] = "Erreur % (formule)", "Erreur % naïf"
        for r in range(2, len(out)+2):
            ws[f"H{r}"] = f"=ABS(B{r}-C{r})/B{r}"; ws[f"I{r}"] = f"=ABS(B{r}-F{r})/B{r}"
        ws["K1"], ws["K2"], ws["K3"] = "MAPE modèle", f"=AVERAGE(H2:H{len(out)+1})", "=TEXT(K2,\"0.00%\")"
        ws["L1"], ws["L2"] = "MAPE naïf", f"=AVERAGE(I2:I{len(out)+1})"
        pd.DataFrame({"Volume_7j_GWh": sims}).describe(percentiles=[.1,.5,.9]).to_excel(w, sheet_name="MonteCarlo")
    print("Fichier créé : prevision_conso.xlsx (onglet Donnees : insérez un Tableau croisé dynamique par mois/heure)")

if __name__ == "__main__":
    main()
