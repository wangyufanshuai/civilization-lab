from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse

from app.core.models import RunSimulationRequest, StartSimulationRequest, StepSimulationRequest
from app.services.llm_client import generate_chronicle, test_deepseek_connection
from app.services.report import markdown_report, world_for_ai
from app.services.runner import compare_experiments, run_simulation, scenarios, start_simulation, step_simulation
from app.services.store import store


router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "Civilization Lab"}


@router.get("/scenarios")
def get_scenarios() -> list[dict[str, object]]:
    return scenarios()


@router.post("/simulations/start")
def start(request: StartSimulationRequest) -> dict[str, object]:
    world = start_simulation(request)
    return summarize_world(world)


@router.post("/simulations/step")
def step(request: StepSimulationRequest) -> dict[str, object]:
    try:
        world = step_simulation(request)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc
    return summarize_world(world)


@router.post("/simulations/run")
def run(request: RunSimulationRequest) -> dict[str, object]:
    return summarize_world(run_simulation(request))


@router.get("/simulations/{run_id}/state")
def state(run_id: str) -> dict[str, object]:
    try:
        return summarize_world(store.get(run_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc


@router.get("/simulations/{run_id}/metrics")
def metrics(run_id: str) -> list[dict[str, object]]:
    try:
        return [metric.model_dump() for metric in store.get(run_id).metrics]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc


@router.get("/simulations/{run_id}/events")
def events(run_id: str) -> list[dict[str, object]]:
    try:
        return [event.model_dump(mode="json") for event in store.get(run_id).events]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc


@router.get("/experiments/compare")
def compare(steps: int = 80, seed: int = 42) -> list[dict[str, object]]:
    return compare_experiments(steps=steps, seed=seed)


@router.post("/ai/test")
def ai_test() -> dict[str, object]:
    return test_deepseek_connection()


@router.post("/ai/chronicle")
def ai_chronicle(payload: dict[str, str]) -> dict[str, object]:
    run_id = payload.get("run_id")
    if not run_id:
        raise HTTPException(status_code=422, detail="run_id is required")
    try:
        world = store.get(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc
    return generate_chronicle(world_for_ai(world))


@router.get("/report/{run_id}.md", response_class=PlainTextResponse)
def report(run_id: str) -> str:
    try:
        return markdown_report(store.get(run_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc


@router.get("/exports/{run_id}.csv")
def export_metrics(run_id: str) -> FileResponse:
    try:
        path = store.write_metrics_csv(store.get(run_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="simulation not found") from exc
    if not Path(path).exists():
        raise HTTPException(status_code=404, detail="export not available")
    return FileResponse(path, media_type="text/csv", filename=f"{run_id}-metrics.csv")


def summarize_world(world) -> dict[str, object]:
    latest = world.metrics[-1] if world.metrics else None
    resources_by_cell = [
        {
            "x": patch.position.x,
            "y": patch.position.y,
            "food": round(patch.food, 2),
            "materials": round(patch.materials, 2),
            "fertility": round(patch.fertility, 2),
        }
        for patch in world.resources
    ]
    agents = [
        {
            "id": agent.id,
            "x": agent.position.x,
            "y": agent.position.y,
            "age": agent.age,
            "health": round(agent.health, 3),
            "food": round(agent.resources.food, 2),
            "materials": round(agent.resources.materials, 2),
            "wealth": round(agent.resources.wealth, 2),
            "belief": agent.beliefs.dominant(),
            "beliefs": agent.beliefs.model_dump(),
            "technology": round(agent.technology.average(), 3),
            "technology_detail": agent.technology.model_dump(),
            "polity_id": agent.polity_id,
            "memory": [item.model_dump(mode="json") for item in agent.memory[:4]],
        }
        for agent in world.agents
    ]
    return {
        "run_id": world.run_id,
        "scenario": world.scenario,
        "step": world.step,
        "width": world.width,
        "height": world.height,
        "agents": agents,
        "resources": resources_by_cell,
        "polities": [polity.model_dump(mode="json") for polity in world.polities],
        "events": [event.model_dump(mode="json") for event in world.events[-80:]],
        "metrics": [metric.model_dump() for metric in world.metrics],
        "latest": latest.model_dump() if latest else None,
    }
