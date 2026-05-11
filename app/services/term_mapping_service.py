import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def load_term_mapping() -> dict[str, str]:
    # Externalized vocabulary allows business teams to tune NL mapping
    # without touching planner code.
    mapping_path = Path(__file__).resolve().parents[1] / "config" / "term_mapping.json"
    if not mapping_path.exists():
        return {}
    with mapping_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)
    if not isinstance(payload, dict):
        return {}
    return {str(k): str(v) for k, v in payload.items()}
