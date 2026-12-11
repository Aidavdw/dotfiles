#!/usr/bin/env python3
"""Before-and-after benchmarks for the bench-compare skill, see SKILL.md.

bench.py sync <repo> <ref|worktree> <dest> [--include <untracked file>]...
bench.py adopt <cache dir>
bench.py build <cache dir> [--cwd <subdir>] [--side before|after] -- <command>
bench.py smoke <spec.json>
bench.py check
bench.py run <spec.json>
"""

import argparse
import hashlib
import json
import math
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import NamedTuple

SKILL_DIR = Path(__file__).resolve().parent
SIDES = ("before", "after")


class RoundLimits(NamedTuple):
    minimum: int
    added_at_a_time: int
    maximum: int


# Building the input usually costs far more than a run, so each process times several runs.
RUNS_PER_PROCESS = 10
PRINTED_ROUND_LIMITS = RoundLimits(minimum=3, added_at_a_time=1, maximum=6)
# A wall-timed case gets a single run per process, so it needs more rounds.
WALL_ROUND_LIMITS = RoundLimits(minimum=5, added_at_a_time=5, maximum=50)
# A smaller change does not matter, so a confidence interval inside ±RELEVANT_CHANGE is conclusive.
RELEVANT_CHANGE = 0.05
# Exact, where the Cornish-Fisher expansion in `t_quantile_975` is too far off.
T_QUANTILE_975_FOR_FEW_DEGREES = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571}

MIN_SECONDS = 0.05
MAX_SECONDS = 0.3
TARGET_SECONDS = 0.12
MAX_CALIBRATION_STEPS = 10
# Calibration gives up once scaling up by `factor` makes a run less than `factor ** 0.2` times as slow,
# as a fixed cost then dominates.
# Growth well below linear but above this is fine:
# at a small scale, polars spreads the work over more threads as the input grows.
MIN_GROWTH_EXPONENT = 0.2
# A timed run, and usually a step to reach the right scale.
ESTIMATED_CALIBRATION_PROCESSES = 2

SMOKE_SCALE = 10_000

BUILD_LOG_TAIL_LINES = 30

MAX_LOAD = 2.0
MAX_CORE_BUSY = 0.5

# How long the case processes ran, and how much of that was timed runs, for the report.
PROCESS_SECONDS = {"total": 0.0, "timed": 0.0}


class BenchError(Exception):
    pass


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


# sync


def sync_source(repo: str, ref: str, dest: str) -> None:
    """Makes `dest` hold exactly the tree of `ref`, and prints the full commit hash.

    Only files whose contents changed get a new modification time,
    so an incremental cargo build in `dest` rebuilds exactly what changed.
    """
    commit = git_output(repo, "rev-parse", "--verify", f"{ref}^{{commit}}")
    archive = ["git", "-C", repo, "archive", commit]
    mirror_into(dest, archive, f"git archive {commit}")
    print(commit)


def sync_worktree(repo: str, dest: str, included: list[str]) -> None:
    """Makes `dest` hold the tracked files as they are in the working tree, plus `included`.

    Prints the `uncommitted` entry of the side in the spec,
    whose fingerprint `adopt` later looks for in new commits.
    """
    files = worktree_files(repo, included)
    archive = ["tar", "-c", "-C", repo, "--null", "--no-recursion", "-T", "-"]
    mirror_into(dest, archive, "tar of the working tree", stdin="\0".join(files))
    uncommitted = {
        "repo": os.path.realpath(repo),
        "base": git_output(repo, "rev-parse", "HEAD"),
        "fingerprint": fingerprint(worktree_blobs(repo, files)),
        "synced_at": int(time.time()),
    }
    print(json.dumps(uncommitted))


def mirror_into(
    dest: str, archive: list[str], description: str, stdin: str | None = None
) -> None:
    """Makes `dest` hold exactly the files in the tar that `archive` writes."""
    Path(dest).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as extracted:
        archiver = subprocess.Popen(
            archive, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=False
        )
        extractor = subprocess.Popen(
            ["tar", "-x", "-C", extracted], stdin=archiver.stdout
        )
        archiver.stdout.close()
        archiver.communicate(stdin.encode() if stdin is not None else None)
        if archiver.returncode != 0 or extractor.wait() != 0:
            raise BenchError(f"{description} failed")
        # Extracting into `dest` directly would date every file at the commit time,
        # which can be older than the last build, so cargo would skip changed files.
        # Without `-t`, rsync instead dates each file it copies now.
        subprocess.run(
            ["rsync", "-rlp", "--checksum", "--delete", f"{extracted}/", f"{dest}/"],
            check=True,
        )


