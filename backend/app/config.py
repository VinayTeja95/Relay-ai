"""Settings, read from environment variables (and an optional .env in the repo root)."""

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MODEL = "claude-opus-5-6"


@dataclass(frozen=True)
class Settings:
    db_path: Path
    # Demo loading, the demo clock and reset are only allowed in a local workspace.
    local_mode: bool = True
    provider: str = "mock"  # "mock" or "claude"
    api_key: str = field(default="", repr=False)  # repr=False keeps it out of logs
    model: str = DEFAULT_MODEL
    max_budget_usd: float = 0.10  # per request to Claude
    daily_call_limit: int = 20
    # Only tests set this, to point the SDK at a local stand-in. Never read from the environment.
    api_base_url: str = ""


def read_env_file(path: Path) -> dict[str, str]:
    """Parse simple KEY=value lines, which is all .env.example uses."""
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def load_settings(env_file: Path = REPO_ROOT / ".env") -> Settings:
    from_file = read_env_file(env_file)
    values = {**from_file, **os.environ}  # real environment wins
    provider = values.get("RELAY_PROVIDER") or "mock"
    if provider not in ("mock", "claude"):
        raise ValueError(f"RELAY_PROVIDER must be 'mock' or 'claude', not {provider!r}")
    # The key must be put in .env on purpose. A key that merely happens to be exported
    # in the shell (a work key, say) is never picked up.
    api_key = from_file.get("ANTHROPIC_API_KEY", "")
    if provider == "claude" and not api_key:
        raise ValueError(
            "RELAY_PROVIDER=claude needs ANTHROPIC_API_KEY in the .env file. "
            "Use a personal, authorized key, or remove RELAY_PROVIDER to use mock mode."
        )
    default_db = REPO_ROOT / "backend" / "data" / "relay.db"
    return Settings(
        db_path=Path(values.get("RELAY_DB_PATH") or default_db),
        local_mode=values.get("RELAY_LOCAL_MODE", "true").lower() == "true",
        provider=provider,
        api_key=api_key,
        model=values.get("RELAY_MODEL") or DEFAULT_MODEL,
        max_budget_usd=float(values.get("RELAY_MAX_BUDGET_USD") or 0.10),
        daily_call_limit=int(values.get("RELAY_DAILY_CALL_LIMIT") or 20),
    )
