"""Long CPU-only jobs started by the agent (`run_job`): self-play, training.

A job runs on a snapshot of the working tree, in its own container without network, with
a CPU, time and disk ceiling. Its output stays under the data dir and is readable by later
sessions at /jobs/<id>/out; the agent deletes old outputs itself to stay under the quota.
A job outlives a restart of core: the next start adopts its container and keeps watching it
(DECISIONS #32).
"""

import asyncio
import logging
import os
import shutil
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

from darwin.config import Settings
from darwin.ledger.store import Ledger
from darwin.orchestrator import sandbox
from darwin.referee import docker

log = logging.getLogger(__name__)

MAX_RUNNING = 1
LOG_TAIL_LINES = 40
STOPPED = "stopped by the agent"  # the cause a stop writes first, like "time limit"
PAUSED = "the agent is paused"  # a job closed at a startup with the agent off
STOP_WAIT_S = 60.0
DISK_CHECK_EVERY_S = 30.0
GB = 1024**3


def usage_bytes(path: Path) -> int:
    """Bytes under `path`, links not followed (the files are written by agent code)."""
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except FileNotFoundError:
                continue  # removed while we walk
    return total


class JobError(Exception):
    pass


class Jobs:
    def __init__(
        self, settings: Settings, ledger: Ledger, on_done: Callable[[int], Awaitable[None]]
    ) -> None:
        self.settings = settings
        self.ledger = ledger
        self.on_done = on_done
        self._watchers: dict[int, asyncio.Task[None]] = {}
        self._stopping: set[int] = set()

    @property
    def root(self) -> Path:
        return self.settings.data_dir / "jobs"

    async def storage(self) -> tuple[float, float]:
        """GB used by all job outputs, and the ceiling."""
        used = await asyncio.to_thread(usage_bytes, self.root)
        return used / GB, self.settings.jobs_disk_gb

    async def live_log(self, job_id: int) -> str | None:
        """The last lines a running job printed, read from its container; None when they
        cannot be read. Agent text, like the tail kept when a job ends."""
        logs = await docker.run(
            [self.settings.docker_bin, "logs", "--tail", str(LOG_TAIL_LINES),
             f"darwin-job-{int(job_id)}"],
            30,
        )  # fmt: skip
        if logs.returncode != 0 or logs.timed_out:
            return None
        return (logs.stdout + logs.stderr)[-4000:]

    async def stop(self, job_id: int) -> None:
        """Kills a running job and returns once it is recorded as killed, its output and log
        tail kept. The agent asked for it, so no job_done event follows."""
        watcher = self._watchers.get(job_id)
        running = {job.id for job in await self.ledger.jobs(running_only=True)}
        if job_id not in running or watcher is None:
            raise JobError(f"job {job_id} is not running")
        self._stopping.add(job_id)
        killed = await docker.run(
            [self.settings.docker_bin, "kill", f"darwin-job-{int(job_id)}"], 60
        )
        if killed.returncode != 0 and not watcher.done():
            self._stopping.discard(job_id)
            raise JobError(f"could not stop job {job_id}: {killed.stderr.strip()[-300:]}")
        await asyncio.wait_for(asyncio.shield(watcher), STOP_WAIT_S)

    async def delete(self, job_id: int) -> float:
        """Removes a finished job's files; returns the GB freed."""
        if any(job.id == job_id for job in await self.ledger.jobs(running_only=True)):
            raise JobError(f"job {job_id} is still running")
        target = self.root / str(int(job_id))
        if not target.is_dir():
            raise JobError(f"job {job_id} has no files")
        freed = await asyncio.to_thread(usage_bytes, target)
        await asyncio.to_thread(shutil.rmtree, target)
        return freed / GB

    async def start(self, experiment_id: int, command: str, purpose: str, hours: float) -> int:
        if len(await self.ledger.jobs(running_only=True)) >= MAX_RUNNING:
            raise JobError(f"at most {MAX_RUNNING} job at a time: wait for the running one")
        used, ceiling = await self.storage()
        if used >= ceiling:
            raise JobError(
                f"job storage is full ({used:.1f} of {ceiling:g} GB): delete old "
                "outputs with run_job action delete"
            )
        cpus = self.settings.job_cpus
        job_id = await self.ledger.start_job(experiment_id, command, purpose, cpus, hours)
        snapshot = await sandbox.helper(
            self.settings,
            f"""
mkdir -p /jobs/{job_id}/src /jobs/{job_id}/out
tar -C /genome --exclude=./target -cf - . | tar -C /jobs/{job_id}/src -xf -
ln -s /tmp/target /jobs/{job_id}/src/target
""",
            extra_mounts=[(self.settings.data_dir / "jobs", "/jobs")],
        )
        if snapshot.code != 0:
            await self.ledger.finish_job(job_id, "failed", None, snapshot.output[-2000:])
            raise JobError(f"could not snapshot the working tree: {snapshot.output[-300:]}")
        run_id = docker.new_run_id()
        base = self.settings.data_dir / "jobs" / str(job_id)
        argv = [
            self.settings.docker_bin,
            "run",
            "-d",
            "--name",
            f"darwin-job-{job_id}",
            "--init",
            "--network",
            "none",
            "--cpus",
            str(cpus),
            "--memory",
            self.settings.job_memory,
            "--pids-limit",
            "512",
            "--read-only",
            "--tmpfs",
            "/tmp:exec,size=4g",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "1000:1000",
            "-e",
            "HOME=/tmp",
            "-e",
            "CARGO_HOME=/tmp/cargo",
            # Builds stay in memory, outside the quota; the `target` link in the snapshot keeps
            # the contract's path, target/release/genome, working in a job too.
            "-e",
            "CARGO_TARGET_DIR=/tmp/target",
            "-e",
            f"OMP_NUM_THREADS={int(cpus)}",  # PyTorch and rayon see every core otherwise
            "-e",
            f"RAYON_NUM_THREADS={int(cpus)}",
            *docker.labels(self.settings, run_id),
            "--label",
            f"{docker.JOB_LABEL}={job_id}",
            "-v",
            f"{base / 'src'}:/job/src",
            "-v",
            f"{base / 'out'}:/job/out",
            "-w",
            "/job/src",
            self.settings.lab_image,
            "bash",
            "-c",
            command,
        ]
        started = await docker.run(argv, 120)
        if started.returncode != 0:
            await self.ledger.finish_job(job_id, "failed", None, started.stderr[-2000:])
            raise JobError(f"job did not start: {started.stderr.strip()[-300:]}")
        self._watch_in_background(job_id, run_id, hours * 3600, base / "out")
        return job_id

    def _watch_in_background(self, job_id: int, run_id: str, seconds: float, out: Path) -> None:
        task = asyncio.create_task(self._watch(job_id, run_id, seconds, out))
        self._watchers[job_id] = task
        task.add_done_callback(lambda _: self._watchers.pop(job_id, None))

    async def _watch(self, job_id: int, run_id: str, seconds: float, out: Path) -> None:
        name = f"darwin-job-{job_id}"
        docker_bin = self.settings.docker_bin
        limit = self.settings.job_disk_gb * GB
        try:
            waiting = asyncio.create_task(docker.run([docker_bin, "wait", name], max(seconds, 1)))
            killed_for = None
            while not waiting.done():
                await asyncio.wait({waiting}, timeout=DISK_CHECK_EVERY_S)
                if not waiting.done() and await asyncio.to_thread(usage_bytes, out) > limit:
                    killed_for = f"disk quota: output over {self.settings.job_disk_gb:g} GB"
                    await docker.run([docker_bin, "kill", name], 60)
            waited = waiting.result()
            logs = await docker.run([docker_bin, "logs", "--tail", str(LOG_TAIL_LINES), name], 60)
            tail = (logs.stdout + logs.stderr)[-4000:]
            if killed_for is not None:
                await self.ledger.finish_job(job_id, "killed", None, f"{killed_for}\n{tail}")
            elif job_id in self._stopping:
                await self.ledger.finish_job(job_id, "killed", None, f"{STOPPED}\n{tail}")
            elif waited.timed_out:
                await self.ledger.finish_job(job_id, "killed", None, f"time limit\n{tail}")
            else:
                code = int(waited.stdout.strip() or -1)
                await self.ledger.finish_job(job_id, "done" if code == 0 else "failed", code, tail)
        except Exception as exc:
            log.exception("job %s watcher failed", job_id)
            await self.ledger.finish_job(job_id, "failed", None, f"watcher error: {exc}")
        # Not in a finally: when core stops, the watcher is cancelled and the job keeps
        # running for the next start to adopt.
        await docker.remove_run_containers(self.settings, run_id)
        if job_id in self._stopping:
            self._stopping.discard(job_id)  # the agent stopped it and knows
            return
        await self.on_done(job_id)

    async def recover(self, *, adopt: bool = True) -> None:
        """Jobs left running by a previous process: a container still there is adopted and
        watched for the rest of its time; a job whose container is gone is closed. Job
        containers the ledger does not know as running are removed. With `adopt` off (the
        agent is paused, so no session would read them) every running job is killed and
        closed, its output and log tail kept."""
        running = {job.id: job for job in await self.ledger.jobs(running_only=True)}
        listed = await docker.run(
            [self.settings.docker_bin, "ps", "-a",
             "--filter", f"label={docker.INSTANCE_LABEL}={self.settings.instance}",
             "--filter", f"label={docker.JOB_LABEL}",
             "--format", f'{{{{.Names}}}} {{{{.Label "{docker.JOB_LABEL}"}}}} '
                         f'{{{{.Label "{docker.RUN_LABEL}"}}}}'],
            30,
        )  # fmt: skip
        if listed.returncode != 0:
            raise JobError(f"docker ps failed: {listed.stderr.strip()}")
        adopted = set()
        for line in listed.stdout.splitlines():
            name, job_label, run_id = (line.split() + ["", "", ""])[:3]
            job = running.get(int(job_label)) if job_label.isdigit() else None
            if job is None or name != f"darwin-job-{job.id}" or not run_id:
                await docker.run([self.settings.docker_bin, "rm", "-f", name], 60)
                continue
            if not adopt:
                await self._close_paused(job.id, name, run_id)
                adopted.add(job.id)
                continue
            left = job.max_hours * 3600 - (datetime.now(UTC) - job.created_at).total_seconds()
            self._watch_in_background(job.id, run_id, left, self.root / str(job.id) / "out")
            adopted.add(job.id)
            log.info("job %s adopted after a restart, %.1f hours left", job.id, left / 3600)
        for job_id in running.keys() - adopted:
            await self.ledger.finish_job(job_id, "killed", None, "orchestrator restarted")

    async def _close_paused(self, job_id: int, name: str, run_id: str) -> None:
        docker_bin = self.settings.docker_bin
        await docker.run([docker_bin, "kill", name], 60)
        logs = await docker.run([docker_bin, "logs", "--tail", str(LOG_TAIL_LINES), name], 60)
        tail = (logs.stdout + logs.stderr)[-4000:]
        await self.ledger.finish_job(job_id, "killed", None, f"{PAUSED}\n{tail}")
        await docker.remove_run_containers(self.settings, run_id)
        log.info("job %s killed at startup: the agent is paused", job_id)