def worktree_files(repo: str, included: list[str]) -> list[str]:
    """The tracked files that exist in the working tree, without submodules, plus `included`."""
    files = set()
    for entry in git_output(repo, "ls-files", "-z", "--stage").split("\0"):
        if not entry:
            continue
        info, path = entry.split("\t", 1)
        if info.split()[0] != "160000" and os.path.lexists(os.path.join(repo, path)):
            files.add(path)
    for path in included:
        if not os.path.isfile(os.path.join(repo, path)):
            raise BenchError(f"{path} is not a file in {repo}")
        files.add(os.path.relpath(os.path.join(repo, path), repo))
    return sorted(files)


def worktree_blobs(repo: str, files: list[str]) -> dict[str, str]:
    """The git blob hash of each file, as `git hash-object` gives it without filters."""
    blobs = {}
    for path in files:
        full = os.path.join(repo, path)
        if os.path.islink(full):
            content = os.readlink(full).encode()
        else:
            content = Path(full).read_bytes()
        header = f"blob {len(content)}\0".encode()
        blobs[path] = hashlib.sha1(header + content).hexdigest()
    return blobs


def commit_blobs(repo: str, commit: str) -> dict[str, str]:
    blobs = {}
    for entry in git_output(repo, "ls-tree", "-r", "-z", commit).split("\0"):
        if not entry:
            continue
        info, path = entry.split("\t", 1)
        _, kind, blob = info.split()
        if kind == "blob":
            blobs[path] = blob
    return blobs


def fingerprint(blobs: dict[str, str]) -> str:
    """A hash of the paths and contents of all files, which ignores file modes."""
    listing = "".join(f"{path}\0{blob}\n" for path, blob in sorted(blobs.items()))
    return hashlib.sha1(listing.encode()).hexdigest()


def git_output(repo: str, *args: str) -> str:
    result = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise BenchError(result.stderr.strip())
    return result.stdout.strip()


# adopt

UNCOMMITTED_DIR = "uncommitted"
# How long before its sync a commit with the benchmarked changes can have been made.
# Covers a clock that is slightly off, as the commit can only have been made after the sync.
SYNC_SLACK_SECONDS = 60


def adopt(cache_dir: str) -> None:
    """Moves every run in `<cache_dir>/uncommitted/` whose changes have since been committed
    up into `cache_dir`, with the commit in place of its `uncommitted` entry.

    A run is adopted only when a commit made after its sync holds exactly the files it benchmarked,
    so not when the code was edited again before it was committed.
    """
    pending_dir = Path(cache_dir) / UNCOMMITTED_DIR
    for spec_path in sorted(pending_dir.glob("*.json")):
        if spec_path.name.endswith(".results.json"):
            continue
        spec = json.loads(spec_path.read_text())
        uncommitted = spec["sides"]["after"].get("uncommitted")
        if uncommitted is None:
            continue
        commit = commit_with_fingerprint(uncommitted)
        if commit is None:
            print(f"pending: {spec_path.name}, no commit holds its changes yet")
            continue
        files = run_files(spec_path)
        stem = adopted_stem(files, Path(cache_dir), commit)
        for path in files:
            moved = Path(cache_dir) / path.name.replace(run_stem(spec_path), stem, 1)
            if path.name.endswith(".json"):
                path.write_text(
                    json.dumps(
                        with_commit(json.loads(path.read_text()), commit), indent=1
                    )
                )
            path.rename(moved)
            print(f"adopted: {path.name} → {moved}")
        if len(files) == 1:
            print(f"{spec_path.name} is for commit {commit}, and was never run")
        else:
            print(f"{spec_path.name} benchmarked commit {commit}")


def commit_with_fingerprint(uncommitted: dict) -> str | None:
    """The oldest commit after the sync whose files have the fingerprint of the benchmarked ones."""
    since = uncommitted["synced_at"] - SYNC_SLACK_SECONDS
    repo = uncommitted["repo"]
    commits = git_output(
        repo, "rev-list", "--all", "--reverse", f"--since={since}"
    ).split()
    for commit in commits:
        if fingerprint(commit_blobs(repo, commit)) == uncommitted["fingerprint"]:
            return commit
    return None


def run_files(spec_path: Path) -> list[Path]:
    """The spec, and the results and log of its run, if there are any."""
    stem = run_stem(spec_path)
    candidates = [f"{stem}.json", f"{stem}.results.json", f"{stem}.log"]
    return [
        spec_path.parent / name
        for name in candidates
        if (spec_path.parent / name).exists()
    ]


def run_stem(spec_path: Path) -> str:
    return spec_path.name.removesuffix(".json")


def adopted_stem(files: list[Path], cache_dir: Path, commit: str) -> str:
    """The stem of the run's files in `cache_dir`, with the commit in it if one of their names is taken."""
    stem = run_stem(files[0])
    if any((cache_dir / path.name).exists() for path in files):
        return f"{stem}-{commit[:10]}"
    return stem


