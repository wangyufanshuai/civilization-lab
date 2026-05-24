from __future__ import annotations

from app.core.models import RunSimulationRequest, StartSimulationRequest, StepSimulationRequest, WorldState
from app.services.config import build_config, load_scenarios
from app.services.store import store
from app.simulation.engine import CivilizationEngine


ENGINES: dict[str, CivilizationEngine] = {}


def scenarios() -> list[dict[str, object]]:
    return [scenario.model_dump() for scenario in load_scenarios()]


def start_simulation(request: StartSimulationRequest) -> WorldState:
    config = build_config(request.scenario, request.seed)
    engine = CivilizationEngine(config, scenario=request.scenario)
    world = engine.create_world()
    ENGINES[world.run_id] = engine
    store.save(world)
    return world


def step_simulation(request: StepSimulationRequest) -> WorldState:
    world = store.get(request.run_id)
    engine = ENGINES.get(world.run_id)
    if engine is None:
        engine = CivilizationEngine(build_config(world.scenario), scenario=world.scenario)
        ENGINES[world.run_id] = engine
    engine.run(world, request.steps)
    store.save(world)
    return world


def run_simulation(request: RunSimulationRequest) -> WorldState:
    world = start_simulation(StartSimulationRequest(scenario=request.scenario, seed=request.seed))
    engine = ENGINES[world.run_id]
    engine.run(world, request.steps)
    store.save(world)
    return world


def compare_experiments(steps: int = 80, seed: int = 42) -> list[dict[str, object]]:
    results = []
    for scenario in load_scenarios():
        world = run_simulation(RunSimulationRequest(scenario=scenario.id, seed=seed, steps=steps))
        final = world.metrics[-1]
        metrics = world.metrics
        results.append(
            {
                "scenario": scenario.id,
                "name": scenario.name,
                "population": final.population,
                "population_peak": max(metric.population for metric in metrics),
                "polities": final.polities,
                "complexity": final.civilization_complexity,
                "technology": final.average_technology,
                "war_intensity": final.war_intensity,
                "war_average": round(sum(metric.war_intensity for metric in metrics) / len(metrics), 3),
                "collapse_risk": final.collapse_risk,
                "collapse_risk_average": round(sum(metric.collapse_risk for metric in metrics) / len(metrics), 3),
                "run_id": world.run_id,
            }
        )
    return results
