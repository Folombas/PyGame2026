# PyMario Dev Tooling (Blood)

## Summary

`tools/blood/` contains optional, **dev-only** AI-to-AI contract checks written
in Blood, a pre-alpha systems language. Blood is
**not** a runtime or test dependency of PyMario:

- The game (`main.py`, `src/`) never imports or invokes Blood.
- `python3 -m unittest discover -s tests` works with or without `blood`.
- `scripts/check.sh` runs the Python suite first, then runs Blood checks only if
  a `blood` binary is available on `PATH`; otherwise it prints a skip message
  and exits successfully.

## What is checked

`tools/blood/handoff.blood` defines a JSON schema for a compact handoff
snapshot and validates:

- exactly 5 levels/worlds;
- 5 themes;
- at least 12 level/marker entries;
- non-zero test count and a non-empty git HEAD;
- `blood_required == false` (Blood must stay optional).

It prints a short text summary (`levels=`, `themes=`, `markers=`, `tests=`,
`head=`). Sample input lives in `tools/blood/state.example.json`; CI or a human
can regenerate that JSON from the repository state and feed it to `blood run`.

`tools/blood/package.blood` is the package manifest. The contract is
intentionally small and purely advisory: it does not replace the Python test
suite or enforce code generation.

## Local status (this session)

- Blood CLI **is installed** at `/home/sasha/.blood/bin/blood` (on `PATH`).
- `blood --version`: `blood 0.0.26 (#9278c48e, store vintage #33f2e756)`.
- Verified from `tools/blood/`:
  - `blood check` -> `ok: check`
  - `blood test` -> `2 passed, 0 failed`
  - `blood run -- state.example.json` -> `PyMario contract OK` text summary
    (`levels=5 themes=5 markers=15 tests=193 head=511862610107e044453ce53b53eaf5768e5de5c5`)
- `blood build --emit exe` also worked on a throwaway probe outside the repo;
  PyMario does not commit build artifacts (`tools/blood/.gitignore` ignores
  `out/` and `*.out`).

## Commands

```bash
cd PyMario
python3 -m unittest discover -s tests   # required, Python only

# Optional Blood contract (if installed):
cd tools/blood
blood check
blood test
blood run -- state.example.json

# Or run everything available through the wrapper:
cd PyMario
./scripts/check.sh
```

## Installation notes

Blood is pre-alpha; its CLI and store format can change. Use a binary from the
project's current toolchain distribution (here installed under
`~/.blood/bin`) and put it on `PATH`. If it is missing, broken, or your platform
does not support it, simply skip it: no Python behavior or test depends on it.
Do not add Blood binaries, caches, `out/` artifacts, or dependency lockfiles to
the repository.

## Limitations

- The Blood contract only validates a JSON summary object; it cannot inspect
  Python code or run the game.
- `state.example.json` is a snapshot example (`tests: 193`, `head: 511862610107e044453ce53b53eaf5768e5de5c5`);
  update `tests`/`head` when regenerating it if you want the printed summary to
  reflect a newer session.
- Blood syntax is pre-alpha; if a future CLI rejects these files, leave
  `tools/blood/` untouched and keep using the Python suite. Document the new
  CLI behavior in this file if you repair it.