def with_commit(document: dict, commit: str) -> dict:
    """Replaces the `uncommitted` entry of the after side by `commit`, in a spec or its results."""
    spec = document.get("spec", document)
    after = spec["sides"]["after"]
    after.pop("uncommitted")
    after["commit"] = commit
    return document


# build


def build(cache_dir: str, command: str, cwd: str, sides: list[str]) -> None:
    """Runs `command` for `sides` at the same time, each in its own `<side>/src/<cwd>`.

    Each side gets its own target dir, so each keeps its own incremental build,
    and its log in `<side>/build.log`.
    A side that fails does not stop the other. Fails if any side failed.
    """
    jobs = {}
    for side in sides:
        # Absolute, as the command runs in another directory.
        side_dir = Path(cache_dir).expanduser().resolve() / side
        workdir = side_dir / "src" / cwd
        if not workdir.is_dir():
            raise BenchError(f"{workdir} does not exist: sync the side first")
        for name in ("wheels", "site"):
            shutil.rmtree(side_dir / name, ignore_errors=True)
        (side_dir / "wheels").mkdir()
        env = {
            **os.environ,
            "SIDE_DIR": str(side_dir),
            "WHEELS": str(side_dir / "wheels"),
            "CARGO_TARGET_DIR": str(side_dir / "target"),
            # Fail at once, rather than hang, on a download the sandbox would block.
            "CARGO_NET_OFFLINE": "true",
        }
        # The child keeps its own copy of the file descriptor.
        with open(side_dir / "build.log", "w") as log_file:
            process = subprocess.Popen(
                ["bash", "-eo", "pipefail", "-c", command],
                cwd=workdir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
            )
        fresh = not (side_dir / "target").exists()
        jobs[side] = (process, side_dir, time.monotonic(), fresh)
        log(f"building {side}, log in {side_dir / 'build.log'}")

    failed = []
    for side, (process, side_dir, started, fresh) in jobs.items():
        code = process.wait()
        seconds = time.monotonic() - started
        lines = (side_dir / "build.log").read_text(errors="replace").splitlines()
        if code == 0:
            wheels = sorted((side_dir / "wheels").glob("*.whl"))
            for wheel in wheels:
                with zipfile.ZipFile(wheel) as archive:
                    archive.extractall(side_dir / "site")
            compiled = sum(line.lstrip().startswith("Compiling ") for line in lines)
            print(
                f"ok: {side} in {format_rough_duration(seconds)},"
                f" {compiled} crate(s) compiled{' into a new target dir' if fresh else ''},"
                f" {len(wheels)} wheel(s) unpacked into {side_dir / 'site'}",
                flush=True,
            )
            if not wheels:
                print(
                    f"WARNING: no wheel in {side_dir / 'wheels'}:"
                    " if the project builds wheels, its command must write them to $WHEELS",
                    flush=True,
                )
        else:
            failed.append(side)
            tail = "\n".join(lines[-BUILD_LOG_TAIL_LINES:])
            print(
                f"FAILED: {side} exited with {code} after {format_rough_duration(seconds)},"
                f" last lines of {side_dir / 'build.log'}:\n{tail}",
                flush=True,
            )
    if failed:
        raise BenchError(
            f"the build of {' and '.join(failed)} failed: fix it, then rerun with --side"
        )


# smoke


def smoke(spec_path: str) -> None:
    """Runs every case once per side at a small scale, and estimates how long `run` will take."""
    spec = load_spec(spec_path)
    low = high = 0.0
    warnings = []
    for case in spec["cases"]:
        smoked = {side: smoke_case(spec, case, side) for side in SIDES}
        overhead = max(overhead for overhead, _ in smoked.values())
        if warning := starting_scale_warning(case, smoked["before"][1]):
            warnings.append(warning)
        warning = no_input_cache_warning(spec, case)
        if warning and warning not in warnings:
            warnings.append(warning)
        if case_timing(case) == "wall":
            log(f"ok: {case['name']} (wall-timed), {overhead:.2g} s per process")
        else:
            log(
                f"ok: {case['name']} ({case['engine']}, scale {smoke_scale(case)}),"
                f" {overhead:.2g} s per process besides the timed runs"
            )
        case_low, case_high = estimated_case_seconds(case, overhead)
        low += case_low
        high += case_high
    print(
        f"Estimated duration: {format_rough_duration(low)} to {format_rough_duration(high)}"
    )
    for warning in warnings:
        print(f"WARNING: {warning}")


