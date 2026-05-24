from __future__ import annotations

from app.core.models import WorldState


def world_for_ai(world: WorldState) -> dict[str, object]:
    latest = world.metrics[-1].model_dump() if world.metrics else {}
    history = [metric.model_dump() for metric in world.metrics[-12:]]
    return {
        "run_id": world.run_id,
        "scenario": world.scenario,
        "step": world.step,
        "latest": latest,
        "history": history,
        "polities": [
            {
                "id": polity.id,
                "name": polity.name,
                "kind": polity.kind,
                "members": len(polity.member_ids),
                "dominant_belief": polity.dominant_belief,
                "stability": polity.stability,
                "technology": polity.technology.average(),
                "resource_pressure": round(1.0 - min(1.0, polity.resources.food / max(1, len(polity.member_ids) * 2)), 3),
            }
            for polity in sorted(world.polities, key=lambda item: len(item.member_ids), reverse=True)[:8]
        ],
        "recent_events": [
            {
                "step": event.step,
                "type": event.event_type,
                "title": event.title,
                "description": event.description,
                "impact": event.impact,
            }
            for event in world.events[-30:]
        ],
    }


def markdown_report(world: WorldState) -> str:
    summary = world_for_ai(world)
    latest = summary["latest"]
    lines = [
        f"# Civilization Lab Report: {world.run_id}",
        "",
        f"- Scenario: `{world.scenario}`",
        f"- Step: `{world.step}`",
        f"- Population: `{latest.get('population', 0)}`",
        f"- Polities: `{latest.get('polities', 0)}`",
        f"- Complexity: `{latest.get('civilization_complexity', 0)}`",
        f"- Collapse risk: `{latest.get('collapse_risk', 0)}`",
        "",
        "## Polities",
    ]
    for polity in summary["polities"]:
        lines.append(
            f"- {polity['name']} ({polity['kind']}): {polity['members']} agents, "
            f"{polity['dominant_belief']} belief, stability {polity['stability']:.2f}, "
            f"technology {polity['technology']:.2f}, resource pressure {polity['resource_pressure']:.2f}"
        )
    lines.extend(["", "## Recent Events"])
    for event in summary["recent_events"][-15:]:
        lines.append(f"- t{event['step']} `{event['type']}` {event['title']}: {event['description']}")
    return "\n".join(lines) + "\n"
