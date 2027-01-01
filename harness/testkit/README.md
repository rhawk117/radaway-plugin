# radaway-testkit

Development only; never shipped to a user. Test support the tests of both packages and of the studies import:

- `ledger.py`, `children.py`, `repositories.py`: the ledger fixture's hand-weighed fallout, a child-process runner, scratch git repositories;
- `sources.py`, `fakes.py`, `reports.py`, `readings.py`, `scratch.py`: builders and fakes for the code model, the command line, reports and readings;
- `corpora.py`: the builder of an in-memory corpus from source text;
- `fixtures/pack/`: the planted smells, the clean code that must stay silent, and their expected outputs;
- `expected.py`: renders those expected outputs. `make pack.expected` runs it to rewrite them; run it only when a change to a rule, a detector or a fixture is intended, and read the diff it leaves.