def smoke_case(spec: dict, case: dict, side: str) -> tuple[float, float]:
    """Runs `case` once at a small scale.
    Returns the process's time outside the timed run, and the time of the run itself.

    For a wall-timed case, both are the whole process.
    """
    start = time.perf_counter()
    printed = run_once(spec, case, side, smoke_scale(case), runs=1)
    seconds = time.perf_counter() - start
    if case_timing(case) == "wall":
        return seconds, seconds
    [run_seconds] = printed
    return seconds - run_seconds, run_seconds


def smoke_scale(case: dict) -> int | None:
    scale = case.get("scale")
    return None if scale is None else min(scale, SMOKE_SCALE)


def starting_scale_warning(case: dict, smoke_seconds: float) -> str | None:
    """Warns when even the most a run at the starting scale can take is below `MIN_SECONDS`.

    That most is the smoke run scaled up linearly,
    as the time grows no faster than the scale at a small scale.
    """
    scale = case.get("scale")
    if scale is None:
        return None
    at_most = smoke_seconds * scale / smoke_scale(case)
    if at_most >= MIN_SECONDS:
        return None
    suggested = round(scale * TARGET_SECONDS / max(at_most, 1e-9))
    return (
        f"{case['name']} ({case.get('engine', 'wall-timed')}):"
        f" the starting scale {scale:,} looks too small."
        f" At {smoke_scale(case):,}, one run took {smoke_seconds:.2g} s,"
        f" so at {scale:,} it takes at most about {at_most:.2g} s,"
        f" below the {MIN_SECONDS} s that calibration aims for."
        f" Start at {suggested:,} or more."
    )


def no_input_cache_warning(spec: dict, case: dict) -> str | None:
    """Warns when a case with a scale left no cached input, so it has no `build_input`."""
    scale = smoke_scale(case)
    if case_timing(case) == "wall" or scale is None:
        return None
    if input_path(spec, case, scale).exists():
        return None
    return (
        f"{case['name']}: has no build_input, so it builds its input in every process,"
        " and the estimate is too low. Move building the input into build_input."
    )


def estimated_case_seconds(case: dict, overhead: float) -> tuple[float, float]:
    """How long `bench_case` takes with the fewest and the most rounds.

    Assumes every calibrated run takes `TARGET_SECONDS`,
    and that building the input costs as much as at the smoke scale.
    """
    calibrated = case.get("scale") is not None
    if case_timing(case) == "wall":
        limits = WALL_ROUND_LIMITS
        # Calibration scales the whole process to about `TARGET_SECONDS`.
        single_run_process = round_process = (
            max(overhead, TARGET_SECONDS) if calibrated else overhead
        )
    else:
        limits = PRINTED_ROUND_LIMITS
        # Each process also runs the query once untimed.
        single_run_process = overhead + 2 * TARGET_SECONDS
        round_process = overhead + (1 + RUNS_PER_PROCESS) * TARGET_SECONDS

    calibration = ESTIMATED_CALIBRATION_PROCESSES if calibrated else 0
    before_rounds = calibration * single_run_process
    low, high = (
        before_rounds + rounds * len(SIDES) * round_process
        for rounds in (limits.minimum, limits.maximum)
    )
    return low, high


def format_rough_duration(seconds: float) -> str:
    if seconds < 90:
        return f"{seconds:.0f} s"
    return f"{seconds / 60:.0f} min"


# check


def read_text(path: Path) -> str | None:
    try:
        return path.read_text().strip()
    except OSError:
        return None


def power_state() -> str:
    supplies = Path("/sys/class/power_supply").glob("*")
    mains = [supply for supply in supplies if read_text(supply / "type") == "Mains"]
    if not mains:
        return "unknown"
    if any(read_text(supply / "online") == "1" for supply in mains):
        return "plugged in"
    return "on battery"


def busiest_core_fraction(interval: float = 1.0) -> float:
    """Measures how busy the busiest core is over `interval` seconds.

    The sandbox hides other processes,
    so this stands in for spotting one process that keeps a core busy.
    """
    before = core_ticks()
    time.sleep(interval)
    after = core_ticks()
    fractions = [0.0]
    for core, (total, idle) in after.items():
        total_delta = total - before[core][0]
        idle_delta = idle - before[core][1]
        if total_delta > 0:
            fractions.append(1 - idle_delta / total_delta)
    return max(fractions)


def core_ticks() -> dict[str, tuple[int, int]]:
    """The total and idle ticks per core, from `/proc/stat`."""
    ticks = {}
    for line in Path("/proc/stat").read_text().splitlines():
        name, *fields = line.split()
        if name.startswith("cpu") and name != "cpu":
            # user, nice, system, idle, iowait, irq, softirq and steal. Guest time is already in user.
            counts = [int(field) for field in fields[:8]]
            ticks[name] = (sum(counts), counts[3] + counts[4])
    return ticks


