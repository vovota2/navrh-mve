import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from scipy.interpolate import interp1d

# NASTAVENÍ STRÁNKY
st.set_page_config(page_title="Projekt MVE Luka", layout="wide")
st.title("Projektový návrh MVE – Luka nad Jihlavou")

with st.expander("Návod k použití aplikace", expanded=False):
    st.markdown("""
    **Postup návrhu:**
    1. **Hydrologie (levý panel):** Zadejte M-denní průtoky (jsou přednastaveny pro lokalitu Luka nad Jihlavou), ekologický průtok a předpokládané účinnosti generátoru a převodovky.
    2. **Krok 1 (Návrh a volba stroje):** Zvolte návrhový průtok $Q_N$. Aplikace spočítá teoretický průměr oběžného kola. Zvolte nejbližší vyráběný průměr a následně synchronní otáčky sítě.
    3. **Krok 2 (Odečet z grafu):** Aplikace pro váš zvolený stroj vykreslí skutečnou polohu bodů N, A, B. Zadejte z grafu jejich účinnosti.
    4. **Krok 3 (Výsledky):** Po zadání účinností spusťte výpočet celkové výroby.
    """)


# KONSTANTY A PEVNÉ PPARAMETRY TURBÍNY (ELZA350S)
rho = 1000  
g = 9.81    
D_M = 0.350 
H_M = 6.2   

# Zafixované parametry optim a turbíny 
Q11_opt = 1.825
n11_opt = 165.0

def find_nearest(array, value):
    array = np.asarray(array)
    idx = (np.abs(array - value)).argmin()
    return array[idx]


# HYDROLOGIE (sidebar)
st.sidebar.header("Hydrologické údaje")
m_points = [30, 90, 180, 270, 355, 364]
q_defaults = [8.01, 4.64, 2.75, 1.63, 0.58, 0.26]

q_vals = []
for i, day in enumerate(m_points):
    val = st.sidebar.number_input(f"Q_{day} [m³/s]", value=q_defaults[i])
    q_vals.append(val)

m_axis = np.linspace(0, 365, 366)
fdc_func = interp1d(m_points, q_vals, kind='quadratic', fill_value="extrapolate")
fdc_q = np.clip(fdc_func(m_axis), min(q_vals), max(q_vals))

H_max = 13.0
H_min = 10.5
Q_eco = st.sidebar.number_input("Q ekologický [m³/s]", value=0.5)

st.sidebar.markdown("---")
st.sidebar.header("Účinnosti prvků")
eta_gen = st.sidebar.number_input("η generátoru [%]", value=90.0) / 100
eta_prev = st.sidebar.number_input("η převodovky [%]", value=96.0) / 100

def get_head(Q_river):
    return H_max - (H_max - H_min) * (Q_river / max(q_vals))


# KROK 1 VOLBA NÁVRHOVÉHO PRŮTOKU A ZÁKLADNÍCH PARAMETRŮ SOUSTROJÍ
st.markdown("---")
st.header("1. Volba návrhového průtoku a základních parametrů soustrojí")

col_navrh1, col_navrh2 = st.columns(2)

with col_navrh1:
    Q_N = st.number_input("Návrhový průtok turbínou Q_N [m³/s]", value=2.60)
    H_N = get_head(Q_N)
    st.info(f"Při průtoku {Q_N} m³/s bude na jezu návrhový spád **H_N = {H_N:.2f} m**")
    
    # Výpočet teoretického bodu N
    Q11_N_theo = 1.25 * Q11_opt
    n11_N_theo = n11_opt
    
    st.markdown(f"""
    **Parametry zvolené turbíny (ELZA350S):**
    * Optimum: $Q_{{11opt}} = {Q11_opt}$, $n_{{11opt}} = {n11_opt}$
    * Předsazený návrhový bod N ($1,25 \cdot Q_{{11opt}}$): **$Q_{{11N}} = {Q11_N_theo:.3f}$**, **$n_{{11N}} = {n11_N_theo:.1f}$**
    """)
    
    # Výpočet teoretického D
    D_theo_m = np.sqrt(Q_N / (Q11_N_theo * np.sqrt(H_N)))
    D_theo_mm = D_theo_m * 1000
    st.success(f"Teoreticky vypočítaný průměr kola: **D' = {D_theo_mm:.1f} mm**")

