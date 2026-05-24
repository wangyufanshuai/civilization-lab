from __future__ import annotations

import random
from collections import Counter, defaultdict
from statistics import mean
from uuid import uuid4

from app.core.models import (
    Agent,
    BeliefSystem,
    Event,
    EventType,
    Institution,
    MacroMetrics,
    MemoryItem,
    Polity,
    Position,
    ResourcePatch,
    Resources,
    SimulationConfig,
    Technology,
    WorldState,
)


POLITY_NAMES = [
    "Aster",
    "Bron",
    "Cairn",
    "Daro",
    "Elen",
    "Ferro",
    "Galen",
    "Haven",
    "Iria",
    "Juno",
]


class CivilizationEngine:
    def __init__(self, config: SimulationConfig, scenario: str = "baseline") -> None:
        self.config = config
        self.scenario = scenario
        self.rng = random.Random(config.seed)
        self.next_agent_id = 1
        self.next_polity_id = 1

    def create_world(self) -> WorldState:
        resources = self._create_resource_grid()
        agents = [self._create_agent() for _ in range(self.config.initial_population)]
        world = WorldState(
            run_id=uuid4().hex[:12],
            step=0,
            width=self.config.width,
            height=self.config.height,
            agents=agents,
            resources=resources,
            polities=[],
            events=[],
            metrics=[],
            scenario=self.scenario,
        )
        self._form_polities(world)
        world.metrics.append(self._measure(world, 0.0, 0.0))
        return world

    def step(self, world: WorldState) -> WorldState:
        world.step += 1
        world.events = []
        self._regenerate_resources(world)
        self._harvest_and_age(world)
        self._migrate(world)
        trade_volume = self._trade(world)
        war_intensity = self._conflict(world)
        self._innovate_and_diffuse(world)
        self._spread_beliefs(world)
        self._disasters(world)
        self._births_and_deaths(world)
        self._form_polities(world)
        world.metrics.append(self._measure(world, trade_volume, war_intensity))
        return world

    def run(self, world: WorldState, steps: int) -> WorldState:
        for _ in range(steps):
            self.step(world)
        return world

    def _create_resource_grid(self) -> list[ResourcePatch]:
        patches = []
        centers = [
            (self.rng.randrange(self.config.width), self.rng.randrange(self.config.height))
            for _ in range(4)
        ]
        for y in range(self.config.height):
            for x in range(self.config.width):
                proximity = max(
                    0.0,
                    1.0
                    - min(abs(x - cx) + abs(y - cy) for cx, cy in centers)
                    / max(self.config.width, self.config.height),
                )
                fertility = min(1.0, 0.25 + proximity + self.rng.random() * 0.35)
                patches.append(
                    ResourcePatch(
                        position=Position(x=x, y=y),
                        food=2.0 + fertility * 6.0,
                        materials=1.0 + self.rng.random() * 4.0,
                        fertility=fertility,
                    )
                )
        return patches

    def _create_agent(self) -> Agent:
        agent_id = self.next_agent_id
        self.next_agent_id += 1
        beliefs = BeliefSystem(
            tradition=self.rng.random(),
            expansion=self.rng.random(),
            stewardship=self.rng.random(),
        ).normalized()
        return Agent(
            id=agent_id,
            position=Position(
                x=self.rng.randrange(self.config.width),
                y=self.rng.randrange(self.config.height),
            ),
            age=self.rng.randrange(12, 45),
            health=0.75 + self.rng.random() * 0.25,
            resources=Resources(
                food=self.config.initial_food,
                materials=self.config.initial_materials,
                wealth=self.rng.random() * 2.0,
            ),
            beliefs=beliefs,
            technology=Technology(
                agriculture=0.15 + self.rng.random() * 0.15,
                metallurgy=0.05 + self.rng.random() * 0.10,
                logistics=0.05 + self.rng.random() * 0.10,
                writing=self.rng.random() * 0.08,
            ),
        )

    def _patch_at(self, world: WorldState, position: Position) -> ResourcePatch:
        return world.resources[position.y * world.width + position.x]

    def _nearby_agents(self, world: WorldState, agent: Agent, radius: float = 2.25) -> list[Agent]:
        return [
            other
            for other in world.agents
            if other.id != agent.id and agent.position.distance_to(other.position) <= radius
        ]

    def _regenerate_resources(self, world: WorldState) -> None:
        for patch in world.resources:
            patch.food = min(10.0, patch.food + patch.fertility * self.config.resource_regen)
            patch.materials = min(8.0, patch.materials + 0.04 * self.config.resource_regen)

    def _harvest_and_age(self, world: WorldState) -> None:
        for agent in world.agents:
            patch = self._patch_at(world, agent.position)
            harvest = min(patch.food, 0.55 + agent.technology.agriculture * 0.9)
            material_take = min(patch.materials, 0.12 + agent.technology.metallurgy * 0.25)
            patch.food -= harvest
            patch.materials -= material_take
            agent.resources.food += harvest - 0.72
            agent.resources.materials += material_take
            agent.resources.wealth += material_take * 0.08
            agent.age += 1
            if agent.resources.food < 0:
                agent.health += agent.resources.food * 0.12
                agent.resources.food = 0
            else:
                agent.health = min(1.0, agent.health + 0.015)

    def _migrate(self, world: WorldState) -> None:
        for agent in world.agents:
            patch = self._patch_at(world, agent.position)
            pressure = self.config.migration_pressure * (1.0 - patch.fertility) + (1.0 - agent.health)
            if pressure < 0.75 and agent.resources.food > 1.0:
                continue
            choices = []
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    nx = min(world.width - 1, max(0, agent.position.x + dx))
                    ny = min(world.height - 1, max(0, agent.position.y + dy))
                    candidate = self._patch_at(world, Position(x=nx, y=ny))
                    choices.append((candidate.food + candidate.materials + candidate.fertility, nx, ny))
            _, nx, ny = max(choices, key=lambda item: item[0] + self.rng.random() * 0.25)
            if (nx, ny) != (agent.position.x, agent.position.y):
                agent.position = Position(x=nx, y=ny)
                if self.rng.random() < 0.10:
                    self._record(
                        world,
                        EventType.MIGRATION,
                        "Migration pressure",
                        f"Agent {agent.id} moved toward richer terrain.",
                        agent.position,
                        [agent.id],
                        [agent.polity_id] if agent.polity_id else [],
                        0.2,
                    )

    def _trade(self, world: WorldState) -> float:
        volume = 0.0
        agents = world.agents[:]
        self.rng.shuffle(agents)
        for agent in agents:
            if self.rng.random() > self.config.trade_rate:
                continue
            neighbors = self._nearby_agents(world, agent, 2.5)
            if not neighbors:
                continue
            partner = max(
                neighbors,
                key=lambda other: agent.beliefs.similarity(other.beliefs)
                + 0.2 * (agent.relations.get(other.id, 0.0)),
            )
            openness = self._polity_openness(world, agent, partner)
            if self.rng.random() > openness:
                continue
            food_delta = min(max(0.0, agent.resources.food - partner.resources.food), 0.35)
            material_delta = min(max(0.0, partner.resources.materials - agent.resources.materials), 0.20)
            agent.resources.food -= food_delta
            partner.resources.food += food_delta
            partner.resources.materials -= material_delta
            agent.resources.materials += material_delta
            wealth_gain = food_delta * 0.18 + material_delta * 0.30
            agent.resources.wealth += wealth_gain
            partner.resources.wealth += wealth_gain
            agent.relations[partner.id] = min(1.0, agent.relations.get(partner.id, 0.0) + 0.05)
            partner.relations[agent.id] = min(1.0, partner.relations.get(agent.id, 0.0) + 0.05)
            volume += food_delta + material_delta + wealth_gain * 2
        if volume > 0:
            self._record(
                world,
                EventType.TRADE,
                "Trade network exchange",
                f"Local exchanges moved {volume:.2f} resource units.",
                None,
                [],
                [],
                volume,
            )
        return volume

    def _polity_openness(self, world: WorldState, a: Agent, b: Agent) -> float:
        if a.polity_id is None or b.polity_id is None or a.polity_id == b.polity_id:
            return 0.75
        polities = {polity.id: polity for polity in world.polities}
        return (polities[a.polity_id].institution.trade_openness + polities[b.polity_id].institution.trade_openness) / 2

    def _conflict(self, world: WorldState) -> float:
        intensity = 0.0
        for agent in world.agents[:]:
            if self.rng.random() > self.config.conflict_rate:
                continue
            neighbors = [
                n
                for n in self._nearby_agents(world, agent, 1.5)
                if n.polity_id != agent.polity_id and n.id != agent.id
            ]
            if not neighbors:
                continue
            opponent = min(neighbors, key=lambda n: agent.beliefs.similarity(n.beliefs))
            scarcity = max(0.0, 1.0 - agent.resources.food / 2.0)
            hostility = 1.0 - agent.beliefs.similarity(opponent.beliefs)
            chance = min(0.85, scarcity * 0.40 + hostility * 0.30 + self._conscription(world, agent) * 0.25)
            if self.rng.random() > chance:
                continue
            a_power = agent.health + agent.technology.metallurgy + self.rng.random() * 0.5
            b_power = opponent.health + opponent.technology.metallurgy + self.rng.random() * 0.5
            winner, loser = (agent, opponent) if a_power >= b_power else (opponent, agent)
            transfer = min(loser.resources.wealth, 0.45)
            loser.resources.wealth -= transfer
            winner.resources.wealth += transfer
            loser.health -= 0.18 + self._conscription(world, winner) * 0.18
            intensity += abs(a_power - b_power) + 0.5
            self._record(
                world,
                EventType.WAR,
                "Border conflict",
                f"Agent {winner.id} defeated {loser.id} in a local clash.",
                loser.position,
                [winner.id, loser.id],
                [pid for pid in [winner.polity_id, loser.polity_id] if pid],
                0.8,
            )
        return intensity

    def _conscription(self, world: WorldState, agent: Agent) -> float:
        polity = next((p for p in world.polities if p.id == agent.polity_id), None)
        return polity.institution.conscription if polity else self.config.institution.conscription

    def _innovate_and_diffuse(self, world: WorldState) -> None:
        for agent in world.agents:
            reward = self._innovation_reward(world, agent)
            if self.rng.random() < self.config.innovation_rate * (1.0 + reward):
                field = self.rng.choice(["agriculture", "metallurgy", "logistics", "writing"])
                setattr(agent.technology, field, min(1.0, getattr(agent.technology, field) + 0.025))
                self._record(
                    world,
                    EventType.TECHNOLOGY,
                    "Technical innovation",
                    f"Agent {agent.id} improved {field}.",
                    agent.position,
                    [agent.id],
                    [agent.polity_id] if agent.polity_id else [],
                    0.35,
                )
            for neighbor in self._nearby_agents(world, agent, 1.8):
                if self.rng.random() < self.config.trade_rate * 0.04:
                    self._diffuse_technology(agent.technology, neighbor.technology)

    def _innovation_reward(self, world: WorldState, agent: Agent) -> float:
        polity = next((p for p in world.polities if p.id == agent.polity_id), None)
        return polity.institution.innovation_reward if polity else self.config.institution.innovation_reward

    @staticmethod
    def _diffuse_technology(source: Technology, target: Technology) -> None:
        for field in ["agriculture", "metallurgy", "logistics", "writing"]:
            source_value = getattr(source, field)
            target_value = getattr(target, field)
            if source_value > target_value:
                setattr(target, field, target_value + (source_value - target_value) * 0.10)

    def _spread_beliefs(self, world: WorldState) -> None:
        for agent in world.agents:
            neighbors = self._nearby_agents(world, agent, 1.8)
            if not neighbors or self.rng.random() > self.config.belief_drift_rate:
                continue
            influencer = max(neighbors, key=lambda n: n.resources.wealth + n.health + n.technology.writing)
            agent.beliefs = BeliefSystem(
                tradition=agent.beliefs.tradition * 0.92 + influencer.beliefs.tradition * 0.08,
                expansion=agent.beliefs.expansion * 0.92 + influencer.beliefs.expansion * 0.08,
                stewardship=agent.beliefs.stewardship * 0.92 + influencer.beliefs.stewardship * 0.08,
            ).normalized()

    def _disasters(self, world: WorldState) -> None:
        if self.rng.random() > self.config.disaster_rate:
            return
        epicenter = Position(x=self.rng.randrange(world.width), y=self.rng.randrange(world.height))
        kind = self.rng.choice(["drought", "plague", "storm", "resource blight"])
        affected = [
            agent for agent in world.agents if agent.position.distance_to(epicenter) <= self.rng.uniform(2.0, 4.5)
        ]
        for agent in affected:
            if kind == "plague":
                agent.health -= 0.18
            else:
                agent.resources.food = max(0.0, agent.resources.food - 0.8)
        for patch in world.resources:
            if patch.position.distance_to(epicenter) <= 3.5:
                patch.food *= 0.65
        self._record(
            world,
            EventType.DISASTER,
            kind.title(),
            f"{kind.title()} affected {len(affected)} agents near ({epicenter.x}, {epicenter.y}).",
            epicenter,
            [a.id for a in affected[:8]],
            [],
            float(len(affected)),
        )

    def _births_and_deaths(self, world: WorldState) -> None:
        survivors = []
        births = []
        for agent in world.agents:
            old_age_pressure = max(0.0, (agent.age - 78) / 50.0)
            if agent.health <= 0 or self.rng.random() < old_age_pressure:
                self._record(
                    world,
                    EventType.DEATH,
                    "Agent death",
                    f"Agent {agent.id} died from hardship or age.",
                    agent.position,
                    [agent.id],
                    [agent.polity_id] if agent.polity_id else [],
                    0.4,
                )
                continue
            survivors.append(agent)
            if 18 <= agent.age <= 46 and agent.resources.food > 3.0 and self.rng.random() < 0.018:
                child = self._create_agent()
                child.position = agent.position
                child.age = 0
                child.polity_id = agent.polity_id
                child.beliefs = agent.beliefs
                child.technology = agent.technology
                child.resources = Resources(food=1.5, materials=0.2, wealth=0.0)
                agent.resources.food -= 1.0
                births.append(child)
        world.agents = survivors + births
        if births:
            self._record(
                world,
                EventType.BIRTH,
                "Population growth",
                f"{len(births)} children were born.",
                None,
                [a.id for a in births],
                [],
                float(len(births)),
            )

    def _form_polities(self, world: WorldState) -> None:
        cell_agents: dict[tuple[int, int], list[Agent]] = defaultdict(list)
        for agent in world.agents:
            cell_agents[(agent.position.x // 5, agent.position.y // 5)].append(agent)
        polities = []
        for _, members in cell_agents.items():
            if len(members) < 5:
                for member in members:
                    member.polity_id = None
                continue
            existing_id = Counter(m.polity_id for m in members if m.polity_id).most_common(1)
            polity_id = existing_id[0][0] if existing_id else self.next_polity_id
            if not existing_id:
                self.next_polity_id += 1
            centroid_x = round(mean(m.position.x for m in members))
            centroid_y = round(mean(m.position.y for m in members))
            avg_tech = Technology(
                agriculture=mean(m.technology.agriculture for m in members),
                metallurgy=mean(m.technology.metallurgy for m in members),
                logistics=mean(m.technology.logistics for m in members),
                writing=mean(m.technology.writing for m in members),
            )
            beliefs = Counter(m.beliefs.dominant() for m in members)
            kind = "nation" if len(members) >= 18 and avg_tech.writing > 0.12 else "tribe"
            institution = Institution(
                centralization=min(0.95, self.config.institution.centralization + len(members) / 150),
                trade_openness=self.config.institution.trade_openness,
                conscription=self.config.institution.conscription,
                innovation_reward=self.config.institution.innovation_reward,
            )
            polity = Polity(
                id=polity_id,
                name=f"{POLITY_NAMES[(polity_id - 1) % len(POLITY_NAMES)]} {kind.title()}",
                kind=kind,
                capital=Position(x=centroid_x, y=centroid_y),
                member_ids=[m.id for m in members],
                institution=institution,
                resources=Resources(
                    food=sum(m.resources.food for m in members),
                    materials=sum(m.resources.materials for m in members),
                    wealth=sum(m.resources.wealth for m in members),
                ),
                technology=avg_tech,
                dominant_belief=beliefs.most_common(1)[0][0],
                stability=max(0.05, min(1.0, 0.55 + len(members) / 120 - beliefs.most_common(1)[0][1] / len(members) * 0.15)),
            )
            for member in members:
                member.polity_id = polity.id
            polities.append(polity)
        previous_ids = {p.id for p in world.polities}
        new_ids = {p.id for p in polities} - previous_ids
        world.polities = polities
        for polity in polities:
            if polity.id in new_ids:
                self._record(
                    world,
                    EventType.POLITY,
                    "New polity formed",
                    f"{polity.name} emerged with {len(polity.member_ids)} members.",
                    polity.capital,
                    polity.member_ids[:8],
                    [polity.id],
                    float(len(polity.member_ids)),
                )

    def _measure(self, world: WorldState, trade_volume: float, war_intensity: float) -> MacroMetrics:
        population = len(world.agents)
        food = sum(agent.resources.food for agent in world.agents)
        materials = sum(agent.resources.materials for agent in world.agents)
        wealth = sum(agent.resources.wealth for agent in world.agents)
        avg_tech = mean([agent.technology.average() for agent in world.agents] or [0.0])
        stability = mean([p.stability for p in world.polities] or [0.4])
        belief_counts = Counter(agent.beliefs.dominant() for agent in world.agents)
        belief_concentration = max(belief_counts.values(), default=0) / max(1, population)
        complexity = min(100.0, population * 0.18 + len(world.polities) * 4.0 + avg_tech * 55 + trade_volume * 0.25)
        collapse_risk = min(1.0, max(0.0, 0.45 + war_intensity * 0.025 - food / max(1, population) * 0.08 - stability * 0.25))
        return MacroMetrics(
            step=world.step,
            population=population,
            polities=len(world.polities),
            total_food=round(food, 3),
            total_materials=round(materials, 3),
            total_wealth=round(wealth, 3),
            average_technology=round(avg_tech, 4),
            trade_volume=round(trade_volume, 3),
            war_intensity=round(war_intensity, 3),
            civilization_complexity=round(complexity, 3),
            stability=round(stability, 3),
            gini_wealth=round(self._gini([agent.resources.wealth for agent in world.agents]), 3),
            belief_concentration=round(belief_concentration, 3),
            collapse_risk=round(collapse_risk, 3),
        )

    @staticmethod
    def _gini(values: list[float]) -> float:
        if not values:
            return 0.0
        sorted_values = sorted(max(0.0, value) for value in values)
        total = sum(sorted_values)
        if total == 0:
            return 0.0
        weighted = sum((index + 1) * value for index, value in enumerate(sorted_values))
        return (2 * weighted) / (len(values) * total) - (len(values) + 1) / len(values)

    def _record(
        self,
        world: WorldState,
        event_type: EventType,
        title: str,
        description: str,
        position: Position | None,
        agent_ids: list[int],
        polity_ids: list[int],
        impact: float,
    ) -> None:
        event = Event(
            step=world.step,
            event_type=event_type,
            title=title,
            description=description,
            position=position,
            agent_ids=agent_ids,
            polity_ids=polity_ids,
            impact=impact,
        )
        world.events.append(event)
        for agent in world.agents:
            if agent.id in agent_ids:
                agent.remember(
                    MemoryItem(
                        step=world.step,
                        event_type=event_type,
                        summary=description,
                        salience=min(1.0, 0.25 + impact / 5.0),
                    )
                )