def system_state() -> dict:
    governor = read_text(Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"))
    return {
        "power": power_state(),
        "governor": governor or "unknown",
        "load": os.getloadavg()[0],
        "busiest_core": busiest_core_fraction(),
    }


def system_warnings(state: dict) -> list[str]:
    warnings = []
    if state["power"] == "on battery":
        warnings.append("The laptop is on battery power. Plug it in.")
    if state["load"] > MAX_LOAD:
        warning = f"The 1-minute load average is {state['load']:.2f}, above {MAX_LOAD}."
        if state["busiest_core"] <= MAX_CORE_BUSY:
            warning += (
                " No core is busy now, so it is probably work that just ended,"
                " such as a build or smoke test: check again in a minute."
            )
        warnings.append(warning)
    if state["busiest_core"] > MAX_CORE_BUSY:
        warnings.append(
            f"A core was {state['busiest_core']:.0%} busy over 1 s, so something else is running."
        )
    return warnings


def check() -> None:
    state = system_state()
    print(f"power: {state['power']}")
    print(f"governor: {state['governor']}")
    print(f"load (1 min): {state['load']:.2f}")
    print(f"busiest core: {state['busiest_core']:.0%}")
    for warning in system_warnings(state):
        print(f"WARNING: {warning}")


# run


def run(spec_path: str) -> None:
    spec = load_spec(spec_path)
    seed = spec.get("seed", random.randrange(2**32))
    rng = random.Random(seed)

    state = system_state()
    warnings = system_warnings(state)
    for warning in warnings:
        log(f"WARNING: {warning}")

    cases = spec["cases"]
    started = time.monotonic()
    # The first process after a build pays for cold caches, whichever case it runs.
    for side in SIDES:
        run_once(spec, cases[0], side, smoke_scale(cases[0]), runs=1)
    results = []
    for case in cases:
        results.append(bench_case(spec, case, rng))
        if progress := progress_line(
            len(results), len(cases), time.monotonic() - started
        ):
            print(progress, flush=True)
    elapsed = time.monotonic() - started
    # A failed run keeps its inputs, so that its rerun can use them.
    shutil.rmtree(spec["inputs"], ignore_errors=True)
    results_path = Path(spec_path).with_suffix(".results.json")
    results_path.write_text(
        json.dumps(
            {
                "spec": spec,
                "seed": seed,
                "state": state,
                "elapsed": elapsed,
                "process_seconds": PROCESS_SECONDS,
                "results": results,
            },
            indent=1,
        )
    )
    print(report(spec, seed, state, warnings, results, results_path, elapsed))


def progress_line(done: int, total: int, elapsed: float) -> str | None:
    """A line for the highest quarter that finishing case `done` passes, if it passes one.

    The time left assumes the remaining cases take as long as the finished ones did on average.
    The last case gets no line, as the report follows straight away.
    """
    if done == total:
        return None
    passed = [
        quarter
        for quarter in (25, 50, 75)
        if (done - 1) * 100 < quarter * total <= done * 100
    ]
    if not passed:
        return None
    left = elapsed / done * (total - done)
    return (
        f"PROGRESS {passed[-1]}%: {done} of {total} cases done after {format_rough_duration(elapsed)},"
        f" about {format_rough_duration(left)} left"
    )


def load_spec(spec_path: str) -> dict:
    spec = json.loads(Path(spec_path).read_text())
    validate_spec(spec)
    spec.setdefault("inputs", str(Path(spec_path).parent / "inputs"))
    return spec


def input_path(spec: dict, case: dict, scale: int) -> Path:
    """Where `bench_harness` keeps the input of `case` at `scale`.

    Both sides and both engines share it, as the input only depends on the command line.
    """
    key = json.dumps([case["argv"], case.get("env", {})], sort_keys=True)
    digest = hashlib.sha1(key.encode()).hexdigest()[:12]
    return Path(spec["inputs"]) / f"{digest}-{scale}.arrow"


def remove_inputs(spec: dict, case: dict, scales: set[int]) -> None:
    for scale in scales:
        input_path(spec, case, scale).unlink(missing_ok=True)


def validate_spec(spec: dict) -> None:
    for side in SIDES:
        side_spec = spec.get("sides", {}).get(side, {})
        if "commit" not in side_spec and (
            side == "before" or "uncommitted" not in side_spec
        ):
            raise BenchError(f"the spec needs sides.{side}.commit")
    for case in spec.get("cases") or []:
        if "name" not in case or "argv" not in case:
            raise BenchError(f"every case needs a name and argv: {case}")
        if case_timing(case) == "printed" and "engine" not in case:
            raise BenchError(f"{case['name']}: printed timing needs an engine")
    if not spec.get("cases"):
        raise BenchError("the spec has no cases")


def case_timing(case: dict) -> str:
    return case.get("timing") or ("printed" if "engine" in case else "wall")


def bench_case(spec: dict, case: dict, rng: random.Random) -> dict:
    """Times `case` on both sides in randomised blocks, until the change is conclusive.

    Each block runs both sides once, in random order, so slow drift hits both sides alike.
    """
    log(f"== {case_label(case)}")
    scale = calibrate_scale(spec, case)
    wall_timed = case_timing(case) == "wall"
    runs = 1 if wall_timed else RUNS_PER_PROCESS
    limits = WALL_ROUND_LIMITS if wall_timed else PRINTED_ROUND_LIMITS
    # The times of each process, per side.
    times = {side: [] for side in SIDES}

    def run_rounds(count: int) -> None:
        for _ in range(count):
            for side in rng.sample(SIDES, 2):
                times[side].append(run_once(spec, case, side, scale, runs))
        log(
            f"   {len(times['before'])} rounds of {runs} runs,"
            f" 95% CI of the change {format_interval(change_interval(times))}"
        )

    run_rounds(limits.minimum)
    while (
        not is_conclusive(change_interval(times))
        and len(times["before"]) < limits.maximum
    ):
        run_rounds(min(limits.added_at_a_time, limits.maximum - len(times["before"])))

    return {
        "name": case["name"],
        "engine": case.get("engine"),
        "scale": scale,
        "times": times,
    }


def calibrate_scale(spec: dict, case: dict) -> int | None:
    """Finds a scale at which one run on the before side takes `MIN_SECONDS` to `MAX_SECONDS`.

    Returns `None` for a case without a scale, which then runs as it is.
    Only the input of the scale it finds is kept.
    """
    scale = case.get("scale")
    if scale is None:
        return None
    tried = set()
    try:
        found = calibrate_scale_internal(spec, case, scale, tried)
    except BenchError:
        remove_inputs(spec, case, tried)
        raise
    remove_inputs(spec, case, tried - {found})
    return found


def calibrate_scale_internal(
    spec: dict, case: dict, scale: int, tried: set[int]
) -> int:
    tried.add(scale)
    [seconds] = run_once(spec, case, "before", scale, runs=1)
    for _ in range(MAX_CALIBRATION_STEPS):
        if MIN_SECONDS <= seconds <= MAX_SECONDS:
            log(f"   scale {scale:,}: {seconds:.3g} s")
            return scale
        factor = min(max(TARGET_SECONDS / seconds, 0.1), 10.0)
        new_scale = max(1, round(scale * factor))
        if new_scale == scale:
            break
        tried.add(new_scale)
        [new_seconds] = run_once(spec, case, "before", new_scale, runs=1)
        log(f"   calibrating: scale {new_scale:,} took {new_seconds:.3g} s")
        # Stops before scaling up without end when a fixed cost dominates.
        if factor >= 3 and new_seconds < seconds * factor**MIN_GROWTH_EXPONENT:
            raise BenchError(
                f"{case['name']}: the time barely grows with the scale"
                f" ({scale:,} took {seconds:.3g} s, {new_scale:,} took {new_seconds:.3g} s)"
            )
        scale, seconds = new_scale, new_seconds
    raise BenchError(
        f"{case['name']}: no scale takes {MIN_SECONDS}-{MAX_SECONDS} s"
        f" (scale {scale:,} took {seconds:.3g} s)"
    )


def run_once(
    spec: dict, case: dict, side: str, scale: int | None, runs: int
) -> list[float]:
    """Times `runs` runs of `case` in one process, or the whole process if it is wall-timed."""
    side_spec = spec["sides"][side]
    variables = {**side_spec.get("vars", {})}
    if scale is not None:
        variables["scale"] = str(scale)
    argv = [substitute(arg, variables) for arg in case["argv"]]

    env = {**os.environ, **side_spec.get("env", {}), **case.get("env", {})}
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, [env.get("PYTHONPATH"), str(SKILL_DIR)])
    )
    if scale is not None:
        env["BENCH_SCALE"] = str(scale)
        env["BENCH_INPUT_PATH"] = str(input_path(spec, case, scale))
    env["BENCH_RUNS"] = str(runs)
    if engine := case.get("engine"):
        env["BENCH_ENGINE"] = engine
    if case.get("engine") == "streaming":
        env["POLARS_LOG_METRICS"] = "1"
    modules = side_spec.get("modules", {})
    env["BENCH_CHECK_MODULES"] = ",".join(modules)

    cpus = bench_cpus()
    start = time.perf_counter()
    result = subprocess.run(
        argv,
        env=env,
        capture_output=True,
        text=True,
        preexec_fn=(lambda: os.sched_setaffinity(0, cpus)) if cpus else None,
    )
    wall_seconds = time.perf_counter() - start
    if result.returncode != 0:
        raise BenchError(
            f"{case['name']} ({side}) exited with {result.returncode}:\n{result.stderr[-4000:]}"
        )
    PROCESS_SECONDS["total"] += wall_seconds
    if case_timing(case) == "wall":
        PROCESS_SECONDS["timed"] += wall_seconds
        return [wall_seconds]

    check_loaded_modules(result.stdout, modules, f"{case['name']} ({side})")
    printed = [
        line for line in result.stdout.splitlines() if line.startswith("BENCH_SECONDS=")
    ]
    if len(printed) != runs:
        raise BenchError(
            f"{case['name']} ({side}) printed {len(printed)} BENCH_SECONDS lines, not {runs}"
        )
    seconds = [float(line.removeprefix("BENCH_SECONDS=")) for line in printed]
    PROCESS_SECONDS["timed"] += sum(seconds)
    return seconds


