# Abdelouahhab ERRACHIDI Para — Répertoire Pharmacie

Application web légère (PWA) conçue pour une consultation rapide et lisible sur mobile, même hors connexion :

- **Médicaments (AMMPS Maroc)** : 9 860 présentations regroupées en **4 141 spécialités**, code couleur immédiat (`✓ Commercialisé`, `⚠ Hôpital / Export / Sans prix`, `✕ Non commercialisé / Retiré / Suspendu`), filtres rapides, favoris `★` et accès aux **équivalents disponibles (même DCI)** en 1 clic.
- **Aliments & Interactions** : 50 fiches sourcées (noms usuels au Maroc, interactions CYP3A4 / AVK Sintrom / fer / fluoroquinolones).
- **Symptômes** : 48 fiches aide-mémoire clinique (causes fréquentes, points clés iatrogènes, pistes cliniques et signes de gravité).

## Architecture

```text
.
├── medicaments/                  Application statique (déployée sur GitHub Pages)
│   ├── index.html                Interface accessible + CSP stricte
│   ├── style.css                 Palette haute lisibilité + mode Grand texte (A+)
│   ├── app.js                    Moteur regroupé, favoris, recherche tolérante, MAJ PWA
│   ├── sw.js                     Cache hors-ligne versionné automatiquement
│   ├── manifest.json             Manifeste PWA
│   ├── medicaments.csv           Source éditable AMMPS Maroc
│   ├── aliments.csv              Source éditable Aliments & interactions
│   ├── symptomes.csv             Source éditable Aide-mémoire symptômes
│   └── data/
│       ├── medicaments.min.json  Base pré-groupée générée par scripts/build.py
│       └── meta.json             Date de build, compteurs et empreinte de version
├── scripts/
│   ├── build.py                  Valide les CSV, compile medicaments.min.json, met à jour sw.js
│   └── test_app.py               Suite de tests automatisés (CI)
├── .github/workflows/
│   ├── deploy.yml                Build + Tests + Déploiement auto GitHub Pages
│   └── refresh-ammps.yml         Mise à jour mensuelle / manuelle de la base AMMPS
└── pharmacie.py                  Scraper AMMPS robuste (retries + checkpoints)
```

## Tester en local

```bash
python scripts/build.py
python scripts/test_app.py
python -m http.server 8765 --directory medicaments
```

Puis ouvrir `http://localhost:8765/`.

## Déployer sur GitHub Pages (CI/CD automatique)

1. Poussez ce dépôt sur GitHub (branche `main`).
2. Dans **Settings > Pages > Build and deployment > Source**, choisissez **GitHub Actions**.
3. À chaque modification (même d'un fichier `.csv` directement dans GitHub), le workflow `deploy.yml` reconstruit `medicaments.min.json`, vérifie les tests, incrémente automatiquement le cache PWA et publie l'application.
4. Sur le téléphone, un bandeau **« Nouvelle mise à jour disponible — Actualiser »** apparaît automatiquement dès qu'une nouvelle version est prête.
