import re
from pathlib import Path


output_dir = Path("output")


def run_output_dir(run_id: str) -> Path:
    """Keep every run inside its own output directory."""
    if not isinstance(run_id, str) or re.fullmatch(r"[A-Za-z0-9_-]+", run_id) is None:
        raise ValueError("run_id must contain only letters, digits, underscores, or hyphens")

    return output_dir / run_id