def bench_cpus() -> set[int] | None:
    """The P-cores, to keep cases off the slower E-cores; None if the CPU is not hybrid."""
    listed = read_text(Path("/sys/devices/cpu_core/cpus"))
    if not listed:
        return None
    cpus = set()
    for part in listed.split(","):
        first, _, last = part.partition("-")
        cpus.update(range(int(first), int(last or first) + 1))
    return cpus


def substitute(arg: str, variables: dict[str, str]) -> str:
    for name, value in variables.items():
        arg = arg.replace(f"{{{name}}}", value)
    return arg


def check_loaded_modules(
    stdout: str, expected_prefixes: dict[str, str], label: str
) -> None:
    """Fails unless every module was loaded from below the directory its side expects."""
    loaded = {}
    for line in stdout.splitlines():
        if line.startswith("BENCH_MODULE "):
            _, name, path = line.split(" ", 2)
            loaded[name] = path
    for name, prefix in expected_prefixes.items():
        path = loaded.get(name)
        if path is None:
            raise BenchError(
                f"{label}: the harness did not report where {name} came from"
            )
        if not path.startswith(os.path.realpath(prefix) + os.sep):
            raise BenchError(
                f"{label}: {name} was loaded from {path}, not from below {prefix}"
            )


def change_interval(times: dict[str, list[list[float]]]) -> tuple[float, float]:
    """The 95% confidence interval of the relative change from before to after.

    It comes from the ratio of after to before within each round,
    so drift that slows down a whole round cancels out.
    Each side contributes the median of its process's runs,
    as runs within one process are not independent samples.
    """
    log_ratios = [
        math.log(statistics.median(after) / statistics.median(before))
        for before, after in zip(times["before"], times["after"])
    ]
    mean = statistics.fmean(log_ratios)
    standard_error = statistics.stdev(log_ratios) / math.sqrt(len(log_ratios))
    margin = t_quantile_975(len(log_ratios) - 1) * standard_error
    return math.expm1(mean - margin), math.expm1(mean + margin)


