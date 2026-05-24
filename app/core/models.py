from __future__ import annotations

from enum import Enum
from math import sqrt
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, Enum):
    BIRTH = "birth"
    DEATH = "death"
    MIGRATION = "migration"
    TRADE = "trade"
    WAR = "war"
    TECHNOLOGY = "technology"
    BELIEF = "belief"
    DISASTER = "disaster"
    POLITY = "polity"


class Position(BaseModel):
    x: int
    y: int

    def distance_to(self, other: "Position") -> float:
        return sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


class Resources(BaseModel):
    food: float = 0.0
    materials: float = 0.0
    wealth: float = 0.0

    def total(self) -> float:
        return self.food + self.materials + self.wealth


class BeliefSystem(BaseModel):
    tradition: float = 0.34
    expansion: float = 0.33
    stewardship: float = 0.33

    def normalized(self) -> "BeliefSystem":
        total = max(0.001, self.tradition + self.expansion + self.stewardship)
        return BeliefSystem(
            tradition=self.tradition / total,
            expansion=self.expansion / total,
            stewardship=self.stewardship / total,
        )

    def similarity(self, other: "BeliefSystem") -> float:
        a = self.normalized()
        b = other.normalized()
        return 1.0 - (
            abs(a.tradition - b.tradition)
            + abs(a.expansion - b.expansion)
            + abs(a.stewardship - b.stewardship)
        ) / 2.0

    def dominant(self) -> str:
        values = self.normalized().model_dump()
        return max(values, key=values.get)


class Desires(BaseModel):
    survival: float = 0.8
    security: float = 0.5
    reproduction: float = 0.4
    wealth: float = 0.4
    influence: float = 0.3
    exploration: float = 0.3


class Technology(BaseModel):
    agriculture: float = 0.2
    metallurgy: float = 0.1
    logistics: float = 0.1
    writing: float = 0.05

    def average(self) -> float:
        return (self.agriculture + self.metallurgy + self.logistics + self.writing) / 4.0


class MemoryItem(BaseModel):
    step: int
    event_type: EventType
    summary: str
    salience: float = 0.5


class Agent(BaseModel):
    id: int
    position: Position
    age: int = 0
    health: float = 1.0
    resources: Resources = Field(default_factory=Resources)
    beliefs: BeliefSystem = Field(default_factory=BeliefSystem)
    desires: Desires = Field(default_factory=Desires)
    technology: Technology = Field(default_factory=Technology)
    polity_id: int | None = None
    memory: list[MemoryItem] = Field(default_factory=list)
    relations: dict[int, float] = Field(default_factory=dict)

    def remember(self, item: MemoryItem, limit: int = 8) -> None:
        self.memory.append(item)
        self.memory = sorted(self.memory, key=lambda m: (m.salience, m.step), reverse=True)[:limit]


class ResourcePatch(BaseModel):
    position: Position
    food: float
    materials: float
    fertility: float


class Institution(BaseModel):
    centralization: float = 0.5
    trade_openness: float = 0.5
    conscription: float = 0.35
    innovation_reward: float = 0.5


class Polity(BaseModel):
    id: int
    name: str
    kind: str = "tribe"
    capital: Position
    member_ids: list[int] = Field(default_factory=list)
    institution: Institution = Field(default_factory=Institution)
    resources: Resources = Field(default_factory=Resources)
    technology: Technology = Field(default_factory=Technology)
    dominant_belief: str = "tradition"
    stability: float = 0.6


class Event(BaseModel):
    step: int
    event_type: EventType
    title: str
    description: str
    position: Position | None = None
    agent_ids: list[int] = Field(default_factory=list)
    polity_ids: list[int] = Field(default_factory=list)
    impact: float = 0.0


class MacroMetrics(BaseModel):
    step: int
    population: int
    polities: int
    total_food: float
    total_materials: float
    total_wealth: float
    average_technology: float
    trade_volume: float
    war_intensity: float
    civilization_complexity: float
    stability: float
    gini_wealth: float
    belief_concentration: float
    collapse_risk: float


class WorldState(BaseModel):
    run_id: str
    step: int
    width: int
    height: int
    agents: list[Agent]
    resources: list[ResourcePatch]
    polities: list[Polity]
    events: list[Event]
    metrics: list[MacroMetrics]
    scenario: str = "baseline"


class SimulationConfig(BaseModel):
    width: int = 32
    height: int = 22
    initial_population: int = 90
    seed: int = 42
    initial_food: float = 4.0
    initial_materials: float = 2.0
    disaster_rate: float = 0.035
    resource_regen: float = 0.18
    migration_pressure: float = 1.35
    trade_rate: float = 0.38
    conflict_rate: float = 0.055
    innovation_rate: float = 0.045
    belief_drift_rate: float = 0.10
    institution: Institution = Field(default_factory=Institution)


class StartSimulationRequest(BaseModel):
    scenario: str = "baseline"
    seed: int | None = None


class StepSimulationRequest(BaseModel):
    run_id: str
    steps: int = Field(default=1, ge=1, le=250)


class RunSimulationRequest(BaseModel):
    scenario: str = "baseline"
    seed: int | None = None
    steps: int = Field(default=100, ge=1, le=1000)


class Scenario(BaseModel):
    id: str
    name: str
    description: str
    overrides: dict[str, Any] = Field(default_factory=dict)
