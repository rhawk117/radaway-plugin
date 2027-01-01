# radaway: planned features brief for Claude Code

As of 2026-12-15 · Ryan (rhawk117)

## Purpose and current state

This brief tells Claude Code what is planned for radaway and how Ryan expects the work done. The first spike, placement drift, ran on 2026-12-13 and failed its gate. The second, hidden coupling, ran on 2026-12-14 and failed too. The third, connascence by distance, was skipped on 2026-12-14 before it was built. Test burden ran on 2026-12-15, as an investigation, and could not be told. Nothing else under "Planned" is built, and the rest is on hold until Ryan names what follows.

radaway is a Claude Code plugin, a Python uv workspace, that measures structural debt and reports it as a radiation dose in gray (Gy). It is ported from radaway 1.3.0, a Copilot CLI plugin.

| Area | State |
| --- | --- |
| Packages | `core`, `astgrep`, `radengine`, `fallout`, `dosimeter`, `history`, `report`, `instructions`, `packcheck`, plus four that are not shipped: `harness/testkit`, `harness/placement` (the placement drift experiment), `harness/hidden-coupling` (the hidden coupling experiment) and `harness/study` (what the two experiments share) |
| Rule pack | 81 ast-grep rules, 5 of them for test files only (`tests.yml`); every rule carries one principle |
| Detectors | 30 dynamically evaluated detectors in `radengine` (data clumps, tramp parameters, import cycles, `hidden-import`, `enum-spelled-values`, `defensive-none` and more) |
| Tests | 816, hypothesis properties instead of parametrize, also passing at 1000 examples per property; 98.3% coverage of statements and branches |
| Self-check | every rule and detector runs over the packages, the hooks, the source of every package under `harness/`, the CI scripts and all tests, with no hits |
| Doses | package alone: httpx 9.39 Gy, SuperAGI 14.13 Gy, radaway 0.02 Gy; with tests: 10.45, 12.04 and 0.0 Gy |
| Git | committed on `feat/` branches, which reach `main` through pull requests |

The source of truth for every decision is `docs/design.md`. Read its Decisions and "Planned, not built" sections before changing anything, and add a dated entry for every decision you make.

## Working agreement

These rules decide whether work is accepted. Each one exists because it was broken before.

1. **Never game a metric.** Do not weaken, narrow or delete a rule, a limit or a check to make code pass. If a rule fires wrongly, report the false positive and propose the change; Ryan decides.
2. **Never contort code to dodge a rule.** Swapping a sort for `heapq.nlargest(n or len(items))`, pre-sorting to break ties, or moving a literal into a constant only to escape a comparison rule all count as gaming. Fix the habit the rule names, not its exact shape.
3. **Never suppress a check to get green.** No `noqa`, no ignores, no hypothesis `suppress_health_check` or `max_examples` overrides outside the one suite exception in `.claude/rules/testing.md`. Build per-example state in helpers instead.
4. **Prefer the standard library and existing helpers.** Check `statistics`, `graphlib`, `itertools`, `collections`, `filecmp` and the helpers in `radaway_core` (`grouping`, `ranking`, `graphs.walk_reachable`) before writing a data structure or algorithm by hand.
5. **Names are Ryan's.** Present candidate names as a table (name, what it says, trade-off) and let him pick. Never rename anything without his agreement.
6. **Ask before committing.** Stage work; do not commit or push until asked. Rebuild deliverables from `git ls-files` after `git add -A`.
7. **Every proposal earns its place with evidence.** A new measure ships only if it ranks code against fix commits, churn or measured comprehension better than what already exists, by rank correlation. Otherwise it stays out.
8. **Report honestly.** Say what was verified, what was not, and what you broke and fixed. Do not claim a result you did not run.
9. **Push back.** Ryan wants a sparring partner, not agreement. If a request or a rule is wrong, say so with the reason.

### Code and test rules already in force

- `.claude/rules/python.md`: `Annotated` aliases; no lambdas, recursion, `del`, `else`/`elif` blocks or nested ternaries; no module-level lookup tables; methods read their instance; `joinpath`, never `/`; no comments; ruff max-args 3, max-locals 10, max-public-methods 10; `functools.partial` banned.
- `.claude/rules/testing.md`: one claim per `assert`; no packed tuples, no ordered-collection equality, no `all()`/`any()` in asserts; collect failures into a set and assert it empty; hypothesis properties, never `pytest.mark.parametrize` or `pytest.param` (banned in ruff and by `test-parametrize`); printed output through `capsys`, never a replaced stream (`test-patched-stream`).
- Every gate before reporting: `ruff check` and `ruff format`, `ty check` (what it reads is listed in `ty.toml`), the full pytest run with coverage, `uv run --no-sync prek run --all-files`, `claude plugin validate --strict .`.

