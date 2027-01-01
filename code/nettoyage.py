# Nettoyage des données
# A lancer depuis la racine du projet : python code/nettoyage.py


# ---------- 1. Importer les bibliothèques ----------
import logging
import warnings
import pandas as pd
import country_converter as coco

# Cacher les messages d'avertissement sans importance
warnings.filterwarnings("ignore", module="openpyxl")
logging.getLogger("country_converter").setLevel(logging.ERROR)

# ---------- 2. Charger les données ----------
fao = pd.read_csv("donnees/brutes/production_agricole.csv", low_memory=False)
pluie = pd.read_excel("donnees/brutes/precipitation.xlsx")
temp = pd.read_excel("donnees/brutes/temperature.xlsx")
hum = pd.read_excel("donnees/brutes/humidite.xlsx")

print(fao.shape)
print(fao.columns.tolist())
print(fao.head())

# ---------- 3. Garder seulement le rendement ----------
print(fao["Element"].unique())

fao = fao[fao["Element"] == "Yield"]
print(fao.shape)
cultures = ["Wheat", "Barley", "Maize (corn)", "Rice",
            "Potatoes", "Olives", "Tomatoes", "Oranges"]
fao = fao[fao["Item"].isin(cultures)]
print(sorted(fao["Item"].unique()))
# ---------- 4. Mettre les années en lignes ----------
# Si ton fichier a des colonnes Y1961, Y1962..., on les transforme en une seule colonne Year. S'il a déjà une colonne Year, rien ne change.
if "Year" not in fao.columns:
    colonnes_annees = [c for c in fao.columns if c[0] == "Y" and c[1:].isdigit()]
    fao = fao.melt(id_vars=["Area", "Item", "Unit"], value_vars=colonnes_annees,
                   var_name="Year", value_name="Value")
    fao["Year"] = fao["Year"].str[1:]

fao["Year"] = fao["Year"].astype(int)

# Tous les pays, de 1990 à 2025
fao = fao[fao["Year"].between(2000, 2025)]
print("Années :", fao["Year"].min(), "-", fao["Year"].max())
print(fao.head())

# ---------- 5. Mettre le rendement en kg/ha ----------
# Regarde d'abord l'unité. hg/ha (ou 100 g/ha) doit être divisé par 10.
print(fao["Unit"].unique())

# "No/An" = oeufs par animal : ce n'est pas un rendement agricole
fao = fao[fao["Unit"].isin(["kg/ha", "hg/ha", "100 g/ha"])].copy()

fao = fao.rename(columns={"Value": "yield_kg_ha"})
fao["yield_kg_ha"] = fao["yield_kg_ha"].astype(float)
a_diviser = fao["Unit"].isin(["hg/ha", "100 g/ha"])
fao.loc[a_diviser, "yield_kg_ha"] = fao.loc[a_diviser, "yield_kg_ha"] / 10

fao = fao[["Area", "Item", "Year", "yield_kg_ha"]]

# ---------- 6. Préparer les fichiers météo ----------
# Une fonction, utilisée trois fois : elle met les années en lignes et fait la moyenne des pays en double.
def preparer_meteo(df, nom_colonne):
    df = df.melt(id_vars=["code", "name"], var_name="Year", value_name=nom_colonne)
    df["Year"] = df["Year"].str[:4].astype(int)   # "1950-07" devient 1950
    return df.groupby(["code", "Year"], as_index=False)[nom_colonne].mean()

pluie = preparer_meteo(pluie, "precipitation_mm")
temp = preparer_meteo(temp, "avg_temp")
hum = preparer_meteo(hum, "humidity")

meteo = pluie.merge(temp, on=["code", "Year"])
meteo = meteo.merge(hum, on=["code", "Year"])
print(meteo.head())

# ---------- 7. Ajouter le code pays à la FAO ----------
# La météo utilise des codes (MAR), la FAO des noms (Morocco).
# "China" regroupe plusieurs zones : on garde seulement "China, mainland"
fao = fao[fao["Area"] != "China"].copy()

pays = fao["Area"].unique().tolist()
codes = coco.convert(pays, to="ISO3", not_found="inconnu")
correspondance = dict(zip(pays, codes))

# Deux noms mal reconnus : on donne le bon code nous-memes
correspondance["China, Taiwan Province of"] = "TWN"
correspondance["Naoero"] = "NRU"

# Certaines regions donnent une liste de codes : on les marque "inconnu"
for nom, code in correspondance.items():
    if isinstance(code, list):
        correspondance[nom] = "inconnu"
fao["code"] = fao["Area"].map(correspondance)

# Vérifie cette liste : ce doit être surtout des régions (World, Africa...)
print(fao[fao["code"] == "inconnu"]["Area"].unique())

# ---------- 8. Fusionner les données ----------
df = fao.merge(meteo, on=["code", "Year"], how="inner")
df = df.drop(columns="code")
print(df.shape)
print(df.head())

# ---------- 9. Valeurs manquantes ----------
print(df.isnull().sum())

df = df.dropna()

# ---------- 10. Doublons ----------
print("Doublons :", df.duplicated(subset=["Area", "Item", "Year"]).sum())

df = df.drop_duplicates(subset=["Area", "Item", "Year"])

# ---------- 11. Valeurs aberrantes ----------
# Un rendement nul ou négatif est retiré. Les valeurs très élevées sont seulement affichées : la tomate produit beaucoup plus que le blé, donc on compare culture par culture.
df = df[df["yield_kg_ha"] > 0]

groupe = df.groupby("Item")["yield_kg_ha"]
q1 = groupe.transform("quantile", 0.25)
q3 = groupe.transform("quantile", 0.75)
limite = q3 + 3 * (q3 - q1)

extremes = df[df["yield_kg_ha"] > limite]
print(len(extremes), "valeurs extrêmes")
print(extremes.sort_values("yield_kg_ha", ascending=False).head(10))

# ---------- 12. Enregistrer le dataset propre ----------
df = df.sort_values(["Area", "Item", "Year"])
df.to_csv("donnees/nettoyees/donnees_nettoyees.csv", index=False)

print(df.shape)
print(df.describe())