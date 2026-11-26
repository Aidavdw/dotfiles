"""Timing harness for bench-compare case scripts.

A case script builds its query untimed and hands it to `run_case`,
which prints the execution times for `bench.py` to collect.
"""

import importlib
import os
import re
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

_METRICS_LINE = re.compile(r"Streaming query took ([\d.]+)(ns|µs|us|ms|s)\b")
_UNIT_SECONDS = {"ns": 1e-9, "µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0}


def run_case(
    build_query: Callable[[Any], Any],
    build_input: Callable[[int], Any] | None = None,
) -> None:
    """Times `BENCH_RUNS` executions of the LazyFrame that `build_query` returns.

    `build_query` takes the scale, unless the case also gives `build_input`.
    It then takes the pyarrow table that `build_input(scale)` returns,
    which is built once per case and scale, and loaded from `BENCH_INPUT_PATH` after that.
    Building the input and the query is not timed, and happens once for all runs.
    The query runs once untimed first, to start the thread pool and any lazy initialisation.
    """
    engine = os.environ["BENCH_ENGINE"]
    scale = int(os.environ.get("BENCH_SCALE", "1"))
    runs = int(os.environ.get("BENCH_RUNS", "1"))
    if build_input is None:
        lf = build_query(scale)
    else:
        lf = build_query(cached_input(build_input, scale))
    print_loaded_modules()

    lf.collect(engine=engine)
    for _ in range(runs):
        if engine == "streaming":
            seconds = time_streaming_execution(lambda: lf.collect(engine="streaming"))
        else:
            start = time.perf_counter()
            lf.collect(engine=engine)
            seconds = time.perf_counter() - start
        print(f"BENCH_SECONDS={seconds!r}", flush=True)


def cached_input(build_input: Callable[[int], Any], scale: int) -> Any:
    """The table `build_input(scale)` returns, memory-mapped from `BENCH_INPUT_PATH`.

    The first process to need it builds and writes it.
    It reads it back too, so that every process times its query on a memory-mapped table.
    """
    import pyarrow as pa

    path = os.environ.get("BENCH_INPUT_PATH")
    if path is None:
        return build_input(scale)
    path = Path(path)
    if not path.exists():
        table = build_input(scale)
        if not isinstance(table, pa.Table):
            raise TypeError(
                f"build_input has to return a pyarrow Table, got {type(table)}"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        # A process that dies while writing leaves no file that looks complete.
        partial = path.with_suffix(".partial")
        with pa.OSFile(str(partial), "wb") as sink:
            with pa.ipc.new_file(sink, table.schema) as writer:
                writer.write_table(table)
        partial.rename(path)
    return pa.ipc.open_file(pa.memory_map(str(path))).read_all()


def print_loaded_modules() -> None:
    for name in filter(None, os.environ.get("BENCH_CHECK_MODULES", "").split(",")):
        module = importlib.import_module(name)
        print(f"BENCH_MODULE {name} {os.path.realpath(module.__file__)}", flush=True)


def time_streaming_execution(collect: Callable[[], Any]) -> float:
    """Runs `collect` and returns the execution time that polars logs for it.

    This excludes planning, unlike timing the call itself.
    Needs `POLARS_LOG_METRICS=1`.
    """
    if os.environ.get("POLARS_LOG_METRICS") != "1":
        raise RuntimeError("streaming timing needs POLARS_LOG_METRICS=1")

    # Polars logs from Rust straight to fd 2, so redirecting `sys.stderr` would not catch it.
    sys.stderr.flush()
    with tempfile.TemporaryFile(mode="w+b") as captured:
        saved_stderr = os.dup(2)
        os.dup2(captured.fileno(), 2)
        try:
            collect()
        finally:
            os.dup2(saved_stderr, 2)
            os.close(saved_stderr)
        captured.seek(0)
        log = captured.read().decode("utf-8", "replace")
    sys.stderr.write(log)

    # A nested query logs its own line before the outer query does.
    matches = _METRICS_LINE.findall(log)
    if not matches:
        raise RuntimeError("polars logged no 'Streaming query took' line")
    value, unit = matches[-1]
    return float(value) * _UNIT_SECONDS[unit]
