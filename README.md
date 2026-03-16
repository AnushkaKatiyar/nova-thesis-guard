# Thesis Guard

Thesis Guard is a thesis and research-planning copilot built with FastAPI and React. It takes a research question, retrieves evidence, structures the project into concrete research directions, suggests venues, helps with citations, and keeps saved runs for iteration.

## Screenshots

### Main Interface

![Thesis Guard UI](assets/Thesis_Guard_UI.png)

### Evidence Tab

![Evidence Tab](assets/Evidence_Tab.png)

### Publication Strategy

![Publication Strategy](assets/Publication_Stratigizer.png)

### Insights Tab

![Insights Tab](assets/Insights_Tab.png)

## What It Does

- Turns a rough topic into a more technical research brief
- Retrieves papers and datasets, with support for manual evidence input
- Lets you pin papers to keep important sources in scope
- Surfaces dataset links directly when found, and search hubs when not
- Builds a venue strategy with deadlines, planning milestones, and LaTeX links
- Generates citation-aware writing support and BibTeX-style references
- Shows technology-focused insights instead of generic word-frequency charts
- Saves project runs locally so you can revisit and comment on them

## Main Product Areas

- `Overview`: problem framing, contribution angle, research questions, experiment blueprint, risks
- `Evidence`: papers, datasets, gaps, pinned evidence, dataset search tabs
- `Publish`: venue targets, submission timeline, strategy brief, official CFP links
- `Citations`: citation-aware writing support and reference export
- `Insights`: technology cloud, detected technologies, research stack map
- `Collaboration`: saved runs, load previous runs, section comments

## Stack

- Backend: FastAPI, Pydantic, boto3
- Frontend: React, Vite, Recharts, react-tagcloud
- Model layer: Amazon Nova via Bedrock, with a mock mode for local demos
- Storage: local JSON project history in `data/projects/db.json`

## Repository Layout

```text
thesis-guard/
├── agents/             # orchestration and evidence logic
├── backend/            # FastAPI app, schemas, feature builders, local store
├── config/             # settings
├── data/               # local saved projects and runs
├── frontend/           # Vite + React client
├── nova/               # Nova client wrapper
├── pipelines/          # pipeline helpers
└── utils/              # fetchers and support utilities
```

## Running Locally

### 1. Backend

```bash
cd /Users/anushkakatiyar/Desktop/Nova/thesis-guard
python -m pip install -r requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend

```bash
cd /Users/anushkakatiyar/Desktop/Nova/thesis-guard/frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173/`.

## Environment Variables

Backend:

- `NOVA_USE_MOCK=true`
- `AWS_REGION=us-east-1`
- `NOVA_MODEL_ID=us.amazon.nova-lite-v1:0`

Frontend:

- `VITE_API_URL=http://127.0.0.1:8000`

If you just want a working demo flow, start the backend with `NOVA_USE_MOCK=true`.

## How The Flow Works

1. Enter a research question
2. Optionally add your own papers, datasets, or standards
3. Run analysis
4. Review the overview and evidence
5. Pin important papers
6. Explore dataset results or search hubs
7. Check publication targets and submission planning
8. Use citations and saved runs to keep iterating

## API Endpoints

Core endpoints exposed by the backend:

- `GET /api/health`
- `POST /api/analyze`
- `POST /api/refine`
- `GET /api/projects`
- `POST /api/projects`
- `GET /api/projects/{project_id}`
- `POST /api/comments`
- `POST /api/pins`

## Demo Topic

Good demo query:

`How can autonomous AI agents coordinate to solve complex multi-step problems with minimal human supervision?`

This topic tends to produce strong results across overview, evidence, publish planning, dataset search, and insights.

## Notes

- Publication deadlines should still be verified against official venue pages.
- Mock mode is intended for demos and UI development, not real model quality.
- Saved project data is local by default; review `data/projects/db.json` before publishing the repo.
