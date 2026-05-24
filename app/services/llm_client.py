from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx


class DeepSeekConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class DeepSeekSettings:
    api_key: str
    model: str = "deepseek-v4-flash"
    base_url: str = "https://api.deepseek.com"

    @classmethod
    def from_env(cls) -> "DeepSeekSettings":
        api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        if not api_key:
            raise DeepSeekConfigurationError("DEEPSEEK_API_KEY is not configured")
        return cls(
            api_key=api_key,
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash").strip() or "deepseek-v4-flash",
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/"),
        )


class DeepSeekClient:
    def __init__(self, settings: DeepSeekSettings | None = None, timeout: float = 30.0) -> None:
        self.settings = settings or DeepSeekSettings.from_env()
        self.timeout = timeout

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.25, max_tokens: int = 600) -> str:
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.settings.base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            data = response.json()
        message = data["choices"][0]["message"]
        content = (message.get("content") or message.get("reasoning_content") or "").strip()
        if not content:
            raise RuntimeError("DeepSeek returned an empty message")
        return content


def test_deepseek_connection() -> dict[str, object]:
    try:
        settings = DeepSeekSettings.from_env()
        client = DeepSeekClient(settings=settings, timeout=20.0)
        content = client.chat(
            [
                {
                    "role": "system",
                    "content": "You are a concise simulation QA assistant.",
                },
                {
                    "role": "user",
                    "content": "Return one short sentence confirming Civilization Lab AI chronicle connectivity.",
                },
            ],
            max_tokens=80,
        )
        return {"configured": True, "ok": True, "model": settings.model, "summary": content}
    except DeepSeekConfigurationError as exc:
        return {"configured": False, "ok": False, "model": None, "summary": str(exc)}
    except Exception as exc:  # pragma: no cover - live provider/network dependent
        return {"configured": True, "ok": False, "model": os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash"), "summary": str(exc)}


def build_chronicle_prompt(world_summary: dict[str, object]) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "You write concise civilization simulation chronicles. "
                "Explain macro patterns from the provided deterministic simulation data. "
                "Do not invent data. Keep output in Markdown."
            ),
        },
        {
            "role": "user",
            "content": (
                "Create a Civilization Lab chronicle with four short sections: "
                "Status, Rising Forces, Fragility, Next Watchpoints.\n\n"
                f"Simulation data:\n{world_summary}"
            ),
        },
    ]


def generate_chronicle(world_summary: dict[str, object]) -> dict[str, object]:
    try:
        settings = DeepSeekSettings.from_env()
        client = DeepSeekClient(settings=settings)
        content = client.chat(build_chronicle_prompt(world_summary), max_tokens=650)
        return {"configured": True, "ok": True, "model": settings.model, "chronicle": content}
    except DeepSeekConfigurationError as exc:
        return {
            "configured": False,
            "ok": False,
            "model": None,
            "chronicle": fallback_chronicle(world_summary),
            "warning": str(exc),
        }
    except Exception as exc:  # pragma: no cover - live provider/network dependent
        return {
            "configured": True,
            "ok": False,
            "model": os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash"),
            "chronicle": fallback_chronicle(world_summary),
            "warning": str(exc),
        }


def fallback_chronicle(world_summary: dict[str, object]) -> str:
    latest = world_summary.get("latest") or {}
    events = world_summary.get("recent_events") or []
    polities = world_summary.get("polities") or []
    return (
        "## Status\n"
        f"Population is {latest.get('population', 'unknown')} across {latest.get('polities', 'unknown')} polities. "
        f"Complexity is {latest.get('civilization_complexity', 'unknown')} and collapse risk is {latest.get('collapse_risk', 'unknown')}.\n\n"
        "## Rising Forces\n"
        f"Technology average is {latest.get('average_technology', 'unknown')}; major polities observed: "
        f"{', '.join(str(p.get('name')) for p in polities[:3]) or 'none'}.\n\n"
        "## Fragility\n"
        f"Recent events include {len(events)} logged shocks or exchanges. War intensity is {latest.get('war_intensity', 'unknown')}.\n\n"
        "## Next Watchpoints\n"
        "Watch resource pressure, belief concentration, and repeated border conflicts."
    )
