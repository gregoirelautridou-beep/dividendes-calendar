# Calendrier des dividendes CAC 40 / SBF 120 (abonnement Apple)

Un robot GitHub tourne chaque nuit, récupère les détachements et paiements de dividendes
sur Boursorama et publie `docs/dividendes.ics`. Les événements s'accumulent : rien n'est jamais effacé.

## Mise en place (≈ 10 min, une seule fois)
1. Connecte-toi sur github.com (ou crée un compte gratuit).
2. Bouton **+** > **New repository** > nom : `dividendes-calendar` > **Public** > Create.
   (Public est nécessaire pour la publication gratuite ; le calendrier ne contient aucune donnée personnelle.)
3. Sur la page du dépôt : **uploading an existing file** > glisse tout le contenu de ce dossier
   (y compris le dossier `.github`, qui est caché : sur Mac, Cmd+Maj+. pour l'afficher) > **Commit changes**.
4. **Settings > Pages** : Source = *Deploy from a branch*, Branch = `main`, dossier `/docs` > Save.
5. **Settings > Actions > General > Workflow permissions** : *Read and write permissions* > Save.
6. Onglet **Actions** > « Mise à jour du calendrier » > **Run workflow**. Regarde le journal (voir plus bas).
7. Ton lien : `https://TON-PSEUDO.github.io/dividendes-calendar/dividendes.ics`

## Ajout dans Calendrier Apple
- iPhone/iPad : Réglages > Calendrier > Comptes > Ajouter un compte > Autre > Ajouter un calendrier avec abonnement > colle le lien.
- Mac : Calendrier > Fichier > Nouvel abonnement à un calendrier > colle le lien.

## Premier lancement : à vérifier
Le script n'a pu être testé qu'avec des pages simulées (mon environnement n'a pas accès à Boursorama).
Dans le journal du premier lancement, regarde les lignes :
- `/bourse/.../dividendes: N événements` et `/societes-cotees: N événements` : N doit être > 0.
- `CAC 40: ~40 valeurs`, `SBF 120: ~120 valeurs` : sinon aucun filtre n'est appliqué (tout le marché sortirait).
Si l'un est à 0, envoie-moi le journal et je corrige le script.

## Ajouter une date à la main
Ajoute une ligne dans `data/manuel.csv` : `1rPTTE,TotalEnergies,Paiement,2027-01-15,0,79`
(types : `Détachement` ou `Paiement`).

## Limites
- Les sociétés n'annoncent leurs dates que quelques mois à l'avance : le calendrier se remplit au fil du temps.
- Données non contractuelles. Vérifie les dates auprès des sociétés avant toute décision.
- Dividland n'est pas branché (accès refusé à mon test, probablement une protection anti-robot).
