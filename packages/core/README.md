# radaway-core

The shared base every radaway package builds on:

- `cli.py`, the exit codes and the cyclopts app every command line is built from;
- `errors.py`, the error every expected failure derives from, so a command exits 1 with one line instead of a traceback;
- `lines.py`, which counts code lines the same way everywhere;
- `util.py`, JSON formatting and exit-code checks.
