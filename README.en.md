# EulerSave

A file-save reliability tester for applications on openEuler.

> Two programs both report "save failed". We can verify which one actually kept the user's original file.

[中文说明](README.md)

## The problem

Applications tell users "saved" or "save failed", but the bytes on disk may tell a different story.
The hard part is not detecting corruption — it is deciding what counts as acceptable at the moment
the fault hits.

EulerSave injects a fault at a precise point in the save path, then checks the file byte by byte
after recovery, and classifies the outcome using one key rule:

- **Before the app promises success**: a complete old version *or* a complete new version is acceptable.
- **After the app promises success**: only the complete new version is acceptable.

A file that is neither the old nor the new version is always a failure, no matter when the fault hit.

## How it works

1. Prepare a clean working directory with the old content **A** at the target path.
2. Run the application under an `LD_PRELOAD` shim that tracks the target file descriptor.
3. At one of six injection points (`P1`–`P6`), either `SIGKILL` the process or fail the syscall
   with `ENOSPC` / `EIO`.
4. After recovery, hash the file and classify it: `A`, `B`, `other`, or `missing`.
5. Combine the disk state with the commit-time signal to produce a verdict.

The shim only touches the target file descriptor; every other file operation is passed through.

## Verdicts

| Phase | App promised success | Disk state | Verdict |
|---|---|---|---|
| pre-commit | no | complete A | pass |
| pre-commit | no | complete B | pass |
| pre-commit | no | other / missing | fail |
| post-commit | yes | complete B | pass |
| post-commit | yes | complete A | fail (durability) |

A case whose fault never reached the target path is reported as **inconclusive** and excluded
from the pass rate — a miss is never counted as a pass.

## Repository layout

```
eulersave/        Python core: case model, evidence, verdict, runner, report, CLI, adapters
shim/             LD_PRELOAD fault injector (C)
calibrations/     G1 + B1-B4 reference implementations used to validate the tool itself
tests/            30 Python tests (runnable without Linux)
cases/            TOML case definitions and fixtures
docs/             framework and environment notes
```

## Status

| Part | State |
|---|---|
| Python core | complete, 30 tests passing |
| C shim and calibration binaries | written, not yet compiled (needs Linux) |
| Power-loss harness (QEMU) | not implemented |
| Real-application adapter | vim implemented, not yet exercised on Linux |

## Quick start

```bash
python -m pytest -q tests

make -C shim            # build build/libpreload.so
make -C calibrations    # build calibrations/bin/*

python -m eulersave.cli check --case cases/example/vim-kill-p5.toml
python -m eulersave.cli run   --case cases/example/vim-kill-p5.toml \
       --shim build/libpreload.so --workdir .eulersave-runs
python -m eulersave.cli report --results .eulersave-runs/*/result.json --out report.md
```

Offline re-check of a recorded result (useful for reviewers):

```bash
python -m eulersave.cli replay --case cases/example/vim-kill-p5.toml \
       --result .eulersave-runs/vim-kill-p5.00/result.json
```

## Design notes

- **The verdict matrix is the contract.** It is pinned cell by cell in `tests/test_verdict.py`.
- **Evidence over claims.** Decisions use SHA-256 of the recovered file, never application logs.
- **Replayable.** Every run stores its evidence as JSON, so a third party can recompute the verdict.

## License

MIT
