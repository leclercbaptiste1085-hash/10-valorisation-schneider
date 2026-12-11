# Valorisation de Schneider Electric : DCF et comparables

Ce projet valorise Schneider Electric par les deux méthodes qu'emploient les analystes et les banques d'affaires : l'actualisation des flux de trésorerie futurs (DCF) et la comparaison avec des sociétés cotées semblables. Les données viennent de Yahoo Finance (comptes 2022-2025, cours hebdomadaires depuis 2020, multiples des pairs) et sont figées dans `donnees/` au 7 décembre 2026, pour que le résultat soit reproductible.

**Outils** : Python (pandas, numpy, matplotlib), yfinance.

## Le coût du capital

Le bêta de Schneider, mesuré sur cinq ans de rendements hebdomadaires face au CAC 40, vaut 1,29. Avec un taux sans risque de 3,5 % et une prime de risque de 5,5 %, le MEDAF donne un coût des fonds propres de 10,6 %. Comme la dette nette (13,2 Md€) ne pèse que 10 % de la valeur totale, le coût moyen pondéré du capital (CMPC) ressort à 9,8 %.

## Le DCF

Les prévisions reprennent les ratios des trois derniers exercices : une marge d'exploitation de 16,7 %, des investissements de 3,8 % du chiffre d'affaires et des amortissements de 4,1 %. Le chiffre d'affaires croît de 7 % puis ralentit jusqu'à 4 % en cinquième année. Le flux de la première année, 4,6 Md€, correspond au flux de trésorerie libre que Schneider a publié pour 2025, ce qui valide le point de départ.

Avec une croissance à l'infini de 2,5 %, la valeur d'entreprise atteint 73,8 Md€, soit **107 € par action**, dont 73 % proviennent de la valeur terminale. Ce poids montre que le résultat dépend surtout de deux hypothèses, le CMPC et la croissance de long terme, que la table de sensibilité fait varier (`sorties/sensibilite_cmpc_g.csv`) : la valeur va de 82 € à 152 €.

![Poids de la valeur terminale](sorties/2_poids_valeur_terminale.png)

## Les comparables

Les cinq pairs retenus (Legrand, Siemens, ABB, Eaton, Emerson) se paient entre 15,6 et 20,5 fois leur EBITDA. Appliqué à l'EBITDA de Schneider, le multiple médian donne **246 €** par action, et le PER prévisionnel médian 241 €.

![Fourchettes de valeur](sorties/1_terrain_de_football.png)

## Pourquoi le DCF et le marché divergent

Le cours, 223 €, se situe deux fois au-dessus du DCF mais au niveau des comparables. Le DCF inversé explique l'écart : pour que le modèle retrouve le cours, il faudrait un CMPC de 6,5 % au lieu de 9,8 %. Le marché valorise donc Schneider comme une société moins risquée ou plus durablement en croissance que ne le supposent nos hypothèses, ce qui s'explique par la demande des centres de données et de l'électrification. Les comparables donnent un prix proche du cours parce que tout le secteur bénéficie de cette prime. Ils disent ce que le marché paie, alors que le DCF dit ce que valent les flux sous des hypothèses explicites.

## Limites

L'horizon de cinq ans est court pour une société en forte croissance, et le BFR absorbé (32 % du chiffre d'affaires supplémentaire, d'après le tableau de flux) inclut sans doute des éléments non récurrents. Les multiples des pairs sont pris tels que Yahoo les publie, sans retraitement.

## Reproduire

```
pip install -r requirements.txt
python analyse.py
```
Supprimer `donnees/` pour télécharger des données à jour.
