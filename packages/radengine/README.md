# radaway-radengine

The dynamically evaluated rules of radaway, run as `bin/radaway-detect`.

- `corpus/` parses a package and its tests once and indexes them by function, class and called name.
- `detectors/` holds the debt detectors, which need every call site and test to judge what one site cannot show: scattered discriminators, data clumps, tramp parameters, lonely abstractions, structural clones, import cycles and the rest.
- `radaway-detect PACKAGE_DIR TESTS_DIR [--only NAME ...] [--top N]` prints them as JSON; `--list-detectors` names them.
