"""Run the API, workers, scheduler and React management app from one entry point."""

from __future__ import annotations

import argparse
import os
import queue
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "src" / "frontend" / "management-web-app"
# Every backend child also appends its console output here, so a worker that
# exits can be diagnosed after the fact (e.g. .runtime/logs/local-m04-1.log).
PROCESS_LOG_ROOT = ROOT / ".runtime" / "logs"
MANAGEMENT_PORTS = (8000, 5173)
MIGRATION_TIMEOUT_SECONDS = 120
# 8 Layer 2 + 6 Layer 3 solo workers. Every solo worker is a full Python process (~230 MB
# resident, ~0.2 GB committed with OpenBLAS pinned to one thread in data_platform/__init__),
# so the cap is set by a 16 GB development machine, not by Redis: 19 workers with the old
# ~0.7 GB commit each exhausted its commit limit (MemoryError in large Mongo routes). M01
# semantic routes travel in bundles of 100, so 4 store consumers keep Layer 3 throughput.
# Peak Redis clients stay ~62 of 256.
MAX_LOCAL_WORKER_PROCESSES = 16
SUPABASE_SESSION_POOLER_PORT = "5432"
SUPABASE_TRANSACTION_POOLER_PORT = "6543"
#: One Control Plane screen fans out ~10 concurrent reads, each holding a pooled connection for
#: seconds; the shared default (2 + 4) starved them (QueuePool TimeoutError -> 500/503 on /health).
#: Only the API process gets a larger client pool; Supavisor keeps idle client connections cheap.
API_TRANSACTION_POOL_SIZE = "8"
API_TRANSACTION_POOL_OVERFLOW = "8"
LAUNCHER_DATABASE_KEYS = frozenset(
    {
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST",
        "DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT",
    }
)

# Redis client budget guard.  A solo Celery worker holds 2 broker connections
# while idle and 4 while a task publishes status/dispatches (consumer +
# producer channels); the API publishes commands and the scheduler only
# produces.  The default matches the configured Redis Cloud database
# (256 connections max); override DATA_PLATFORM_BROKER_MAX_CLIENTS if the
# broker plan changes.
BROKER_CLIENTS_PER_WORKER = 4
BROKER_CLIENTS_API = 4
BROKER_CLIENTS_SCHEDULER = 2
BROKER_CLIENT_HEADROOM = 2  # ad-hoc tooling such as `celery inspect`
DEFAULT_BROKER_MAX_CLIENTS = 256
# Supervision: a process that exits unexpectedly is restarted, but a crash
# loop stops the runtime with a clear error instead of flapping forever.
SUPERVISOR_POLL_SECONDS = 2.0
SUPERVISOR_RESTART_WINDOW_SECONDS = 600.0
SUPERVISOR_MAX_RESTARTS_PER_WINDOW = 5

LOCAL_WORKER_GROUPS: tuple[tuple[str, str, int], ...] = (
    (
        "control",
        "foundation.smoke.v1,layer1.m03.runs.v1,layer2.processing-workflow.v1,layer2.status.v1",
        1,
    ),
    # M02 performs network-bound structured reads while M03 performs CPU-bound
    # document parsing.  Keeping them on separate consumers prevents a large
    # file manifest from starving a concurrently published database manifest.
    ("nosql_ingestion", "layer2.m02.nosql-ingestion.v1", 1),
    ("document_extraction", "layer2.m03.document-extraction.v1", 2),
    ("m04", "layer2.m04.normalization.v1,layer2.m04.recovery.v1", 1),
    # M05 mutates one organization-wide blocking index.  A dedicated solo
    # consumer preserves cohort ordering so two sources cannot both perform
    # lookup-before-add concurrently and miss a cross-source candidate pair.
    ("entity_resolution", "layer2.m05.entity-resolution.v1", 1),
    (
        "downstream",
        "layer2.m06.semantic-enrichment.v1,layer2.m07.chunking-embedding.v1,"
        "layer2.m08.quality-review.v1",
        1,
    ),
    ("maintenance", "layer2.maintenance.v1,layer2.recovery.v1", 1),
    # L3-M04 coordination (route results, outbox relay, sync, heads) on its own consumers so
    # store work never starves it; results and the relay are safe to run concurrently.
    ("layer3_control", "layer3.m04.v1", 2),
    # Store route queues (M01 curated, M02 vector, M03 graph). A queue whose store is not
    # composed simply stays empty; M04 holds such routes.
    (
        "layer3",
        "layer3.m01.routes.v1,layer3.m02.routes.v1,layer3.m03.routes.v1,layer3.materialization.v1",
        4,
    ),
)


