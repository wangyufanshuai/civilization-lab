from __future__ import annotations

import csv
import json
from pathlib import Path

from app.core.models import WorldState
from app.services.config import PROJECT_ROOT


RUNS_DIR = PROJECT_ROOT / "data" / "runs"


class SimulationStore:
    def __init__(self) -> None:
        self.worlds: dict[str, WorldState] = {}
        RUNS_DIR.mkdir(parents=True, exist_ok=True)

    def save(self, world: WorldState) -> None:
        self.worlds[world.run_id] = world
        run_dir = RUNS_DIR / world.run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        with (run_dir / "states.jsonl").open("a", encoding="utf-8") as file:
            file.write(world.model_dump_json() + "\n")
        with (run_dir / "events.jsonl").open("a", encoding="utf-8") as file:
            for event in world.events:
                file.write(event.model_dump_json() + "\n")
        self.write_metrics_csv(world)

    def get(self, run_id: str) -> WorldState:
        if run_id not in self.worlds:
            raise KeyError(run_id)
        return self.worlds[run_id]

    def write_metrics_csv(self, world: WorldState) -> Path:
        run_dir = RUNS_DIR / world.run_id
        path = run_dir / "metrics.csv"
        rows = [metric.model_dump() for metric in world.metrics]
        if not rows:
            return path
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def export_state_json(self, world: WorldState) -> Path:
        run_dir = RUNS_DIR / world.run_id
        path = run_dir / "state.json"
        with path.open("w", encoding="utf-8") as file:
            json.dump(world.model_dump(mode="json"), file, ensure_ascii=False, indent=2)
        return path


store = SimulationStore()

