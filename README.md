# Assistant IA pour un artisan plombier

[![CI](https://img.shields.io/github/actions/workflow/status/Afdal-B/etabli-assistant-artisan/ci.yml?style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/Afdal-B/etabli-assistant-artisan/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-4B5563?style=for-the-badge&logo=modelcontextprotocol&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-DC244C?style=for-the-badge&logo=qdrant&logoColor=white)
![n8n](https://img.shields.io/badge/n8n-EA4B71?style=for-the-badge&logo=n8n&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)

Un agent IA répond aux e-mails des clients d'un plombier : il chiffre un devis, propose des
créneaux ou répond à une question. **Le code vérifie chaque prix et chaque créneau, et rien ne
part sans la validation de l'artisan.**

https://github.com/user-attachments/assets/f1c900e5-bdab-42a3-a4ca-5cabb8a1ba6c

```mermaid
flowchart LR
    C([E-mail du client]) --> A[Agent IA]
    A --> V[Vérification<br/>prix, créneaux, sources]
    V --> R{L'artisan<br/>valide ?}
    R -->|oui| E([Réponse + devis PDF<br/>envoyés au client])
    R -->|non| X([Rien n'est envoyé])
```

## Ce que fait l'assistant

| Le client écrit | L'assistant prépare |
|---|---|
| « Combien pour déboucher mon évier ? » | un devis PDF aux prix du catalogue |
| « Pouvez-vous passer la semaine prochaine ? » | 2 ou 3 créneaux libres de l'agenda |
| « Acceptez-vous les espèces ? » | une réponse tirée des documents de l'artisan |
| « Pouvez-vous installer une pompe à chaleur ? » | un refus poli |

## Essayer

```bash
cp .env.example .env          # y mettre GEMINI_API_KEY
docker compose up --build -d
curl -X POST localhost:5678/webhook/demande-client -H 'Content-Type: application/json' \
  -d '{"expediteur_nom":"M. Lambert","expediteur_email":"lambert@example.com","objet":"Évier bouché","texte":"Mon évier est bouché, combien pour un débouchage ? J habite à Angers."}'
```

Puis ouvrir **http://localhost:8025** : l'e-mail à valider est là, devis PDF joint. Le bouton
« Valider » envoie la réponse au client.

## Résultats

10 demandes, chacune traitée 3 fois par le pipeline complet, avec `gemini/gemini-3.5-flash-lite`.

| Mesure | Résultat |
|---|---|
| Demandes traitées entièrement correctement | 30/30 |
| Questions appuyées sur les documents | 6/6 |
| Refus à tort | 0/24 |
| Lignes de devis à un prix hors catalogue | 0 |
| Latence médiane | 9.6 s |
| Coût moyen par demande | 0.00222 $ |

5 traitements interrompus par une erreur 503 de Gemini (« high demand ») ont été relancés avec
`--reprendre`. Détail par demande : [api/evaluation/resultats.md](api/evaluation/resultats.md).
Relancer : `cd api && uv run python -m evaluation.evaluer`.

## Comment ça marche

| Brique | Rôle |
|---|---|
| **n8n** | reçoit l'e-mail, envoie le brouillon à l'artisan, puis la réponse au client |
| **Agent** (Python, FastAPI) | rédige le brouillon avec Gemini, via LiteLLM : le modèle se change dans `.env` |
| **Serveur MCP** (TypeScript) | catalogue, agenda et devis PDF : l'agent ne fait que lire |
| **Qdrant** | recherche dans les documents de l'artisan (FAQ, conditions, zone) |
| **Mailpit** | boîte e-mail de test : aucun vrai e-mail n'est envoyé |

Le workflow n8n : la demande du client, puis les liens « Valider » et « Refuser » de l'artisan.

![Workflow n8n](n8n/workflow.png)

## Développement

```bash
(cd mcp-server && npm ci && npm run build && npm test)
(cd api && uv sync && uv run pytest)
```
