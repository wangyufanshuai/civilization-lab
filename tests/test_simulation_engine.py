from app.core.models import SimulationConfig
from app.simulation.engine import CivilizationEngine


def test_agent_lifecycle_and_migration_pressure_runs() -> None:
    config = SimulationConfig(width=14, height=10, initial_population=30, seed=7, migration_pressure=2.0)
    engine = CivilizationEngine(config)
    world = engine.create_world()

    initial_population = len(world.agents)
    engine.run(world, 25)

    assert world.step == 25
    assert len(world.metrics) == 26
    assert len(world.agents) > 0
    assert len(world.agents) != initial_population or any(event.event_type == "migration" for event in world.events)


def test_trade_does_not_destroy_population_and_records_metrics() -> None:
    config = SimulationConfig(width=12, height=8, initial_population=35, seed=11, trade_rate=1.0, conflict_rate=0.0)
    engine = CivilizationEngine(config)
    world = engine.create_world()
    total_before = sum(agent.resources.total() for agent in world.agents)

    engine.step(world)
    total_after = sum(agent.resources.total() for agent in world.agents)

    assert len(world.agents) > 0
    assert total_after >= total_before * 0.75
    assert world.metrics[-1].trade_volume >= 0


def test_conflict_and_technology_are_observable() -> None:
    config = SimulationConfig(
        width=10,
        height=8,
        initial_population=45,
        seed=13,
        conflict_rate=0.5,
        innovation_rate=0.5,
    )
    engine = CivilizationEngine(config)
    world = engine.create_world()

    engine.run(world, 10)

    assert world.metrics[-1].average_technology >= world.metrics[0].average_technology
    assert world.metrics[-1].war_intensity >= 0


def test_fixed_seed_is_reproducible() -> None:
    config_a = SimulationConfig(width=10, height=8, initial_population=20, seed=99)
    config_b = SimulationConfig(width=10, height=8, initial_population=20, seed=99)
    world_a = CivilizationEngine(config_a).run(CivilizationEngine(config_a).create_world(), 0)
    world_b = CivilizationEngine(config_b).run(CivilizationEngine(config_b).create_world(), 0)

    assert [agent.model_dump() for agent in world_a.agents] == [agent.model_dump() for agent in world_b.agents]

