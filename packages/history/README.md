# radaway-history

Churn hotspots and co-change coupling from git history, run as `bin/radaway-hotspots`.

```
radaway-hotspots REPO [--commits 500] [--suffix .py ...] [--widest-commit 12] [--top 15]
```

A hotspot is a file touched by many commits; it is where debt costs the most. Co-change coupling is a pair of files that change together in at least three commits, ranked by how often one changes without the other. Commits touching more than `--widest-commit` files (formatting sweeps, renames) are left out of the pairs. Prints JSON.
