from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Prévision des rendements", page_icon="🌾", layout="wide")

RACINE = Path(__file__).parent.parent
CULTURES = {"Barley": "🌾 Orge", "Maize (corn)": "🌽 Maïs", "Olives": "🫒 Olives",
            "Oranges": "🍊 Oranges", "Potatoes": "🥔 Pommes de terre",
            "Rice": "🍚 Riz", "Tomatoes": "🍅 Tomates", "Wheat": "🌾 Blé"}


@st.cache_data
def charger_donnees():
    return pd.read_csv(RACINE / "donnees/nettoyees/donnees_nettoyees.csv")


@st.cache_resource
def charger_modele():
    return joblib.load(RACINE / "modeles/random_forest.joblib")


def nombre(v):
    return f"{v:,.0f}".replace(",", " ")


df, m = charger_donnees(), charger_modele()

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:wght@600;800&family=Nunito+Sans:wght@400;700&display=swap');
.stApp {background: linear-gradient(#DCEEF2 0, #F7FAF4 420px); font-family: 'Nunito Sans', sans-serif;}
header[data-testid="stHeader"] {background: transparent;}
.block-container {max-width: 1100px; padding-top: 2rem;}
h1, h2, h3 {font-family: 'Fraunces', serif !important; color: #1F4D36 !important;}
.entete {border-radius: 28px; padding: 38px 40px 70px; margin-bottom: 24px; color: #fff;
  background: repeating-radial-gradient(ellipse at 50% 190%, #2F6B45 0 22px, #1F4D36 22px 44px);}
.entete h1 {color: #fff !important; font-size: clamp(2rem, 4vw, 3.2rem); margin: 0; padding: 0;}
.entete p {font-size: 1.1rem; margin: 10px 0 0; color: #F6E7B0;}
div[data-testid="stVerticalBlockBorderWrapper"] {background: #fff; border-radius: 20px;}
.stButton button {width: 100%; background: #E8B931; color: #2B2112; border: none;
  border-radius: 14px; padding: .8rem; font-weight: 700;}
.stButton button:hover {background: #D6A51C; color: #2B2112;}
.resultat {background: #1F4D36; color: #fff; border-radius: 24px; padding: 30px;
  text-align: center; border-bottom: 10px solid #E8B931; margin-bottom: 16px;}
.resultat b {display: block; font: 800 clamp(2.6rem, 6vw, 4.4rem) 'Fraunces', serif; color: #F6D365;}
</style>
<div class="entete">
  <h1>Que donnera la récolte ?</h1>
  <p>Prévision des rendements agricoles à partir de la météo</p>
</div>
""", unsafe_allow_html=True)

gauche, droite = st.columns([1, 1], gap="large")

with gauche:
    with st.container(border=True):
        st.subheader("Votre champ")
        liste = sorted(df["Area"].unique())
        pays = st.selectbox("Pays", liste,
                            index=liste.index("Morocco") if "Morocco" in liste else 0)
        culture = st.selectbox("Culture", sorted(df[df.Area == pays].Item.unique()),
                               format_func=lambda c: CULTURES.get(c, c))
        histo = df[(df.Area == pays) & (df.Item == culture)].sort_values("Year")
        dernier = histo.iloc[-1]
        cle = f"{pays}-{culture}"  # les valeurs suivent le pays et la culture

        st.subheader("La météo de l’année")
        annee = st.slider("Année", 2000, 2027, int(dernier.Year), key="a" + cle)
        pluie = st.number_input("🌧️ Précipitations (mm)", 0.0, 6000.0,
                                float(dernier.precipitation_mm), key="p" + cle)
        temp = st.slider("🌡️ Température moyenne (°C)", -10.0, 40.0,
                         float(dernier.avg_temp), 0.1, key="t" + cle)
        hum = st.slider("💧 Humidité (%)", 0.0, 100.0,
                        float(dernier.humidity), 0.1, key="h" + cle)
        lancer = st.button("Prévoir le rendement")

with droite:
    if lancer:
        x = pd.DataFrame([{"Area": pays, "Item": culture, "Year": annee,
                           "precipitation_mm": pluie, "avg_temp": temp,
                           "humidity": hum}])[m["colonnes"]]
        x[["Area", "Item"]] = m["encodeur"].transform(x[["Area", "Item"]])
        prevu = m["modele"].predict(x)[0]
        st.markdown(f'<div class="resultat">Rendement prévu<b>{nombre(prevu)}</b>'
                    f'kilogrammes par hectare</div>', unsafe_allow_html=True)

        moyenne = histo.yield_kg_ha.mean()
        a, b = st.columns(2)
        a.metric("Moyenne historique", f"{nombre(moyenne)} kg/ha")
        b.metric("Prévision par rapport à la moyenne",
                 f"{(prevu / moyenne - 1) * 100:+.0f} %")
        if annee > df.Year.max():
            st.info(f"{annee} est après les données connues : c’est une estimation à interpréter avec prudence.")
    else:
        st.info("Choisissez votre champ et la météo, puis cliquez sur « Prévoir le rendement ».")

    with st.container(border=True):
        st.subheader("Rendements observés (kg/ha)")
        st.line_chart(histo.set_index(histo.Year.astype(str))["yield_kg_ha"], color="#2F6B45")