def _worker_process_count(group: str, default: int) -> int:
    variable = f"DATA_PLATFORM_{group.upper()}_WORKER_PROCESSES"
    raw = os.environ.get(variable, str(default))
    try:
        value = int(raw)
    except ValueError as error:
        raise RuntimeError(f"{variable} must be an integer") from error
    if not 1 <= value <= 16:
        raise RuntimeError(f"{variable} must be between 1 and 16")
    return value


def broker_max_clients() -> int:
    raw = os.environ.get("DATA_PLATFORM_BROKER_MAX_CLIENTS", str(DEFAULT_BROKER_MAX_CLIENTS))
    try:
        value = int(raw)
    except ValueError as error:
        raise RuntimeError("DATA_PLATFORM_BROKER_MAX_CLIENTS must be an integer") from error
    if value < 10:
        raise RuntimeError("DATA_PLATFORM_BROKER_MAX_CLIENTS must be at least 10")
    return value


def broker_client_estimate(worker_processes: int) -> int:
    """Peak Redis clients for the API, scheduler and busy solo workers."""
    return (
        BROKER_CLIENTS_API + BROKER_CLIENTS_SCHEDULER + worker_processes * BROKER_CLIENTS_PER_WORKER
    )


def worker_commands() -> tuple[tuple[str, ...], ...]:
    """Build bounded Windows-safe solo workers with explicit queue ownership."""
    process_counts = {
        group: _worker_process_count(group, default)
        for group, _queues, default in LOCAL_WORKER_GROUPS
    }
    total_processes = sum(process_counts.values())
    if total_processes > MAX_LOCAL_WORKER_PROCESSES:
        raise RuntimeError(
            "local worker process total "
            f"{total_processes} exceeds the safe connection budget "
            f"{MAX_LOCAL_WORKER_PROCESSES}; rebalance DATA_PLATFORM_*_WORKER_PROCESSES"
        )
    broker_clients = broker_client_estimate(total_processes)
    broker_budget = broker_max_clients() - BROKER_CLIENT_HEADROOM
    if broker_clients > broker_budget:
        raise RuntimeError(
            f"peak Redis client total {broker_clients} exceeds the safe connection budget "
            f"{broker_budget} (DATA_PLATFORM_BROKER_MAX_CLIENTS minus headroom); lower "
            "DATA_PLATFORM_*_WORKER_PROCESSES or raise DATA_PLATFORM_BROKER_MAX_CLIENTS "
            "after upgrading the Redis plan"
        )
    commands: list[tuple[str, ...]] = []
    for group, queues, _default in LOCAL_WORKER_GROUPS:
        for index in range(1, process_counts[group] + 1):
            commands.append(
                (
                    sys.executable,
                    "-m",
                    "data_platform.bootstrap",
                    "worker",
                    f"--queues={queues}",
                    "--concurrency=1",
                    f"--worker-name=local-{group}-{index}",
                )
            )
    return tuple(commands)


def _command_environment(command: tuple[str, ...], base: dict[str, str]) -> dict[str, str]:
    """Route Supabase runtime traffic through transaction pooling.

    Migration is executed before this function and keeps the session-pooler
    endpoint from ``.env``.  API, workers and scheduler share backend database
    connections through Supavisor instead of reserving one session per process.
    """

    environment = base.copy()
    host = environment.get("DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST", "").lower()
    port = environment.get("DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT", "")
    if host.endswith(".pooler.supabase.com") and port == SUPABASE_SESSION_POOLER_PORT:
        environment["DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT"] = SUPABASE_TRANSACTION_POOLER_PORT
        environment["DATA_PLATFORM_DATABASE_POOL_MODE"] = "transaction"
        if command and command[-1] == "api":
            environment.setdefault("DATA_PLATFORM_DATABASE_POOL_SIZE", API_TRANSACTION_POOL_SIZE)
            environment.setdefault(
                "DATA_PLATFORM_DATABASE_MAX_OVERFLOW", API_TRANSACTION_POOL_OVERFLOW
            )
    return environment


def _hydrate_launcher_database_environment(
    environment: dict[str, str], env_file: Path = ROOT / ".env"
) -> dict[str, str]:
    """Load only non-secret routing fields needed before child settings exist."""

    hydrated = environment.copy()
    if not env_file.is_file():
        return hydrated
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key in LAUNCHER_DATABASE_KEYS and key not in hydrated:
            hydrated[key] = value.strip().strip('"').strip("'")
    return hydrated


