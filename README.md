# Civilization Lab

Civilization Lab is a local agent-based civilization simulator. It models individual agents with resources, beliefs, desires, memory, relations, and technology, then lets tribes and nations emerge through resource pressure, trade, conflict, migration, belief diffusion, disasters, and institutional parameters.

The project is designed for research and learning. It is a deterministic rule-based simulator by default; optional LLM memory can be added later for narrative summaries without controlling core state transitions.

## Features

- Grid world with renewable and exhaustible resources
- Individual agents with structured memory, beliefs, resources, health, relations, and technology
- Emergent tribes and nations
- Trade, war, migration, disasters, innovation, technology diffusion, and belief spread
- Macro metrics: population, polities, wealth inequality, stability, complexity, war intensity, belief concentration, and collapse risk
- FastAPI API and browser dashboard
- Scenario comparison for institutions, scarcity, trade openness, militarization, and diffusion speed
- CSV/JSONL run outputs under `data/runs/<run_id>/`
- Optional DeepSeek-powered AI Chronicle for simulation summaries

## Quick Start

```powershell
cd E:\xuexi\civilization-lab
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8020
```

Open:

```text
http://127.0.0.1:8020
```

If port `8020` is already busy, use another local port:

```powershell
uvicorn app.main:app --reload --port 8021
```

## Optional DeepSeek AI Chronicle

Civilization Lab can call DeepSeek through its OpenAI-compatible Chat Completions API. The API key is read only from the environment and should not be committed.

```powershell
$env:DEEPSEEK_API_KEY="your-key"
$env:DEEPSEEK_MODEL="deepseek-v4-flash"
$env:DEEPSEEK_BASE_URL="https://api.deepseek.com"
```

The LLM writes explanatory summaries only. It does not control the deterministic simulation state.

## API

- `GET /api/health`
- `GET /api/scenarios`
- `POST /api/simulations/start`
- `POST /api/simulations/step`
- `POST /api/simulations/run`
- `GET /api/simulations/{id}/state`
- `GET /api/simulations/{id}/metrics`
- `GET /api/simulations/{id}/events`
- `GET /api/experiments/compare`
- `POST /api/ai/test`
- `POST /api/ai/chronicle`
- `GET /api/report/{id}.md`
- `GET /api/exports/{id}.csv`

## Configuration

- `config/default.yaml`: baseline world size, population, resource dynamics, simulation rates, and institutions.
- `config/scenarios.yaml`: named scenarios for batch comparison.

## Tests

```powershell
pytest
```

## Git

This repository is intentionally initialized at `E:\xuexi\civilization-lab`, not at the `E:\xuexi` workspace root.

Suggested first commit:

```powershell
git add .
git commit -m "Initial Civilization Lab scaffold"
```
