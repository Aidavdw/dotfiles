---
name: bench-compare
description: "Benchmark a change before and after: release builds of both sides, randomised interleaved runs, and a report of the medians ± standard deviation and the change between them. Use whenever performance numbers comparing two commits, or a commit and uncommitted changes, are needed."
disable-model-invocation: true
---

Compare the performance of two commits,
or of a commit and the uncommitted changes in the working tree.
Build both in release mode, prepare the benchmark cases, and stop at the ready banner.
Only after the user says yes, run `bench.py`, which does all timing and statistics, and report its numbers.

`bench.py` and `bench_harness.py` live next to this file, in `~/.agents/skills/bench-compare/`.
Run `bench.py` with `python3`.

## Guardrails

- Every number comes from a release build of both sides. Never build or time a dev build.
- Never start timing before the user has said yes to the ready banner.
  Other projects may be running benchmarks on this machine.
  That yes still holds when you rerun after a fix that leaves the benchmark unchanged (see step 8).
- Every number you report comes from `bench.py run`.
  Never report times from smoke tests, calibration, or anything you timed yourself.
  Never recompute, round differently, or reorder its table.
- While `bench.py run` is going, run nothing else that uses CPU: no builds, tests or searches.

## Sandbox

Everything here runs inside the sandbox.
The sandbox kills whatever a bash call leaves running when it returns, so never start anything with `&` or `nohup`:
run it in the foreground, or with `bash_background` (see step 8).
`~/.cache/bench-compare` is writable, `.git` is not, so the sources come from `git archive`, never from a worktree.
Builds must work offline (`bench.py build` sets `CARGO_NET_OFFLINE=true` for you).
If cargo or maturin needs to download something, stop and ask before running that step unsandboxed.

## Layout

Everything for a repo lives in `~/.cache/bench-compare/<repo>/`, where `<repo>` is the repo directory's name.
Nothing in it is ever deleted, apart from `inputs/`: the user cleans it up manually.

```text
<repo>/
  before/        src/ (the sources), target/ (its CARGO_TARGET_DIR), wheels/, site/ (unpacked wheels), bin/
  after/         the same for the after side
  cases/         one script per case
  inputs/        the cached input of each case, removed by a run that succeeds
  spec.json      what bench.py runs
  uncommitted/   the spec, results and log of each run of uncommitted changes, until they are committed
```

Each side has its own target dir, so each keeps its own incremental build.
Never share one between the sides: cargo keys workspace crates by their path relative to the workspace root,
which is the same on both sides, and decides freshness by modification time,
so the second side can come out "fresh" with the first side's artefacts.

## Steps

