# Code Finder Scanner — prototype technique v0.2

## Ce que fait cette version
- Accepte une URL publique soumise à l'API (`POST /scan`).
- Analyse le texte HTML accessible et détecte des motifs simples de codes promo.
- Repère parfois une réduction et une marque probable.
- Enregistre les candidats dans SQLite et évite les doublons.
- Peut parcourir des flux RSS configurés.
- Expose une liste de candidats et permet de modifier leur statut.

**Les résultats sont des candidats, pas des codes validés.** Le statut par défaut est `unverified`.

## Installation
Python 3.10+ :

```bash
cd backend
python -m venv .venv
# macOS/Linux : source .venv/bin/activate
# Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Ouvrir `http://127.0.0.1:8000/docs`.

## Exemple
`POST /scan` :
```json
{
  "url": "https://exemple.fr/page-publique",
  "source_type": "submitted"
}
```

Puis `GET /candidates`.

## Flux RSS
Copier `.env.example` vers `.env`, puis renseigner `RSS_FEEDS`, une URL par ligne.
Lancer `POST /scan/rss` depuis `/docs`.

## Étapes nécessaires pour une vraie collecte à grande échelle
1. Ajouter un fournisseur de recherche web autorisé (API de recherche commerciale).
2. Ajouter des connecteurs officiels/partenaires pour les plateformes sociales quand l'accès le permet.
3. Développer une extraction IA structurée pour les textes, descriptions et transcriptions obtenues légalement.
4. Mettre une file de tâches (Redis/Celery ou équivalent), une planification et des limites de débit.
5. Contrôler les domaines soumis pour éviter les accès à des adresses internes (protection SSRF) avant toute mise en production.
6. Ajouter une interface d'administration pour valider marque, réduction, expiration et source.
7. Construire une vraie vérification auprès des marchands ou via leurs partenaires : ne pas considérer un code comme valide sur la seule présence d'un motif dans une page.

## Réseaux sociaux : limites
Ce prototype ne se connecte pas à TikTok ou Instagram et ne contourne aucune restriction. Les API des plateformes ont des conditions et des accès limités. Le chemin réaliste est d'utiliser des API/partenariats autorisés, les contenus publics indexés par des fournisseurs de recherche compatibles avec leurs conditions, et la soumission de liens par les utilisateurs/créateurs.
