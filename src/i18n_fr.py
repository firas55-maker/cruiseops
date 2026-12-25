"""French labels and long texts."""

PAGES = {"dashboard": ":material/dashboard: Tableau de bord", "ship": ":material/directions_boat: Fiche navire",
         "map": ":material/map: Carte & itinéraire", "graph": ":material/hub: Graphe de connaissances",
         "optimisation": ":material/tune: Optimisation", "weather": ":material/thunderstorm: Météo & alertes",
         "compare": ":material/cyclone: Calme vs tempête", "sensitivity": ":material/query_stats: Sensibilité",
         "scenarios": ":material/compare_arrows: Scénarios", "method": ":material/menu_book: Méthodologie"}
PAGE_TITLES = {"dashboard": "Tableau de bord", "ship": "Fiche navire", "map": "Carte & itinéraire",
               "graph": "Graphe de connaissances", "optimisation": "Optimisation",
               "weather": "Météo & alertes", "compare": "Calme contre tempête", "sensitivity": "Analyse de sensibilité",
               "scenarios": "Scénarios", "method": "Méthodologie"}
TABS = ["Fiche navire", "Carte & itinéraire", "Graphe de connaissances", "Optimisation",
        "Météo & alertes", "Scénarios", "Méthodologie"]
CASES = {"calm": "Calme (réel, juin-juillet 2026)", "storm": "Tempête extrême (décembre 2024)"}
SUBTITLE = ("MSC Splendida · 28 juin au 5 juillet 2026 · Barcelone, Marseille, Livourne, "
            "Cagliari, Palerme, La Valette, Barcelone")
WEIGHTS = {"fuel": "Coût carburant", "ets": "Coût CO2 (ETS)", "duration": "Durée en mer",
           "comfort": "Confort passagers", "safety": "Sécurité"}
QUERIES = {
    "q1_ship_card": "Q1 · Fiche du navire",
    "q2_compatible_ports": "Q2 · Ports compatibles",
    "q3_route_legs": "Q3 · Tronçons de la route",
    "q4_leg_regulations": "Q4 · Règlements d'un tronçon",
    "q5_leg_zones": "Q5 · Zones météo d'un tronçon",
    "q6_sensitive_zones": "Q6 · Zones sensibles",
    "q7_constraint_pack": "Q7 · Contraintes par tronçon",
    "q8_compliance_check": "Q8 · Conformité du plan courant",
}
EQUATIONS = [
    ("Décisions : une vitesse par tronçon sur une grille de 0,1 nœud",
     r"x_{l,s}\in\{0,1\},\quad \sum_{s} x_{l,s}=1,\quad v_l=\sum_s s\,x_{l,s}"),
    ("Horaire (minutes, arrondi supérieur)",
     r"a_l=d_l+\sum_s \lceil 60\,D_l/s\rceil x_{l,s},\quad a_l\le A_l+\tau,\quad "
     r"d_l\in[P_l-\tau,P_l+\tau],\quad d_{l+1}\ge a_l+m"),
    ("Consommation avec résistance ajoutée des vagues",
     r"F_{l,s}=k\,s^3\,t_{l,s}\,(1+a\,H_l^{\,b}),\qquad CO_2=3.114\,F"),
    ("Confort (0 à 100)",
     r"C=100\,e^{-0.5\max(0,H_{90}-1.5)\sqrt{t/12}}\;e^{-\max(0,v-18)/3}\;"
     r"e^{-\max(0,H_{90}-2.5)\max(0,v-15)/5}"),
    ("Pénalité de sécurité",
     r"R=50\left(\mathrm{clip}\tfrac{H_{max}-1.5}{2.5}+\mathrm{clip}\tfrac{G-20}{15}\right)"
     r"\left(v/v_{max}\right)^2"),
    ("Objectif : somme pondérée normalisée",
     r"\min \sum_{c} w_c \sum_{l,s}\frac{z^{c}_{l,s}-\min_s z^{c}_{l,s}}"
     r"{\sum_l(\max_s z^c_{l,s}-\min_s z^c_{l,s})}x_{l,s},\qquad \sum_c w_c=1"),
]
ASSUMPTIONS = """
**Hypothèses principales**

- Départ de Barcelone à 18:00 (non publié).
- Caractéristiques du navire et des ports : valeurs approximatives, à vérifier.
- Courbe de consommation k = 0,00075 (environ 167 t/jour à 21 nœuds, propulsion seule).
- Plafonds Pelagos (21 nœuds) et approches (22 nœuds), confort 2,5 m et heures calmes : **hypothèses de modélisation**.
- La réduction à 10-13 nœuds en Méditerranée Nord-Ouest est **volontaire** : signalée, non imposée.
- Conformité soufre : lavage des gaz ou carburant 0,10 % supposé.
- Escale minimale 7 h ; météo moyenne calculée sur la fenêtre publiée du tronçon.
- La semaine de tempête (décembre 2024) est rejouée jour pour jour sur le calendrier de la croisière.

**Sources des données**

- Itinéraire : CruiseSheet (croisière MSC Splendida du 28 juin 2026).
- Météo : Open-Meteo, API historique marine et vent.
- Distances : paquet Python searoute.
- Réglementation : OMI, Commission européenne, Lloyd's Register.

**Limites**

- Coût carburant et coût CO2 sont proportionnels : ces deux critères ne s'opposent pas.
- La charge hôtelière du navire et les émissions à quai ne sont pas modélisées.
- Le routage météo interpole les vagues entre des points situés sur la route de référence, avec des côtes très simplifiées : à lire comme une démonstration, pas comme une route navigable.
"""
