# radaway-astgrep

The declarative rules of radaway, run as `bin/radaway-astgrep`:

- the rule pack under `src/radaway_astgrep/assets/pack/`: the ast-grep rules, their `sgconfig.yml`, and `weights.toml`, which holds the dosimeter's weights and the note for every detector;
- `store.py` opens that pack and reads its rules and weights; `scan.py` runs `ast-grep scan` with it;
- `scan PATHS... [--rule-filter REGEX]` prints one JSON hit per line, the stream ast-grep itself prints, and exits 1 when a hit has error severity.

ast-grep comes from the pinned `ast-grep-cli` dependency, so nothing has to be on PATH.