with col_navrh2:
    norm_rada_D = [400, 450, 500, 560, 630, 710, 800, 900, 1000, 1120, 1250]
    D_doporucene = find_nearest(norm_rada_D, D_theo_mm)
    
    options_D = [f"{d} mm (Doporučeno)" if d == D_doporucene else f"{d} mm" for d in norm_rada_D]
    D_selection = st.selectbox("Volba skutečného průměru z normalizované řady (D):", options_D, index=norm_rada_D.index(D_doporucene))
    D_real = int(D_selection.split(' ')[0]) / 1000

    # Výpočet teoretických otáček z již ZVOLENÉHO D_real
    n_theo = (n11_N_theo * np.sqrt(H_N)) / D_real
    st.success(f"Teoretické asynchronní otáčky stroje: **n' = {n_theo:.1f} min⁻¹**")
    
    async_speeds = [1500, 1000, 750, 600, 500, 428, 375, 300]
    n_doporucene = find_nearest(async_speeds, n_theo)
    
    options_n = [f"{n} min⁻¹ (Doporučeno)" if n == n_doporucene else f"{n} min⁻¹" for n in async_speeds]
    n_selection = st.selectbox("Volba skutečných otáček generátoru (n):", options_n, index=async_speeds.index(n_doporucene))
    n_sync = int(n_selection.split(' ')[0])
    
    i_prevod = n_sync / n_theo
    st.caption(f"Potřebný převodový poměr $i = {i_prevod:.3f}$")


# KROK 2: VÝPOČET POLOHY A VYKRESLENÍ (PŘESNÉ OSY)
st.markdown("---")
st.header("2. Skutečná poloha bodů v charakteristice")


# ZMĚNA ZDE: Bod B = 30 % návrhového průtoku (technologické minimum)
q_targets = {"N": Q_N, "A": 0.75*Q_N, "B": 0.3*Q_N}
results_sizing = []

for label, q_target in q_targets.items():
    h_act = get_head(q_target + Q_eco)
    q11_act = q_target / (D_real**2 * np.sqrt(h_act))
    n11_act = (n_sync * D_real) / np.sqrt(h_act)
    
    results_sizing.append({
        "bod": label, "Q [m³/s]": round(q_target, 3), "H [m]": round(h_act, 2),
        "Q11": round(q11_act, 3), "n11": round(n11_act, 1)
    })

# Zobrazení grafu - PEVNÉ OSY NA EXAKTNÍCH HODNOTÁCH
fig_t, ax_t = plt.subplots(figsize=(14, 7))
try:
    img = plt.imread("elza350s.png")
    ax_t.imshow(img, extent=[60, 295, 0.4, 3.3], aspect='auto')
except FileNotFoundError:
    ax_t.text(175, 1.8, "Chybí obrázek elza350s.png", ha='center')

ax_t.xaxis.set_major_locator(ticker.MultipleLocator(20))
ax_t.yaxis.set_major_locator(ticker.MultipleLocator(0.2))

ax_t.set_xlim(60, 295)
ax_t.set_ylim(0.4, 3.3)

ax_t.set_xlabel("Specifické otáčky n11 [min⁻¹]")
ax_t.set_ylabel("Specifický průtok Q11 [m³/s]")

for r in results_sizing:
    ax_t.scatter(r["n11"], r["Q11"], color='red', s=120, zorder=5)
    ax_t.annotate(r["bod"], (r["n11"], r["Q11"]), xytext=(8,8), textcoords='offset points', color='red', weight='bold', fontsize=12)

st.pyplot(fig_t)

