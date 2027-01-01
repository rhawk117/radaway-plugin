# radaway-cli

The `radaway` command, run as `bin/radaway`: arguments in, `radaway-core` does the work, printed results out.

- `app.py` holds the exit codes and builds a cyclopts app from commands;
- `cli.py` puts the commands together and is what `main()` runs;
- `commands/` has one module per command: `check`, `query`, `instructions`, and `report` with its four steps.

| Exit code | Meaning |
| --- | --- |
| 0 | the command did its work; findings alone never change that |
| 1 | it could not, or a limit was broken: a check over `--noise`, a report that does not verify |
| 2 | the arguments were wrong |

Something new to measure is a flag on `check`, not another command: its paths, `--files`, `--only`, `--top` and `--json` then work for it too.