def commands() -> tuple[tuple[str, ...], ...]:
    npm = shutil.which("npm") or "npm"
    return (
        (sys.executable, "-m", "data_platform.bootstrap", "migrate"),
        (sys.executable, "-m", "data_platform.bootstrap", "api"),
        *worker_commands(),
        (sys.executable, "-m", "data_platform.bootstrap", "scheduler"),
        (npm, "run", "dev"),
    )


def _wait_ready(url: str, attempts: int = 120) -> None:
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=3) as response:  # noqa: S310 - local URL
                if response.status < 500:
                    return
        except urllib.error.HTTPError as error:
            # The API answers (e.g. 401 once sign-in is required): it is up.
            if error.code < 500:
                return
            time.sleep(0.5)
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.5)
    raise RuntimeError(f"management API did not become ready: {url}")


def _port_is_listening(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


def _require_free_management_ports() -> None:
    occupied = [port for port in MANAGEMENT_PORTS if _port_is_listening("127.0.0.1", port)]
    if occupied:
        rendered = ", ".join(str(port) for port in occupied)
        raise RuntimeError(
            f"Management ports {rendered} are already in use by a previous runtime. "
            "Stop the existing dev_management process with Ctrl+C, then start it again."
        )


def _run_migration(command: tuple[str, ...], environment: dict[str, str]) -> None:
    """Run migrations with visible progress and a bounded startup wait."""
    print("[startup 1/3] Applying database migrations...", flush=True)
    started = time.monotonic()
    subprocess.run(  # noqa: S603
        command,
        cwd=ROOT,
        check=True,
        timeout=MIGRATION_TIMEOUT_SECONDS,
        env=environment,
    )
    elapsed = time.monotonic() - started
    print(f"[startup 1/3] Migrations ready ({elapsed:.1f}s).", flush=True)


def _force_terminate_process_tree(process: subprocess.Popen[bytes]) -> None:
    """Last-resort Windows tree termination after graceful shutdown times out."""

    taskkill = shutil.which("taskkill")
    if taskkill is not None:
        subprocess.run(  # noqa: S603 - resolved Windows binary and numeric child PID
            (taskkill, "/PID", str(process.pid), "/T", "/F"),
            check=False,
            capture_output=True,
            timeout=10,
        )
        return
    process.kill()
    process.wait(timeout=5)


def _terminate_process_tree(process: subprocess.Popen[bytes], *, platform: str = os.name) -> None:
    if process.poll() is not None:
        return
    if platform == "nt":
        ctrl_break = getattr(signal, "CTRL_BREAK_EVENT", None)
        if ctrl_break is not None:
            try:
                # Workers are launched in independent process groups below.
                # CTRL_BREAK lets Celery restore unacked Redis deliveries before
                # the process exits; taskkill /F left them invisible for the
                # four-hour broker visibility timeout.
                process.send_signal(ctrl_break)
                process.wait(timeout=20)
                return
            except (OSError, subprocess.TimeoutExpired):
                pass
        _force_terminate_process_tree(process)
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


class ManagedProcess:
    """One supervised child with everything needed to relaunch it identically."""

    __slots__ = ("command", "creationflags", "cwd", "env", "label", "process", "restarts")

    def __init__(
        self,
        label: str,
        command: tuple[str, ...],
        cwd: Path,
        env: dict[str, str],
        creationflags: int,
        process: subprocess.Popen[bytes],
    ) -> None:
        self.label = label
        self.command = command
        self.cwd = cwd
        self.env = env
        self.creationflags = creationflags
        self.process = process
        self.restarts: list[float] = []


def _process_label(command: tuple[str, ...]) -> str:
    for part in command:
        if part.startswith("--worker-name="):
            return part.split("=", 1)[1]
    if command[-2:] == ("run", "dev"):
        return "frontend"
    return command[-1]


#: Child output lines held for a console that stopped reading. A Windows console in QuickEdit
#: "Select" mode (one mouse click) blocks every write; the console copy is then dropped instead,
#: so neither the log file nor the child (blocked on a full stdout pipe) ever waits for it.
CONSOLE_QUEUE_LINES = 2000
ENABLE_QUICK_EDIT_MODE = 0x0040
ENABLE_EXTENDED_FLAGS = 0x0080


class ConsoleSink:
    """Write child output to the console from one thread; a stalled console drops lines."""

    def __init__(
        self,
        stream: Callable[[], BinaryIO] = lambda: sys.stdout.buffer,
        capacity: int = CONSOLE_QUEUE_LINES,
    ) -> None:
        self._stream = stream
        self._queue: queue.Queue[bytes] = queue.Queue(maxsize=capacity)
        self._lock = threading.Lock()
        self._dropped = 0
        self._dropped_total = 0
        self._thread: threading.Thread | None = None

    @property
    def dropped(self) -> int:
        """Total lines skipped on the console since this sink started."""
        with self._lock:
            return self._dropped_total

    def write(self, line: bytes) -> None:
        """Never blocks: a full queue means the console is not reading, so the line is skipped."""
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._drain, name="launcher-console", daemon=True
                )
                self._thread.start()
        try:
            self._queue.put_nowait(line)
        except queue.Full:
            with self._lock:
                self._dropped += 1
                self._dropped_total += 1

    def _drain(self) -> None:
        while True:
            line = self._queue.get()
            with self._lock:
                dropped, self._dropped = self._dropped, 0
            stream = self._stream()
            if dropped:
                stream.write(
                    f"[launcher] console was paused: {dropped} lines not shown here "
                    f"(complete output is in {PROCESS_LOG_ROOT})\n".encode()
                )
            stream.write(line)
            stream.flush()


