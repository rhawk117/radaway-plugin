# radaway-study

Development only; never shipped to a user. Three experiments, each asking whether a signal predicts which code later needs fixing. Every one wrote its decision rule down before it computed a score:

| Experiment | Signal | Rule and data | Result |
| --- | --- | --- | --- |
| placement | the folder distance between a module and the files that import it | [README](placement/README.md) | [results](placement/results.md) |
| hidden coupling | files that keep changing together although neither imports the other | [README](hidden-coupling/README.md) | [results](hidden-coupling/results.md) |
| test burden | the inputs of a function: its parameters and the `self` attributes it reads | [README](test-burden/README.md) | [results](test-burden/results.md) |

Each runs as a module over a folder of clones:

```sh
uv run python -m radaway_study.placement clones
uv run python -m radaway_study.hidden_coupling clones
uv run python -m radaway_study.test_burden clones
```

`src/radaway_study/` holds what they share: reading one package at one commit of a clone, counting later fixes, rank scores with controls removed, the verdict on a formula, and the report tables. An experiment adds its own formulas, pinned packages and decision rule in a package of its own beside them.
