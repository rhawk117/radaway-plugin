# radaway-testkit

Development only; never shipped to a user. Test support every package's tests import:

- `ledger.py`, `children.py`, `repositories.py`: the ledger fixture's hand-weighed fallout, a child-process runner, scratch git repositories;
- `sources.py`, `fakes.py`, `reports.py`, `readings.py`, `scratch.py`: builders and fakes for the code model, the command line, reports and readings;
- `corpora.py`: the builder of an in-memory corpus from source text;
- `fixtures/pack/`: the planted smells, the clean code that must stay silent, and the expected outputs `bin/radaway-packcheck expect` rewrites.