CONSOLE = ConsoleSink()


def disable_console_quick_edit() -> bool:
    """Turn off QuickEdit for this console (Windows), so a mouse click cannot pause it."""
    if os.name != "nt":
        return False
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined,unused-ignore]
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False  # not a console (redirected input, IDE task runner)
        if not mode.value & ENABLE_QUICK_EDIT_MODE:
            return False
        updated = (mode.value & ~ENABLE_QUICK_EDIT_MODE) | ENABLE_EXTENDED_FLAGS
        return bool(kernel32.SetConsoleMode(handle, updated))
    except (AttributeError, OSError):
        return False


def _pump_output(stream: object, log_path: Path, console: ConsoleSink | None = None) -> None:
    """Persist one child's output first, then offer it to the (non-blocking) console."""
    sink = console or CONSOLE
    with log_path.open("ab") as log:
        for line in iter(stream.readline, b""):  # type: ignore[attr-defined]
            log.write(line)
            log.flush()
            sink.write(line)


def _spawn(
    command: tuple[str, ...],
    cwd: Path,
    env: dict[str, str],
    creationflags: int,
    *,
    tee: bool = True,
) -> subprocess.Popen[bytes]:
    if not tee:
        return subprocess.Popen(  # noqa: S603 - commands are fixed by this launcher
            command, cwd=cwd, env=env, creationflags=creationflags
        )
    PROCESS_LOG_ROOT.mkdir(parents=True, exist_ok=True)
    log_path = PROCESS_LOG_ROOT / f"{_process_label(command)}.log"
    with log_path.open("ab") as log:
        log.write(f"\n===== started {datetime.now(UTC).isoformat()} =====\n".encode())
    process = subprocess.Popen(  # noqa: S603 - commands are fixed by this launcher
        command,
        cwd=cwd,
        env=env,
        creationflags=creationflags,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    stream = getattr(process, "stdout", None)
    if stream is not None:
        threading.Thread(target=_pump_output, args=(stream, log_path), daemon=True).start()
    return process


def _launch(
    command: tuple[str, ...],
    cwd: Path,
    env: dict[str, str],
    creationflags: int,
    *,
    tee: bool = True,
) -> ManagedProcess:
    process = _spawn(command, cwd, env, creationflags, tee=tee)
    return ManagedProcess(_process_label(command), command, cwd, env, creationflags, process)


def _supervise(
    managed: list[ManagedProcess],
    *,
    poll_seconds: float = SUPERVISOR_POLL_SECONDS,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    max_cycles: int | None = None,
) -> None:
    """Keep every child alive; restart unexpected exits within a crash budget."""

    cycles = 0
    while max_cycles is None or cycles < max_cycles:
        cycles += 1
        for item in managed:
            code = item.process.poll()
            if code is None:
                continue
            now = clock()
            item.restarts = [
                started
                for started in item.restarts
                if now - started < SUPERVISOR_RESTART_WINDOW_SECONDS
            ]
            if len(item.restarts) >= SUPERVISOR_MAX_RESTARTS_PER_WINDOW:
                raise RuntimeError(
                    f"{item.label} exited {len(item.restarts) + 1} times within "
                    f"{SUPERVISOR_RESTART_WINDOW_SECONDS:.0f}s (last exit code {code}); "
                    "stopping the runtime - see the log above for its error"
                )
            item.restarts.append(now)
            print(
                f"[supervisor] {item.label} exited with code {code}; restarting "
                f"({len(item.restarts)}/{SUPERVISOR_MAX_RESTARTS_PER_WINDOW} in "
                f"{SUPERVISOR_RESTART_WINDOW_SECONDS / 60:.0f} min)",
                file=sys.stderr,
                flush=True,
            )
            item.process = _spawn(
                item.command,
                item.cwd,
                item.env,
                item.creationflags,
                tee=item.label != "frontend",
            )
        sleep(poll_seconds)


def run(*, keep_quick_edit: bool = False) -> None:
    _require_free_management_ports()
    if not keep_quick_edit and disable_console_quick_edit():
        print(
            "[startup] QuickEdit is off for this window, so a mouse click no longer pauses the "
            "runtime (use --keep-quick-edit to keep it).",
            flush=True,
        )
    selected_commands = commands()
    environment = _hydrate_launcher_database_environment(os.environ.copy())
    git = shutil.which("git")
    revision = ""
    if git is not None:
        revision = subprocess.run(  # noqa: S603 - resolved git executable, fixed arguments
            (git, "rev-parse", "HEAD"),
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    if len(revision) != 40 or any(character not in "0123456789abcdef" for character in revision):
        revision = "0" * 40
    environment.setdefault("DATA_PLATFORM_SOURCE_REVISION", revision)
    environment.setdefault("DATA_PLATFORM_BUILT_AT", datetime.now(UTC).isoformat())
    environment.setdefault("DATA_PLATFORM_ENABLE_LAYER2_RUNTIME", "true")
    # Control Plane sign-in (internal accounts, see src/scripts/seed_management_accounts.py).
    environment.setdefault("DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE", "accounts")
    environment.setdefault("DATA_PLATFORM_LAYER2_CONTENT_ROOT", str(ROOT / ".runtime" / "layer2"))
    environment.setdefault("DATA_PLATFORM_BROKER_VISIBILITY_TIMEOUT_SECONDS", "14400")
    migration = selected_commands[0]
    api = selected_commands[1]
    frontend = selected_commands[-1]
    _run_migration(migration, environment)
    process_commands = (api, *selected_commands[2:-1], frontend)
    workers = len(process_commands) - 3
    print(
        f"[startup 2/3] Starting API, {workers} bounded queue workers, and scheduler...", flush=True
    )
    backend_commands = process_commands[:-1]
    frontend_command = process_commands[-1]
    process_group_flags = (
        getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    )
    print(
        f"[startup 2/3] Redis client budget: {broker_client_estimate(workers)} peak / "
        f"{broker_max_clients()} max",
        flush=True,
    )
    managed = [
        _launch(command, ROOT, _command_environment(command, environment), process_group_flags)
        for command in backend_commands
    ]
    try:
        print("[startup 3/3] Waiting for API before starting frontend...", flush=True)
        # Public in every identity mode (no session needed), unlike the other management routes.
        _wait_ready("http://127.0.0.1:8000/api/management/v1/auth/config")
        # Vite keeps its interactive console; only backend output is persisted.
        managed.append(
            _launch(frontend_command, FRONTEND, environment, process_group_flags, tee=False)
        )
        print("Management runtime ready: http://127.0.0.1:5173/layer2")
        _supervise(managed)
    except KeyboardInterrupt:
        pass
    finally:
        for item in reversed(managed):
            _terminate_process_tree(item.process)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print the five commands only")
    parser.add_argument(
        "--keep-quick-edit",
        action="store_true",
        help="Leave Windows console QuickEdit on (a click then pauses the console output)",
    )
    arguments = parser.parse_args(argv)
    if arguments.dry_run:
        for command in commands():
            print(" ".join(command))
        return 0
    try:
        run(keep_quick_edit=arguments.keep_quick_edit)
    except KeyboardInterrupt:
        print("Startup cancelled by user; child processes have been stopped.", file=sys.stderr)
        return 130
    except subprocess.TimeoutExpired as error:
        print(
            f"ERROR: Startup phase timed out after {error.timeout} seconds: {error.cmd}",
            file=sys.stderr,
        )
        return 2
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