def t_quantile_975(degrees_of_freedom: int) -> float:
    """The 97.5% quantile of Student's t-distribution.

    From 6 degrees of freedom on, the Cornish-Fisher expansion used here
    is within 0.1% of the exact value.
    """
    if degrees_of_freedom in T_QUANTILE_975_FOR_FEW_DEGREES:
        return T_QUANTILE_975_FOR_FEW_DEGREES[degrees_of_freedom]
    z = statistics.NormalDist().inv_cdf(0.975)
    df = degrees_of_freedom
    return (
        z
        + (z**3 + z) / (4 * df)
        + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)
        + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * df**3)
    )


def is_conclusive(interval: tuple[float, float]) -> bool:
    """Whether the interval shows either no relevant change, or a clear one."""
    low, high = interval
    return -RELEVANT_CHANGE < low and high < RELEVANT_CHANGE or low > 0 or high < 0


def format_interval(interval: tuple[float, float]) -> str:
    low, high = interval
    return f"[{low:+.1%}, {high:+.1%}]"


# report


def report(
    spec: dict,
    seed: int,
    state: dict,
    warnings: list[str],
    results: list[dict],
    results_path: Path,
    elapsed: float,
) -> str:
    lines = [
        f"before {side_label(spec['sides']['before'])} → after {side_label(spec['sides']['after'])}"
        f" · profile `{spec.get('profile', 'unknown')}`"
        f" · power: {state['power']} · governor: {state['governor']}"
        f" · load: {state['load']:.2f} · seed {seed}",
        "",
        "| Case | Engine | Before | After | Change | 95% CI | n |",
        "|---|---|---|---|---|---|---|",
    ]
    inconclusive = []
    for result in results:
        processes = result["times"]["before"]
        rounds = f"{len(processes)}×{len(processes[0])}"
        times_before = [run for process in processes for run in process]
        times_after = [run for process in result["times"]["after"] for run in process]
        median_before = statistics.median(times_before)
        median_after = statistics.median(times_after)
        stdev_before = statistics.stdev(times_before)
        stdev_after = statistics.stdev(times_after)
        interval = change_interval(result["times"])

        if interval[0] <= 0 <= interval[1]:
            change = "~"
        else:
            change = f"{(median_after - median_before) / median_before:+.1%}"
        label = case_label(result)
        if not is_conclusive(interval):
            inconclusive.append(f"{label} after {len(processes)} rounds")
            label = f"⚠ {label}"
        lines.append(
            f"| {label} | {result['engine'] or '-'}"
            f" | {format_duration(median_before, stdev_before)}"
            f" | {format_duration(median_after, stdev_after)}"
            f" | {change} | {format_interval(interval)} | {rounds} |"
        )

    lines.append("")
    if inconclusive:
        lines.append(
            "⚠ Still inconclusive at the maximum number of rounds"
            f" (the 95% CI neither lies inside ±{RELEVANT_CHANGE:.0%} nor excludes 0):"
            f" {'; '.join(inconclusive)}."
        )
    for warning in warnings:
        lines.append(f"Warning at the start: {warning}")
    timed_share = PROCESS_SECONDS["timed"] / max(PROCESS_SECONDS["total"], 1e-9)
    lines.append(
        f"Took {format_rough_duration(elapsed)}."
        f" The timed runs were {timed_share:.0%} of the time the case processes ran."
    )
    lines.append(f"Raw times: `{results_path}`")
    return "\n".join(lines)


