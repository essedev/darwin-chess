"""The games of an SPRT match kept batch by batch, so a restart resumes the match instead of
playing it again from the first game (DECISIONS #31).

One JSON line per game, appended after every batch. The file is named by the experiment,
the candidate commit and the opponent commit: games played by other binaries are never
mixed in, and a candidate replayed on a new champion starts a new file.
"""

import json
import logging
from dataclasses import asdict
from pathlib import Path

from darwin.referee.models import GameRecord, Termination

log = logging.getLogger(__name__)


class MatchCheckpoint:
    """Games already played in one match, on disk under the data dir."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @classmethod
    def for_match(
        cls, data_dir: Path, experiment_id: int, candidate: str, opponent: str
    ) -> "MatchCheckpoint":
        """The checkpoint of experiment `experiment_id`, candidate against opponent commit."""
        name = f"exp-{experiment_id}-{candidate[:12]}-{opponent[:12]}.jsonl"
        return cls(data_dir / "checkpoints" / name)

    def load(self) -> list[GameRecord]:
        """The games saved so far; a torn last line (a crash mid-write) is dropped."""
        if not self.path.exists():
            return []
        games = []
        for line in self.path.read_text().splitlines():
            try:
                row = json.loads(line)
                games.append(GameRecord(**{**row, "termination": Termination(row["termination"])}))
            except (ValueError, TypeError, KeyError):
                log.warning("checkpoint %s: unreadable line dropped", self.path.name)
                break
        return games

    def append(self, games: list[GameRecord]) -> None:
        """Adds the games of one batch."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as out:
            for game in games:
                out.write(json.dumps({**asdict(game), "termination": game.termination.value}))
                out.write("\n")

    def clear(self) -> None:
        """Removes the file once the verdict is recorded."""
        self.path.unlink(missing_ok=True)
