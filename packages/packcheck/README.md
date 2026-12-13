# radaway-packcheck

Noise measurement for the rule pack, and the expected outputs its fixtures are checked against, run as `bin/radaway-packcheck`.

```
radaway-packcheck noise CORPUS ... [--rule RULE_ID] [--limit 5.0]
```

Scans real code with the pack and reports hits per thousand code lines for each rule, or for one rule. A rule over the limit is noise: it fires so often on code nobody would call slop that people learn to ignore it. Exits 1 when any measured rule is over the limit.

```
radaway-packcheck expect harness/testkit/fixtures/pack
```

Rewrites `expected-rules.txt`, `expected-analysis.json` and `expected-fallout.json` from the current pack. Run it only once a change to a rule, a detector or a fixture is intended; the test suite fails while they are out of date.

Whether the rules load, fire on the smell fixtures, stay quiet on the clean ones, and whether the pack obeys itself is proven by the test suite (`tests/plugin/`), not by this tool.