def side_label(side_spec: dict) -> str:
    if "commit" in side_spec:
        return f"`{side_spec['commit'][:10]}`"
    return f"uncommitted changes on `{side_spec['uncommitted']['base'][:10]}`"


def case_label(case: dict) -> str:
    if case.get("scale") is None:
        return case["name"]
    return f"{case['name']} (scale {case['scale']:,})"


def format_duration(median: float, stdev: float) -> str:
    for unit, size in (("s", 1.0), ("ms", 1e-3), ("µs", 1e-6), ("ns", 1e-9)):
        if median >= size:
            break
    return f"{format_significant(median / size)} {unit} ± {format_significant(stdev / size)}"


def format_significant(value: float) -> str:
    if value >= 100:
        return f"{value:.0f}"
    if value >= 10:
        return f"{value:.1f}"
    return f"{value:.2f}"


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    sync_parser = commands.add_parser(
        "sync", help="copy the tree at a ref into a directory"
    )
    sync_parser.add_argument("repo")
    sync_parser.add_argument(
        "ref",
        help="a commit, or `worktree` for the working tree with its uncommitted changes",
    )
    sync_parser.add_argument("dest")
    sync_parser.add_argument(
        "--include",
        action="append",
        default=[],
        help="an untracked file to copy along with the working tree",
    )
    adopt_parser = commands.add_parser(
        "adopt", help="move runs of uncommitted changes that have since been committed"
    )
    adopt_parser.add_argument("cache_dir")
    build_parser = commands.add_parser(
        "build", help="build both sides at the same time, each with its own target dir"
    )
    build_parser.add_argument("cache_dir")
    build_parser.add_argument(
        "--cwd", default=".", help="the directory below <side>/src to build in"
    )
    build_parser.add_argument(
        "--side", choices=SIDES, help="build only this side, such as after a failure"
    )
    build_parser.add_argument(
        "build_command",
        help="run with bash in each side, with SIDE_DIR, WHEELS and CARGO_TARGET_DIR set",
    )
    smoke_parser = commands.add_parser(
        "smoke", help="run every case once at a small scale, and estimate the duration"
    )
    smoke_parser.add_argument("spec")
    commands.add_parser("check", help="report power, CPU governor and load")
    run_parser = commands.add_parser("run", help="run the benchmarks in a spec")
    run_parser.add_argument("spec")
    args = parser.parse_args()

    try:
        if args.command == "sync" and args.ref == "worktree":
            sync_worktree(args.repo, args.dest, args.include)
        elif args.command == "sync":
            if args.include:
                raise BenchError("--include only goes with the working tree")
            sync_source(args.repo, args.ref, args.dest)
        elif args.command == "adopt":
            adopt(args.cache_dir)
        elif args.command == "build":
            sides = [args.side] if args.side else list(SIDES)
            build(args.cache_dir, args.build_command, args.cwd, sides)
        elif args.command == "smoke":
            smoke(args.spec)
        elif args.command == "check":
            check()
        else:
            run(args.spec)
    except BenchError as error:
        log(f"error: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
