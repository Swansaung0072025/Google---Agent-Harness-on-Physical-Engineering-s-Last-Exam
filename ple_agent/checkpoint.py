"""Checkpoint and resume for long-running tasks.

Task 10 from the backlog. Save task state so a crashed or interrupted
6-hour task can resume from the last valid checkpoint instead of
restarting from scratch. Protects invested work.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any


@dataclass
class TaskCheckpoint:
    task_id: str
    phase: int  # 1-8
    phase_name: str
    timestamp: float = field(default_factory=time.time)
    understanding: dict[str, Any] = field(default_factory=dict)
    inventory_count: int = 0
    evidence_files: list[str] = field(default_factory=list)
    deliverables_created: list[str] = field(default_factory=list)
    missing_deliverables: list[str] = field(default_factory=list)
    plan: list[str] = field(default_factory=list)
    execution_summary: str = ""
    telemetry_summary: dict[str, Any] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)


class CheckpointManager:
    """Manages saving and restoring task state."""

    def __init__(self, checkpoint_dir: str = "/tmp/ple_checkpoints"):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

    def save(self, checkpoint: TaskCheckpoint) -> str:
        """Save a checkpoint to disk. Returns the file path."""
        path = self.checkpoint_dir / f"{checkpoint.task_id}_phase{checkpoint.phase}.json"
        path.write_text(json.dumps(asdict(checkpoint), indent=2, default=str))
        # Also save as "latest"
        latest = self.checkpoint_dir / f"{checkpoint.task_id}_latest.json"
        latest.write_text(json.dumps(asdict(checkpoint), indent=2, default=str))
        return str(path)

    def load_latest(self, task_id: str) -> TaskCheckpoint | None:
        """Load the most recent checkpoint for a task."""
        path = self.checkpoint_dir / f"{task_id}_latest.json"
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text())
            return TaskCheckpoint(**data)
        except Exception:
            return None

    def load_phase(self, task_id: str, phase: int) -> TaskCheckpoint | None:
        """Load a specific phase checkpoint."""
        path = self.checkpoint_dir / f"{task_id}_phase{phase}.json"
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text())
            return TaskCheckpoint(**data)
        except Exception:
            return None

    def has_checkpoint(self, task_id: str) -> bool:
        return (self.checkpoint_dir / f"{task_id}_latest.json").exists()

    def list_checkpoints(self, task_id: str) -> list[int]:
        phases = []
        for p in self.checkpoint_dir.glob(f"{task_id}_phase*.json"):
            try:
                phase = int(p.stem.split("_phase")[1])
                phases.append(phase)
            except (IndexError, ValueError):
                pass
        return sorted(phases)

    def delete(self, task_id: str) -> None:
        for p in self.checkpoint_dir.glob(f"{task_id}_*.json"):
            p.unlink(missing_ok=True)