1. **Settle the two sides.**
   First run `python3 bench.py adopt ~/.cache/bench-compare/<repo>`, which files away earlier runs of uncommitted changes
   that have since been committed (see step 10).
   If it says a spec was never run, or `~/.cache/bench-compare/<repo>/` already has a spec for the same two sides,
   reuse that spec once you have checked that its cases still fit the diff, instead of writing a new one.

   The argument is one of:

   - `<commit>`: before is `<commit>^`, after is `<commit>`;
   - `<branch>`: before is `git merge-base master <branch>` (or `main`, whichever exists), after is the branch tip;
   - `<a>..<b>`: before is `<a>`, after is `<b>`;
   - `worktree`: before is `HEAD`, after is the working tree, uncommitted changes included;
   - `<a>..worktree`: before is `<a>`, after is the working tree;
   - nothing: as `<branch>`, for the current branch.

   A request in words maps onto these: "the last commit against the one before" is `HEAD`.

   If the argument could mean several of these (e.g. a branch name that is also a hash prefix), ask.
   If `git status --porcelain --untracked-files=no` shows uncommitted changes and the after side is not the working tree,
   stop and ask whether they were meant to be benchmarked, offering `worktree` and `<merge-base>..worktree`:
   you must not guess.
   Stop if both sides resolve to the same commit,
   or if the after side is the working tree without uncommitted changes.

   The working tree side takes the tracked files as they are, and leaves untracked files out.
   If `git ls-files --others --exclude-standard` lists any that look like part of the change
   (such as a new source file, but not the sandbox's dotfiles), ask which ones to include.

   Done when the before side is a full commit hash, and the after side is one too or the working tree.

2. **Copy the sources.**
   For each side, run `python3 bench.py sync <repo path> <commit> ~/.cache/bench-compare/<repo>/<side>/src`.
   It prints the commit hash, and leaves the modification times of unchanged files alone,
   so the next build is incremental.

   For the working tree, pass `worktree` as the commit, and `--include <path>` for each untracked file to include.
   It prints the side's `uncommitted` entry for the spec instead:
   the repo, `HEAD`, the time, and a fingerprint of the files it copied.
   The working tree side still lives in `after/`, so that benchmarking the same code once it is committed rebuilds nothing.
   Sync it right before building it, and do not touch the repo afterwards,
   so that the build matches the fingerprint.

3. **Build both sides in release mode, at the same time.**
   Run `python3 bench.py build ~/.cache/bench-compare/<repo> '<command>'` in the foreground, with a timeout of 3600 s,
   as a polars build can take a long time.
   It runs `<command>` with bash in each side's `src/` (or `--cwd <dir>` below it), both sides at once,
   with `SIDE_DIR` set to the side's directory, `WHEELS` to its cleared `wheels/`,
   and `CARGO_TARGET_DIR` to its own `target/`.
   Then it replaces each side's `site/` with its unpacked wheels.
   Each side's output goes to `<side>/build.log`; for a side that failed, it prints the last lines.
   One side failing does not stop the other: fix the cause, and rebuild only that side with `--side <side>`.
   Write the command for the project at hand; the notes below say what it needs.

   **polars** (`<side>` is `~/.cache/bench-compare/polars/<side>`):

   - Get the flags the Makefile would use:
     `make -s --no-print-directory --eval 'bench-flags: ; @echo "$(RUSTFLAGS)"' bench-flags`,
     and the same with `$(CFLAGS)`, and export them.
   - Run `~/polars/.venv/bin/python tools/update-cargo-env.py`.
   - Run `~/polars/.venv/bin/maturin build -m py-polars/runtime/polars-runtime-32/Cargo.toml --features backtrace_filter --profile nodebug-release --out "$WHEELS"`.
   - The Python package is pure Python and comes straight from `<side>/src/py-polars/src`.
   - Interpreter: `~/polars/.venv/bin/python`.
     Side environment: `PYTHONPATH=<side>/src/py-polars/src:<side>/site` and `POLARS_FORCE_PKG=32`.
     Modules to check: `polars` below `<side>/src/py-polars/src`, and `polars._plr` below `<side>/site`.

   **geopolars** (`<side>` is `~/.cache/bench-compare/geopolars/<side>`):

   - Both sides run against the polars already installed in `~/geopolars/.venv`.
     The polars `rev` in each side's `Cargo.toml` must therefore equal the hash in the name of `~/geopolars/.polars/.rev-<hash>`.
     If any of the three differ, stop and tell the user.
     `grep -ho 'rev = "[0-9a-f]*"' ~/.cache/bench-compare/geopolars/*/src/Cargo.toml | sort -u; ls -a ~/geopolars/.polars | grep rev-`
     shows all three.
   - Run `~/geopolars/.venv/bin/maturin build --release --out "$WHEELS"`, with `--cwd geopolars`.
   - Interpreter: `~/geopolars/.venv/bin/python`.
     Side environment: `PYTHONPATH=<side>/site`.
     Modules to check: `geopolars` below `<side>/site`.

   **Anything else:** use the project's `release` profile (`cargo build --release`, `maturin build --release`, ...),
   and copy the binaries a case runs into `"$SIDE_DIR/bin/"`.

   For each side, it prints how many crates were compiled, and whether its target dir was new.
   A build after an earlier one of the same side should be incremental.
   If it rebuilds nearly everything, tell the user, with the likely cause:
   a new target dir, a toolchain update, or changed `RUSTFLAGS` or other env vars.
   A warning that there is no wheel means the command did not write its wheels to `$WHEELS`.

   Done when both sides are built, and a build failure has been reported and resolved with the user.

4. **Write the cases.**
   If the user did not name what to benchmark, propose cases from the diff:
   the expressions or code paths the change touches, with input that exercises the changed code.

   For polars and geopolars, a case is a Python script in `cases/` that isolates the expression under test:

   ```python
   import numpy as np
   import polars as pl
   import pyarrow as pa
   from bench_harness import run_case


   def build_input(scale: int) -> pa.Table:
       return pa.table({"x": np.random.default_rng(0).random(scale)})


   def build_query(table: pa.Table) -> pl.LazyFrame:
       return pl.from_arrow(table).lazy().select(pl.col("x").sqrt())


   run_case(build_query, build_input)
   ```

   - The plan is `df.lazy().select(<expr>)` and nothing else, unless the expression genuinely needs more.
   - Build the input in `build_input`, which returns a pyarrow table, and is never timed.
     Generate it from a seeded generator such as numpy's, with only numpy and pyarrow:
     never with polars or the code under test, as those can differ between the sides,
     and both sides must get identical input.
   - `run_case` builds the input once per case and scale, and saves it in `inputs/`.
     Every later process, on either side and engine, memory-maps it instead,
     as building it usually takes far longer than the runs.
     `build_query` turns it into the query, with each side's own code (e.g. `pl.from_arrow`, `.ext.to`).
     A case without `build_input` passes `build_query` the scale, and builds its input in every process.
   - `scale` sets the input size (usually the number of rows).
     `bench.py` calibrates it on the before side, so that one execution takes 50 to 300 ms.
     Start it where you expect one execution to take about 100 ms.
     A fast kernel can need millions of rows,
     as polars only spreads the work over all threads once the input is large enough.
     The `*.results.json` files of earlier runs in `~/.cache/bench-compare/<repo>/` record the scale each case calibrated to.
   - Leave out IO, and helpers that do work while the plan is built, such as `gpl.from_geoparquet`.
   - A case about a special path, such as errors, nulls or NaNs, must hit it.
     Check once, at smoke scale, that its output has the nulls or NaNs it should, in the share you intended.
   - `run_case` builds the query once, runs it once untimed, then times it `BENCH_RUNS` times (default 1).
     On the streaming engine it times execution only, without planning.
     On the in-memory engine it times the whole `collect`,
     which is why the plan must stay minimal.

   Every case runs on both engines, as two entries in the spec.
   Anything that is not a Python polars query is timed as the wall-clock time of the whole process.

   Reuse a case in `cases/` when it measures what you need.
   If it no longer runs against the current code (e.g. an import that moved), update it in place;
   older specs that use it need not run any more.
   If the fix would change what it measures, write a new case instead.
   The same goes for the shared `_*.py` modules in `cases/`: add new functions,
   but never change what an existing one returns, as other cases use it.

5. **Write `spec.json`.**
   When the cases match an earlier spec's, copy it, and change its sides and add or remove cases.

   ```json
   {
     "profile": "nodebug-release",
     "sides": {
       "before": {
         "commit": "<full hash>",
         "env": {"PYTHONPATH": "...", "POLARS_FORCE_PKG": "32"},
         "modules": {"polars": "<prefix>", "polars._plr": "<prefix>"},
         "vars": {"bin": "<before>/bin/tool"}
       },
       "after": {"...": "the same for the after side"}
     },
     "cases": [
       {"name": "sqrt", "engine": "streaming", "scale": 1000000,
        "argv": ["/home/<user>/polars/.venv/bin/python", "<cases>/sqrt.py"]},
       {"name": "sqrt", "engine": "in-memory", "scale": 1000000,
        "argv": ["/home/<user>/polars/.venv/bin/python", "<cases>/sqrt.py"]},
       {"name": "tool --flag", "argv": ["{bin}", "--flag"]}
     ]
   }
   ```

   - `description` is optional: one line on what the case measures, for the ready banner.
   - A case with an `engine` is timed by `bench_harness`.
     One without is timed as the wall-clock time of the whole process.
   - `{name}` in `argv` is replaced by the side's `vars[name]`, and `{scale}` by the calibrated scale.
   - A case without `scale` is not calibrated.
     Pick its input so it takes at least 50 ms anyway.
   - `bench.py` fails a run if a module in `modules` was loaded from outside its prefix.
   - Use absolute paths everywhere: `~` is not expanded.
   - If the after side is the working tree, its `commit` is replaced by `"uncommitted": <what sync printed>`,
     and the spec goes in `uncommitted/` (e.g. `uncommitted/spec-<topic>.json`), with its log next to it.
     `bench.py run` then writes the results there too.

6. **Smoke-test the cases.**
   Run `python3 bench.py smoke ~/.cache/bench-compare/<repo>/spec.json`.
   It runs each case once per side at a scale of at most 10,000,
   which checks that the case runs and loads each side's own build.
   From the time each process spends outside its timed runs (starting up, importing, building the input),
   it estimates how long `bench.py run` will take, with the fewest and the most rounds.
   The estimate assumes loading the input at full scale costs about as much as at the smoke scale,
   so it is too low for a case that builds its input in every process, without `build_input`.
   It warns about such cases: move building the input into `build_input`.
   This is not a benchmark: never report its times, only the estimate.
   It also warns when a case's starting scale is too small for calibration to start from,
   with a scale to start from instead.
   Raise the scale in the spec, and smoke-test again.

   Done when every case passes without a warning.

7. **Check the machine, and stop at the ready banner.**
   Run `python3 bench.py check`.
   It reports the power state, CPU governor, load and the busiest core, and warns when:

   - the laptop is on battery;
   - the 1-minute load average is above 2.0;
   - one core was more than 50% busy over a second (the sandbox hides other processes, so this stands in for a busy process).

   A high load with no busy core is usually your own build or smoke test, which has just ended:
   it says so, and a check a minute later is usually clean.

   Then send the user one message with:
   the two sides (a commit hash, or the working tree on `HEAD`), the build profile,
   every case (its `description` or expression, input, engines and starting scale),
   the estimated duration from the smoke test, every warning from the check in full, and on the last line:

   ```text
   ==== Benchmark is ready! ====
   ```

   Wait for the user's yes.
   If there were warnings, the user may want you to check again first.

8. **Run.**
   Run `python3 bench.py check` again, right before the run.
   If it warns about something the banner did not, tell the user and wait.
   Then start `python3 bench.py run ~/.cache/bench-compare/<repo>/spec.json` with `bash_background`,
   with its output in a log file next to the spec (see below).
   It starts with one discarded warm-up per side at a small scale, as the first process after a build pays for cold caches.
   Then, per case, it:

   - calibrates the scale on the before side, timing one run per process;
   - runs randomised blocks: each round runs both sides once, in random order, in fresh processes.
     Each of those processes times 10 runs, as starting a process and loading the input still costs more than a run;
   - starts with 3 rounds, then adds one at a time until the change is conclusive, up to 6 rounds (30 to 60 runs per side).
     A wall-timed case gets one run per process, so it starts with 5 rounds and adds 5 at a time, up to 50.
     The change is conclusive once its 95% confidence interval lies inside ±5% (no change that matters),
     or excludes 0 (a clear change).
     The interval comes from the ratio of after to before within each round, so drift that hits a whole round cancels out.
     Each side contributes the median of its process's runs, as the runs within one process are not independent samples.

   After the case that takes it past 25%, 50% and 75% of the cases,
   it prints a line starting with `PROGRESS`, with the time left at the pace so far.

   ```text
   bash_background  command: python3 bench.py run <spec.json>   log: <spec>.log
   tail             path: <spec>.log   pattern: ^PROGRESS|^error:|Traceback   timeout_s: 1800
   ```

   Call `tail` again after each line it returns, and whenever it times out, until it reports the job's exit.
   Pass each `PROGRESS` line on to the user in one short sentence.
   Then read the report from the log.

   If it fails, fix the cause, and decide whether the fix changes the benchmark the user said yes to:
   its sides, its cases, or their input or engines.

   - A fix that does not, such as a starting scale, a path, an import or a stale build,
     is covered by the yes you have.
     Run `bench.py check` again, and rerun straight away unless it warns about something the banner did not.
     Tell the user what failed and what you changed.
   - A fix that does needs a new ready banner, and a new yes.

9. **Report.**
   Copy the header line, table and notes that `bench.py run` prints, unchanged.
   The table gives median ± standard deviation over all runs of each side, and the change between the medians as (after - before) / before.
   The 95% CI column is the confidence interval of that change, and `n` gives the rounds × runs per process.
   A `~` means the interval contains 0, so no change was detected.
   The notes end with how long the run took, and how much of the time the case processes ran went to timed runs.
   If that share is low (say under a third), mention that a case spends most of its time on setup,
   such as a case that builds its input without `build_input`.
   If a row is marked ⚠, say plainly that it is still inconclusive at its maximum number of rounds:
   it can neither rule out a change of 5% or more, nor show that there is a change at all.
   Add at most a few sentences of interpretation, and keep it apart from the numbers.

10. **File away a run of uncommitted changes.**
    Only if the after side was the working tree:
    from the report on, every time the user writes again in this conversation,
    first run `python3 bench.py adopt ~/.cache/bench-compare/<repo>`, until it reports the run as adopted.
    It looks for a commit made after the sync that holds exactly the files that were benchmarked.
    If it finds one, it moves the run's spec, results and log up into `~/.cache/bench-compare/<repo>/`,
    with that commit in place of the `uncommitted` entry,
    and with the commit's short hash in the file names if their names are taken.
    If the code was edited again before it was committed, no commit matches, and the run stays in `uncommitted/`.
    Mention it in one sentence when a run gets adopted, and say nothing while it is still pending.