## Planned: dependencies

Four dependencies are worth taking on; each replaces hand-written code or adds a measured mode. None is added yet. A fifth, pygit2, is in: `history` and `report` read git through it.

| Dependency | Replaces | Gain | Check first |
| --- | --- | --- | --- |
| libcst | fallout's name resolution (`resolve.py`, import tables, receiver guessing, `read_tail_name`), the hand-built parent map, the mutation index in `bodies.py` | qualified names from scope analysis instead of guesses; the liquidator could apply fixes as formatting-preserving codemods | speed: only fallout and the fixer move to it, not every detector |
| grimp | the import-cycle detector's graph building and `read_import_targets` | a Rust-built import graph that separates TYPE_CHECKING imports and reports each import's line | it needs importable package names; radaway scans folders that may not be importable |
| coverage contexts (`--cov-context=test`) | nothing; adds a measured fallout mode | which test ran which line, measured instead of resolved statically | it runs the user's suite, so opt-in only |
| ast-grep-py | nothing yet | one syntax-tree API for every language ast-grep parses, for language-neutral detectors and metrics | it handles every node kind the metrics count in the second language chosen |

Not taken: networkx (small graphs; `walk_reachable` and `graphlib` cover them), GitPython and pydriller (they wrap the same subprocess calls), radon (ruff covers complexity), rich (output is JSON for agents). numpy is allowed only in a development script for fitting constants, never at runtime.

## Planned: test burden, a number for how hard code is to test

Replace yes-or-no limits with a continuous measure per function: how many tests it needs and what each costs to set up. It is computed from syntax alone, so any language works given a table of node kinds.

| Part | How it is computed |
| --- | --- |
| Paths | cyclomatic complexity as the branch-coverage floor; NPATH (Nejmeh 1988) as the path-coverage ceiling, reported as `log2` bits |
| Conditions | MC/DC: a decision with `n` boolean conditions needs at least `n + 1` tests, summed over decisions |
| Input domain | product over parameters of a partition count per type: `bool` 2, `Literal` or enum `k`, optional +1, collections 3, numbers 3, strings 2, unannotated 2; pairwise floor = product of the two largest; in bits |
| Hidden inputs | clock, randomness, environment, filesystem, network, module globals, `self` fields; each widens the domain and needs a seam |
| Seams | collaborators built inside the function and every input/output call: each is a fake or patch a test must supply |
| Observability | return value, mutated arguments, or side effects only; a function that only acts is harder to check |

Combined:

- `minimum tests = max(cyclomatic, sum of MC/DC n + 1, pairwise floor)`
- `burden (bits) = log2(NPATH) + log2(input domain) + log2(hidden domain)`
- `setup = seams`, reported beside the burden, not folded in
- `adequacy = min(1, direct tests / minimum tests)`, with direct tests from fallout
- `risk = burden^2 * (1 - adequacy)^3 + burden` (the CRAP form, Savoia)
- `hotspot = risk * churn`, with churn from `history`

Thresholds are relative to the code being read: the top decile of its package (`statistics.quantiles`) or more than three median absolute deviations above the median. A fixed limit stays only as a floor.

**Gate before it weighs in the dosimeter.** Within each file, take pairs of one function fixed later and one not, and score the share of pairs where the fixed one ranks higher on inputs (parameters plus the `self` attributes read) after code lines and cyclomatic complexity are removed from the ranks; a tie counts half and files weigh by their fixed functions. The verdict is the average over seven deciding packages with a 95% range from leaving out one file at a time. It passes when the average is at least 0.55 and the whole range is above 0.5, fails when the whole range is below 0.55, and otherwise cannot be told. Covering tests (coverage contexts) are no longer part of the gate. The rule is in `harness/test-burden/README.md`. It ran on 2026-12-15 and could not be told: the average was 0.536, with a range of 0.510 to 0.562 (`harness/test-burden/results.md`). Nothing ships on it.

Known weak points: partition counts are heuristic and unannotated code is guessed at 2 per parameter; NPATH explodes, so only its logarithm is usable; hidden inputs are found by name, so a wrapper hides them.

## Planned: code map, file distance and placement

Every structural measure must end in a diagnosis a reviewer could say out loud, not another count.

**Build one map first.** All measures read one model, built once per run: modules as positions in the folder tree, import edges with their placement, call edges and test-to-code edges from fallout, co-change edges from `history`, identifiers per module. Detectors query it; none walks the corpus again. Its name is Ryan's call.