# ODEČET ÚČINNOSTÍ Z GRAFU
st.markdown("### Zadání účinností pro výpočet")
st.warning("**Bod B nyní představuje technologické minimum stroje (30 % z $Q_N$). Výchozí hodnoty v políčkách (0.790, 0.858, 0.650) odpovídají základnímu zadání ($Q_N = 2.6$ m³/s, $D = 560$ mm, $n = 1000$ min⁻¹). **Pokud jste v kroku 1 změnili parametry, body se posunuly a je zapotřebí z grafu odečíst nové hodnoty**")

col_eta1, col_eta2, col_eta3 = st.columns(3)
eta_N_model_input = col_eta1.number_input("Účinnost bod N (odečteno z grafu) [-]", value=0.790, format="%.3f")
eta_A_model_input = col_eta2.number_input("Účinnost bod A (odečteno z grafu) [-]", value=0.858, format="%.3f")
eta_B_model_input = col_eta3.number_input("Účinnost bod B (odečteno z grafu) [-]", value=0.650, format="%.3f")

calculate_btn = st.button("► Spočítat kompletní výsledky a roční výrobu", type="primary")


# KROK 3: VÝSLEDKY A VÝROBA
if calculate_btn:
    st.markdown("---")
    st.header("3. Výsledná tabulka parametrů a roční výroba energie")

    # Huttonův vzorec
    def hutton_scale_up(eta_model, D_proto, H_proto):
        return 1 - (1 - eta_model) * (0.3 + 0.7 * (D_M / D_proto)**0.2 * (H_M / H_proto)**0.1)

    # Výpočet reálné účinnosti pro všechny 3 body
    eta_N_proto = hutton_scale_up(eta_N_model_input, D_real, results_sizing[0]["H [m]"])
    eta_A_proto = hutton_scale_up(eta_A_model_input, D_real, results_sizing[1]["H [m]"])
    eta_B_proto = hutton_scale_up(eta_B_model_input, D_real, results_sizing[2]["H [m]"])

    # Finální tabulka
    df_results_full = pd.DataFrame(results_sizing)
    df_results_full.insert(0, "Bod", df_results_full.pop("bod"))
    
    # Přidání výpočtových hodnot k bodu N
    df_results_full["D' [mm]"] = "-"
    df_results_full["n' [min⁻¹]"] = "-"
    df_results_full.loc[0, "D' [mm]"] = str(round(D_theo_mm, 1))
    df_results_full.loc[0, "n' [min⁻¹]"] = str(round(n_theo, 1))
    
    df_results_full["D [mm]"] = D_real * 1000
    df_results_full["n [min⁻¹]"] = n_sync
    df_results_full["i"] = round(i_prevod, 3)
    
    # Přidání účinností
    df_results_full["η_model [-]"] = [eta_N_model_input, eta_A_model_input, eta_B_model_input]
    df_results_full["η_prototyp [-]"] = [round(eta_N_proto, 3), round(eta_A_proto, 3), round(eta_B_proto, 3)]

    # Zobrazení tabulky s nastavením tooltipu pro poslední sloupec
    st.dataframe(
        df_results_full, 
        use_container_width=True,
        column_config={
            "η_prototyp [-]": st.column_config.NumberColumn(
                "η_prototyp [-] ❔",
                help="Přepočet účinnosti z laboratorního modelu na skutečný prototyp dle Huttonova vzorce: η_P = 1 - (1 - η_M) * [0.3 + 0.7 * (D_M/D_P)^0.2 * (H_M/H_P)^0.1]"
            )
        }
    )

    # VÝROBA
    eta_total_production = eta_N_proto * eta_gen * eta_prev

    daily_energy = []
    q_util_list = []
    for q_river in fdc_q:
        q_use = max(q_river - Q_eco, 0)
        q_use = min(q_use, Q_N)
        
        # ZMĚNA ZDE: Turbína jede až do 30 % (technologické minimum z bodu B)
        if q_use < 0.3 * Q_N:
            q_use = 0
            
        q_util_list.append(q_use)
        
        P_W = rho * g * q_use * get_head(q_river) * eta_total_production
        daily_energy.append(P_W * 24 / 1000000)

    total_energy = sum(daily_energy)
    q_util_array = np.array(q_util_list)

    col_fdc, col_prod = st.columns([1.2, 1])

    with col_fdc:
        fig_f, ax_f = plt.subplots(figsize=(8,5))
        ax_f.plot(m_axis, fdc_q, label="Průtok v řece", color='#1f77b4')
        ax_f.axhline(y=Q_N + Q_eco, color='red', linestyle='--', label="Max. hltnost turbíny + Qeco")
        ax_f.axhline(y=0.3 * Q_N + Q_eco, color='orange', linestyle=':', label="Technologické minimum (30 % Q_N) + Qeco")
        ax_f.axhline(y=Q_eco, color='green', label="Ekologický průtok (Sanační)")
        
        ax_f.fill_between(m_axis, q_util_array + Q_eco, Q_eco, where=(q_util_array > 0), color='lightblue', alpha=0.5, label="Využitý objem pro výrobu")
        
        ax_f.set_xlabel("Doba trvání [dny]")
        ax_f.set_ylabel("Průtok Q [m³/s]")
        ax_f.set_xlim(0, 365)
        ax_f.set_ylim(bottom=0)
        ax_f.legend()
        ax_f.grid(True, alpha=0.3)
        st.pyplot(fig_f)

    with col_prod:
        st.metric("Celková roční výroba energie", f"{total_energy:.1f} MWh")
        
        # ZÁVĚR PROJEKTU
        st.subheader("Zhodnocení projektového návrhu")

        st.markdown(f"""
        Na základě hydrologických údajů lokality Luka nad Jihlavou byl proveden projekční návrh malé vodní elektrárny s instalací jednoho turbínového soustrojí. Byl stanoven návrhový průtok, základní rozměry turbíny, synchronní otáčky generátoru a převodový poměr. Pro pracovní body N, A a B byly stanoveny hodnoty bezrozměrných parametrů a odpovídající účinnosti, které umožnily stanovení roční výroby elektrické energie.

        Vypočtená roční výroba elektrické energie činí **{total_energy:.1f} MWh**, což představuje reálně využitelný hydropotenciál lokality při zvolených technických parametrech. Roční výroba elektrické energie byla stanovena na základě denní křivky průtoků. Pro jednotlivé hodnoty průtoku během roku byl určen využitelný průtok po odečtení ekologického průtoku a zohlednění technologického minima turbíny. Následně byl pro každý den vypočten okamžitý výkon soustrojí ze vztahu mezi průtokem, spádem a celkovou účinností a denní výroba byla sečtena za celý rok.

        Využitelnost hydropotenciálu lokality je ovlivněna zejména kolísáním průtoků během roku, nutností zachování ekologického průtoku a technologickým minimem turbíny. Při nízkých průtocích není možné turbínu provozovat a při vysokých průtocích dochází k přepadům vody mimo turbínu.

        Možnosti zvýšení výroby elektrické energie spočívají především v optimalizaci návrhového průtoku, volbě turbíny s širším regulačním rozsahem nebo minimalizaci hydraulických ztrát v soustavě. Navržené řešení odpovídá podmínkám lokality a umožňuje efektivní využití dostupného vodního potenciálu.
        """)

    # ZDROJE A POZNÁMKY
    st.markdown("---")
    st.markdown("""
    <div style="font-size: 0.85em; color: gray;">
    <b>Zdroje a metodika výpočtu:</b><br>
    1. Výběr skutečného průměru oběžného kola (D) byl proveden podle standardní normalizované řady preferovaných čísel (Renardovy řady), která se používá v hydroenergetice (ČSN/ISO).<br>
    2. Přepočet účinnosti z modelu na reálný prototyp (Huttonův vzorec) vychází z normy IEC 60193 a skript pro navrhování vodních turbín (VUT FSI / ČVUT FS). Zohledňuje snížení hydraulických ztrát při větších rozměrech stroje.<br>
    3. Ekologický (sanační) průtok se do energetického využití nezapočítává.
    </div>
    """, unsafe_allow_html=True)
