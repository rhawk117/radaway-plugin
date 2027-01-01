# radaway-dosimeter

One number for the dose of debt a package has absorbed, run as `bin/radaway-dosimeter`.

It scans the package with the rule pack and your configured rules, runs the detectors over the package and its tests, prices every hit with `weights.toml` (plus any `weights` in your settings), and divides by code lines. A line is charged once, for its heaviest finding, except that whole-file findings on the first line are all charged. Files that only pass names on (imports, a docstring and `__all__`) are left out of the code lines. With `--tests`, the tests count with their lines and their rule hits. `findings` and `items` in a saved reading still hold every finding, each with its own weight. The weight per thousand code lines, divided by 20, is the dose in grays (Gy), graded as acute radiation sickness:

| grade | sickness | dose |
| --- | --- | --- |
| 0 | subclinical | up to 1 Gy |
| 1 | mild | up to 2 Gy |
| 2 | moderate | up to 4 Gy |
| 3 | severe | up to 6 Gy |
| 4 | very severe | up to 8 Gy |
| 5 | lethal | over 8 Gy |

The reading also totals the weight by the principle each finding breaks.

```
radaway-dosimeter src/pkg --tests tests [--files src/pkg/a.py ...] [--save before.json] [--compare before.json]
```

`--files` counts only the named files while still judging the whole package, so a fix can be measured on the files it touched. `--compare` refuses to compare readings taken over different `--files` scopes.
