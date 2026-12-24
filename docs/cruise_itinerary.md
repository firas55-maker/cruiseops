# Cas d'étude : croisière MSC Splendida, Barcelone A/R, 28 juin 2026

Source : https://cruisesheet.com/msc-splendida-7-night-barcelona-roundtrip-june-28-2026
Date de consultation : 28/11/2026 (page mise à jour le 03/06/2026 selon le site)
Type : croisière commerciale de 7 nuits, Méditerranée occidentale (1 jour en mer, 5 jours d'escale)
Navire : MSC Splendida (voir `ship_specs.md`)

Choix validé : cette croisière est le cas d'étude principal. Elle correspond à une croisière réellement commercialisée, et sa période (28 juin au 5 juillet 2026) est passée, ce qui permet de rejouer la météo réelle de la même semaine.

## 1. Itinéraire publié

| Jour | Date | Escale | Arrivée | Départ |
|---|---|---|---|---|
| 1 | Dim 28 juin | Barcelone (Espagne), départ | n/a | non indiqué (hypothèse : 18:00) |
| 2 | Lun 29 juin | Marseille (France) | 09:00 | 17:00 |
| 3 | Mar 30 juin | Livourne (Italie), pour Florence | 09:00 | 17:00 |
| 4 | Mer 1er juil | Cagliari (Sardaigne) | 09:00 | 17:00 |
| 5 | Jeu 2 juil | Palerme (Sicile) | 09:00 | 17:00 |
| 6 | Ven 3 juil | La Valette (Malte) | 09:00 | 17:00 |
| 7 | Sam 4 juil | En mer | n/a | n/a |
| 8 | Dim 5 juil | Barcelone (Espagne), retour | 09:00 | n/a |

Boucle : Barcelone → Marseille → Livourne → Cagliari → Palerme → La Valette → (jour en mer) → Barcelone.

## 2. Tronçons (legs) et temps disponible

Le temps disponible pour chaque tronçon est la durée entre le départ publié et l'arrivée publiée suivante. C'est la contrainte de temps du modèle A.

| Tronçon | Départ | Arrivée | Temps disponible |
|---|---|---|---|
| L1 Barcelone → Marseille | 28 juin 18:00 (hypothèse) | 29 juin 09:00 | 15 h |
| L2 Marseille → Livourne | 29 juin 17:00 | 30 juin 09:00 | 16 h |
| L3 Livourne → Cagliari | 30 juin 17:00 | 1er juil 09:00 | 16 h |
| L4 Cagliari → Palerme | 1er juil 17:00 | 2 juil 09:00 | 16 h |
| L5 Palerme → La Valette | 2 juil 17:00 | 3 juil 09:00 | 16 h |
| L6 La Valette → Barcelone | 3 juil 17:00 | 5 juil 09:00 | 40 h (inclut le jour en mer) |

## 3. Distances

Calculées avec le paquet Python `searoute` (script `scripts/download_weather.py`, commande `legs`), enregistrées dans `data/processed/legs.csv`. Les coordonnées des ports sont approximatives (à vérifier avec le World Port Index).

| Tronçon | Distance (nm) | Temps disponible (h) | Vitesse moyenne requise (nœuds) |
|---|---|---|---|
| L1 Barcelone → Marseille | 190,4 | 15 | 12,7 |
| L2 Marseille → Livourne | 253,8 | 16 | 15,9 |
| L3 Livourne → Cagliari | 317,1 | 16 | 19,8 |
| L4 Cagliari → Palerme | 207,1 | 16 | 12,9 |
| L5 Palerme → La Valette | 259,9 | 16 | 16,2 |
| L6 La Valette → Barcelone | 679,0 | 40 | 17,0 |
| **Total** | **1 907** | | |

Les distances viennent du réseau de routes de `searoute`, qui suit des couloirs maritimes standard : elles peuvent dépasser un peu la route réellement suivie (surtout L3 et L5). À recouper avec une autre source avant de figer les résultats.

Ce que ça révèle pour l'optimisation :
- les vitesses requises vont de 12,7 à 19,8 nœuds : le navire n'a pas de marge partout. **L3 (Livourne → Cagliari) demande près de 20 nœuds**, donc c'est le tronçon le plus contraint, proche de la vitesse de service supposée, tandis que L1 et L4 laissent beaucoup de marge ;
- la répartition du temps entre les tronçons (par exemple partir un peu plus tôt de Livourne) devient un vrai levier pour le modèle A ;
- cette correction remplace l'estimation d'ordre de grandeur donnée avant le calcul, qui sous-estimait L3 et L5.

## 4. Fenêtres horaires pour le modèle B (escales)

- Fenêtre commerciale d'escale : 09:00 à 17:00 (8 h) dans chaque port, de Marseille à La Valette.
- Le navire doit arriver au plus tard à l'heure publiée, et ne peut pas partir avant la fin de la fenêtre sans pénaliser les excursions.
- La tolérance d'arrivée et de départ (par exemple ±1 h) est un paramètre à fixer dans `math_model.md` et à documenter dans `assumptions.md`.

## 5. Hypothèses et limites

- L'heure de départ de Barcelone le 28 juin n'est pas indiquée sur la page : 18:00 est une hypothèse.
- Il s'agit de l'horaire commercial publié, et les passages réels du 28 juin au 5 juillet 2026 ont pu différer. Le projet utilise l'horaire publié comme plan de référence, pas comme trace réelle (AIS).
- Les horaires d'escale varient légèrement d'un départ à l'autre (d'autres départs affichent par exemple Marseille de 08:00 à 16:00). Ce cas fixe un seul départ pour la reproductibilité.

## 6. Ports candidats supplémentaires (variantes pour le modèle B)

Ces ports ne font pas partie de l'itinéraire commercial. Ils sont ajoutés par le projet pour donner de la liberté à l'optimiseur et pour montrer le filtre du graphe (taille et tirant d'eau du navire).

| Type | Ports |
|---|---|
| Alternatives plausibles | Toulon, Gênes, La Spezia, Civitavecchia, Naples, Palma, Valence, Ajaccio, Tunis |
| Petits ports à exclure par le graphe | Villefranche-sur-Mer, Portofino (à vérifier dans le World Port Index) |

## 7. Météo associée

- Période principale : 28 juin au 5 juillet 2026, via l'API historique Open-Meteo (vagues, houle, vent), avec des points d'échantillonnage le long de chaque tronçon.
- Cas de tempête : une période de tempête réelle rejouée sur le même itinéraire (à choisir à partir des données).
- Les données sont téléchargées une fois et sauvegardées dans `data/raw/` pour que les résultats soient reproductibles.
