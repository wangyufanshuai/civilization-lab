from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from app.core.models import Institution, Scenario, SimulationConfig


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"


def _deep_merge(base: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_raw_default() -> dict[str, Any]:
    with (CONFIG_DIR / "default.yaml").open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_scenarios() -> list[Scenario]:
    with (CONFIG_DIR / "scenarios.yaml").open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file)
    return [
        Scenario(
            id=scenario_id,
            name=data["name"],
            description=data["description"],
            overrides=data.get("overrides", {}),
        )
        for scenario_id, data in raw["scenarios"].items()
    ]


def build_config(scenario_id: str = "baseline", seed: int | None = None) -> SimulationConfig:
    raw = load_raw_default()
    scenario = next((item for item in load_scenarios() if item.id == scenario_id), None)
    if scenario is None:
        scenario = next(item for item in load_scenarios() if item.id == "baseline")
    merged = _deep_merge(raw, scenario.overrides)
    institution = Institution(**merged["institutions"])
    config = SimulationConfig(
        width=merged["world"]["width"],
        height=merged["world"]["height"],
        initial_population=merged["world"]["initial_population"],
        seed=seed if seed is not None else merged["world"]["seed"],
        initial_food=merged["world"]["initial_food"],
        initial_materials=merged["world"]["initial_materials"],
        disaster_rate=merged["simulation"]["disaster_rate"],
        resource_regen=merged["simulation"]["resource_regen"],
        migration_pressure=merged["simulation"]["migration_pressure"],
        trade_rate=merged["simulation"]["trade_rate"],
        conflict_rate=merged["simulation"]["conflict_rate"],
        innovation_rate=merged["simulation"]["innovation_rate"],
        belief_drift_rate=merged["simulation"]["belief_drift_rate"],
        institution=institution,
    )
    return config
