"""The agent's workbench in a real sandbox: where a session starts, and how it follows a new
champion. Git on the host builds the history; the sandbox does the rest."""

import subprocess
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from darwin.config import Settings
from darwin.orchestrator import sandbox
from darwin.orchestrator.sandbox import Sandbox

pytestmark = pytest.mark.docker


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def commit_on(repo: Path, parent: str, path: str, text: str, ref: str, mirror: Path) -> str:
    """A commit on `parent` writing `path`, published in the mirror as refs/darwin/<ref>."""
    git(repo, "checkout", "-q", "--detach", parent)
    (repo / path).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", ref)
    sha = git(repo, "rev-parse", "HEAD")
    git(repo, "push", "-q", str(mirror), f"{sha}:refs/darwin/{ref}")
    return sha


@pytest.fixture
async def lab(tmp_path: Path, images: None) -> AsyncIterator[tuple[Settings, Path, str]]:
    repo = tmp_path / "genome"
    repo.mkdir()
    (repo / "a.txt").write_text("a\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "gen-0")
    git(repo, "tag", "gen-0")
    settings = Settings(
        data_dir=tmp_path / "data",
        genome_dir=repo,
        mirror_dir=tmp_path / "mirror.git",
        instance=f"test-{tmp_path.name}",
    )
    gen0 = await sandbox.init_mirror(settings)
    yield settings, repo, gen0


async def opened(settings: Settings, champion: str) -> tuple[sandbox.Workbench, str]:
    box = Sandbox(settings, 1)
    await box.start()
    try:
        bench = await box.open_workbench(champion)
        files = await box.exec("cd /genome && cat a.txt b.txt 2>/dev/null || true")
        return bench, files.output
    finally:
        await box.stop()


async def test_without_a_workbench_the_session_starts_at_the_champion(
    lab: tuple[Settings, Path, str],
) -> None:
    settings, _, gen0 = lab
    bench, files = await opened(settings, gen0)
    assert (bench.head, bench.fresh, bench.ahead) == (gen0, True, 0)
    assert files == "a"


async def test_the_workbench_follows_a_new_champion(lab: tuple[Settings, Path, str]) -> None:
    settings, repo, gen0 = lab
    mirror = settings.mirror_dir
    commit_on(repo, gen0, "b.txt", "work in progress\n", "workbench", mirror)
    gen1 = commit_on(repo, gen0, "a.txt", "champion\n", "gen-1", mirror)
    bench, files = await opened(settings, gen1)
    assert (bench.fresh, bench.rebased, bench.behind, bench.ahead) == (False, True, False, 1)
    assert bench.commits[0].endswith("workbench")
    assert files == "champion\nwork in progress"


async def test_a_conflicting_workbench_stays_where_it_was(lab: tuple[Settings, Path, str]) -> None:
    settings, repo, gen0 = lab
    mirror = settings.mirror_dir
    mine = commit_on(repo, gen0, "a.txt", "mine\n", "workbench", mirror)
    gen1 = commit_on(repo, gen0, "a.txt", "champion\n", "gen-1", mirror)
    bench, files = await opened(settings, gen1)
    assert (bench.head, bench.behind, bench.ahead) == (mine, True, 1)
    assert files == "mine"
