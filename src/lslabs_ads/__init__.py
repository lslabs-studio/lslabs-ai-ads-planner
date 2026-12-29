"""Expose the original Skill directory in editable installs. Wheels map it directly."""
from pathlib import Path

__path__ = [str(Path(__file__).resolve().parents[2] / "skills" / "lslabs-ai-ads-planner")]
