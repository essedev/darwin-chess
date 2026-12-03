"""A match's games kept on disk between restarts, and which of them a resumed match keeps."""

import random
from pathlib import Path

import chess

from darwin.referee import openings
from darwin.referee.checkpoint import MatchCheckpoint
from darwin.referee.match import _resumable
from darwin.referee.models import GameRecord, Termination


def pair(epd: str) -> list[GameRecord]:
    fen = chess.Board(epd).fen()
    return [
        GameRecord("candidate", "champion", "1-0", Termination.CHECKMATE, fen, "1. e4 *"),
        GameRecord("champion", "candidate", "1/2-1/2", Termination.REPETITION, fen, "1. d4 *"),
    ]


def test_games_survive_a_round_trip(tmp_path: Path) -> None:
    checkpoint = MatchCheckpoint.for_match(tmp_path, 7, "a" * 40, "b" * 40)
    book = openings.generate(random.Random(1), 4)
    checkpoint.append(pair(book[0]))
    checkpoint.append(pair(book[1]))
    assert checkpoint.load() == pair(book[0]) + pair(book[1])
    checkpoint.clear()
    assert checkpoint.load() == []


def test_a_torn_last_line_is_dropped(tmp_path: Path) -> None:
    checkpoint = MatchCheckpoint(tmp_path / "c.jsonl")
    book = openings.generate(random.Random(1), 2)
    checkpoint.append(pair(book[0]))
    with checkpoint.path.open("a") as out:
        out.write('{"white": "candid')
    assert checkpoint.load() == pair(book[0])


def test_only_whole_batches_on_the_book_resume() -> None:
    book = openings.generate(random.Random(3), 6)
    games = [g for epd in book[:3] for g in pair(epd)]
    assert _resumable(games, book, batch_pairs=1) == games
    # Two pairs per batch: the third pair is half a batch, played again.
    assert _resumable(games, book, batch_pairs=2) == games[:4]
    # Games on other openings (another seed, another book): the match starts over.
    other = openings.generate(random.Random(4), 6)
    assert _resumable(games, other, batch_pairs=1) == []