**Distance in the tree.** With `depth` counted in levels below the package root, a module being one level below its folder, and `lca` the deepest common folder: `d(a, b) = depth(a) + depth(b) - 2 * depth(lca(a, b))`, and a module is 0 from itself. Two modules in one folder are 2 apart. The placement spike measured from folder to folder instead, where they are 0 apart. Direction is the sign of `depth(imported) - depth(importer)`: positive reaches down, negative leans on something shallower, zero is sideways.

### Across modules

| Measure | How | What it says |
| --- | --- | --- |
| Placement drift | `lca` of the folders of everything importing a module; drift = distance from that folder | "shared code buried in one feature; it belongs where its users meet" (Ryan's example: a deeply nested file used from the top level) |
| Reach-in | imports more than one level down into another package, or of `_private` names | "callers depend on how that package is built inside" |
| Lateral imports | imports and package-level cycles between siblings | "these two features are one, or a layer is unnamed" |
| Inferred layers | topological order of packages (`graphlib`); edges against it are back-edges | "the architecture says A sits on B; this import says otherwise" |
| Folders against clusters | modularity clusters (Newman's Q) compared with folders (normalised mutual information) | "the folders describe a design the imports stopped following" |
| Blast radius | transitive fan-in via `walk_reachable` on the reversed graph; propagation cost (MacCormack) | "touching this can break 40% of the package" |
| Core and periphery | transitive fan-in and fan-out classes (Baldwin and MacCormack) | "almost every change is a core change" |
| Main-sequence distance | Martin's `I = Ce / (Ca + Ce)`, abstractness `A`, `D = abs(A + I - 1)` | "stable and concrete: cannot be extended without editing" |
| Hidden coupling | pairs that co-change with no import path either way | "they share knowledge no code states" |
| Scattered changes | mean tree distance between co-changed files | "one feature lives in five folders" |
| Test distance | tree distance from a function to the tests that reach it directly | "only far-away integration tests cover this" |
| Fixture depth | longest chain from a test to its fixtures, helpers and fakes | "six layers of setup before the call" |
| Test-only code | source modules only tests import | "test scaffolding shipped as product" |
| Unused exports | public names nothing in the corpus imports | "the surface is wider than the use" |

**Connascence weighted by distance.** Score each instance of Page-Jones connascence as `strength * distance`, strength being its rank (name, type, meaning, position, algorithm, execution order, timing, value, identity). The same magic value twice in one module is cheap; across packages four folders apart it is expensive. Existing detectors find some kinds (implicit schemas and data clumps, both agreement on name; positional tuples, marked only at the function that returns one). Skipped on 2026-12-14: distance hardly changes how the findings rank files (`docs/design.md`).

### Inside a module or function

| Measure | How | What it says |
| --- | --- | --- |
| Misplaced by vocabulary | TF-IDF of identifier words; cosine against each package's centroid | "this module talks like billing and lives in shipping" |
| Responsibility entropy | Shannon entropy of imports and calls grouped by target package | "it talks to everything; it has no single job" |
| Working-memory load | most locals live at once; mean line distance definition to use | "a reader holds nine values at once" |
| Return shape | distinct shapes returned (types, `None`, sentinels) | "callers must check what they got" |
| Exception surface | exceptions raisable, own and from callees, against what callers catch | "callers cannot know what to handle" |
| Argument order drift | same parameter names in different orders across functions | "every call site must remember which order" |

### From history (read with pygit2)

| Measure | How | What it says |
| --- | --- | --- |
| Knowledge spread | authors per file and top author's share of lines (blame) | "one person knows this, or nobody does" |
| Stability against reach | age of last change against blast radius | "old and widely used is a foundation; churning and widely used is a risk" |
| Fix proxy | commits saying fix, bug or revert, per file and function | the measured truth the others are checked against |

**How they combine.** Each measure is judged against its own distribution (quantiles, median absolute deviations) and enters the dose as a weighted standard score, so one extreme counts more than many mild ones. Overlapping measures (blast radius, core and periphery, main-sequence distance) compete; keep the one that predicts fix commits and churn best.

## Planned: reading time in seconds

Estimate how long a reader needs to understand a function, a module or a change, calibrated on measured comprehension data so the number means seconds, not just rank.

Evidence it rests on:

- Cognitive complexity (Campbell, SonarSource) correlates with comprehension time and subjective ratings in a meta-analysis of about 24,000 ratings of 427 snippets (Muñoz Barón, Wyrich and Wagner, ESEM 2020). Their data is public on Zenodo (record 3949828) and is the calibration set.
- Programmers read code in execution order more than top to bottom (Busjahn et al.; Peitek et al., ICPC 2020). The model follows execution order and charges for jumps.
- Word identifiers beat abbreviations and single letters; defects were found about 20% faster (Hofmeister, Siegmund and Holt, 2017 and 2019).
- Halstead time (effort / 18 seconds) is the baseline to beat, not a component; its units do not hold together.

The model, per function:

| Term | Cost |
| --- | --- |
| The pass | tokens in execution order at a base time, scaled up for non-word and corpus-rare identifiers |
| Jumps | every move against line order, growing with `log` of the line distance |
| Lookups | names defined elsewhere, by location: function free, module small plus line distance, other module more plus tree distance, stdlib little; cheaper on repeat until more than about four names are in play (working-memory load feeds in) |
| Branching | a fixed time per cognitive-complexity increment |

The base time, lookup costs and per-increment time are fitted by multivariable least squares on the Zenodo data, checked on a held-out split. The fit runs once in a development script with numpy; the fitted numbers ship as constants beside the weights.

Uses: review cost of a change (changed functions plus forced lookups outside the diff: "about 12 minutes, 5 of them outside the diff"), onboarding cost from an entry point (`walk_reachable`), the time to understand a failing test with its fixture chain, and top-decile findings per package.

**Gate before it ships.** On held-out snippets it must rank comprehension time better than cognitive complexity alone and better than Halstead time. Check the dataset's languages against what radaway reads. Show results rounded, in minutes above one.

## Sequencing and acceptance

Ryan named test burden as the next item on 2026-12-14, ahead of the shared code map. That approved an investigation, not a build, and it ran on 2026-12-15 and could not be told. Ryan names what comes next. Work in this order, and stop at each gate to report:

1. **Spikes on existing data, no new dependency.** Placement drift, hidden coupling and connascence by distance reuse imports, co-change and current detectors. Gate: each one, on httpx, SuperAGI and radaway, ranks files against fix commits and churn better than the existing pack, by rank correlation. Placement drift and hidden coupling failed it; connascence by distance was skipped.
2. **Test burden.** Gate: within each file, the function fixed later ranks higher on inputs than one not fixed, after code lines and cyclomatic complexity are removed; seven deciding packages, a pass at an average of at least 0.55 with the whole range above 0.5, a fail when the whole range is below 0.55, otherwise it cannot be told. Ran on 2026-12-15 and could not be told (average 0.536, range 0.510 to 0.562).
3. **The shared code map.** One model built per run that every later measure queries. Gate: existing detectors produce identical findings when moved onto it.
4. **pygit2 in `history` and `report`.** Done 2026-12-12; outputs matched the subprocess versions.
5. **History measures and the rest of the structure table** (blame, vocabulary, folder clusters). Same gate as step 1; overlapping measures compete, the best predictor stays.
6. **Reading time.** Gate: on held-out Zenodo snippets it beats cognitive complexity and Halstead time.
7. **Weighting into the dose.** Only measures that passed a gate get a weight. The grade bands stay: one gray is 20 weight per thousand code lines, and no project is the benchmark.

Each step is accepted only when:

- [ ] every gate in the working agreement passes (ruff, ty, full pytest with coverage, prek, `claude plugin validate --strict .`)
- [ ] the pack still obeys itself, and test code obeys the `test-*` rules
- [ ] new tests are hypothesis properties with an oracle where one exists; no parametrize, no suppressed health checks
- [ ] the correlation numbers are reported, including the ones that failed
- [ ] `docs/design.md` has a dated entry, and the README counts are current
- [ ] names are proposed as a table for Ryan, and nothing is committed

## Open decisions for Ryan

Do not decide these. Ask, with the evidence, and wait.

| Decision | Context |
| --- | --- |
| Whether to test unreachable partners again | the hidden coupling verdict counts partners with no direct import; counting partners with "no import path either way", the wording of the table above, ends as "cannot be told": 0 of 7 packages support it, but its 95% range reaches the bar; a second test needs fresh packages |
| Name of the shared code map | propose candidates as a table |
| stdlib `ast` or ast-grep-py for the test-burden spike | `ast` is Python-only; ast-grep-py is language-neutral but unproven on every node kind |
| Measuring test-suite correctness | Ryan has a specific idea he has not described yet; wait for it before designing anything in this area |

Settled 2026-12-12 and recorded in `docs/design.md` (repository setup): tests answer to the whole pack, `defensive-none` is a type-aware detector, the grade bands and weights stay, and so do the seven earlier rule changes and every name.

Settled 2026-12-14 and recorded in `docs/design.md` (connascence by distance): connascence by distance is skipped, test burden comes next, and two modules in one folder are 2 apart.
