# radaway design

radaway is the Claude Code successor of radaway 1.3.0, a Copilot CLI plugin. The port was called holy-water from 2026-12-11 until it took the radaway name back on 2026-12-12. This file records how it is built, each decision with its date, and what is not yet verified.

## The problem

AI-written Python, and human Python under deadline, rots in ways a linter cannot see. A linter judges one node; the expensive debt is a decision repeated across files, an abstraction with nothing to abstract, a parameter threaded through layers, a function whose change drags thirty lines of tests and fixtures with it. And a review that only prints "ran the tool, found this" leaves the person to do the actual work.

## The shape

- **Instruments, not opinions.** Every verdict rests on a number a reader can reproduce: a rule hit, a detector finding, a fallout weight, a dosimeter reading. The agents interpret; they never invent the evidence.
- **One grader, one fixer.** `wasteland-physician` reviews and cannot edit or dispatch anything that edits; `liquidator` fixes and cannot choose what to fix. The roster hook enforces the split, because a reviewer that fixes is grading itself.
- **Reports that refuse.** A skill's work is a report under `.radaway/` that `verify` rejects while anything is pending, empty, open, ungated or still firing. A fix is recorded only after its gate command passes. This replaced radaway 1.2's skills, which ended at "called the tool".
- **Fallout as the risk measure.** A function's weight is its own lines plus every test that reaches it directly and the support units (fixtures with conftest scoping and autouse, helpers, setup methods, fakes) those tests use. Reachable-only tests are reported apart so ambiguity never inflates a weight.
- **The pack obeys itself.** radaway's own code passes its own rules and detectors, checked by a test.

## Components

| Component | Role |
| --- | --- |
| `packages/core` | everything radaway knows, without a command line, in layers: |
| core: `errors.py`, `util/`, `settings.py` | the error base, JSON, grouping, ranking, the one reachability walk, the settings and their schema |
| core: `source/` | the list of Python files, code-line counting and the corpus (parsed files, functions, classes, calls) |
| core: `checks/` | the 81 ast-grep rules and 30 detectors, joined in one `CheckSet`; the taxonomy (principle and reach), the weights and grades, the scanner and the read-only query; ships ast-grep as a dependency |
| core: `measures/` | the dose per thousand code lines in grays, graded as radiation sickness; fallout; churn hotspots and files that change together, read with pygit2; rule noise |
| core: `report/` | the reports under `.radaway/`: open, decide, record, verify |
| core: `instructions/` | instruction files into numbered items; the installed lint catalog |
| `packages/cli` | the `radaway` command: `check`, `query`, `instructions`, `report open`, `decide`, `record` and `verify` |
| `agents/` | wasteland-physician, geiger-counter, liquidator, ham-radio |
| `skills/` | radiation-therapy, treatment-plan, detect-slop, rules-to-linter, and the preloaded instruments skill |
| `harness/testkit` | development only: test support, the planted fixtures and the writer of their expected outputs |
| `harness/study` | development only: the three experiments and what they share |
| `hooks/` | the dispatch roster (`roster.py`) and the shell hook that runs it within a time limit (`dispatch-hook.sh`) |

## Decisions

### 2026-12-11: port radaway 1.3.0 to a Claude Code plugin named holy-water

- Platform: Claude Code only; the Copilot agent and skill files are gone. Repository and plugin share one name, so agents are dispatched as `radaway:<name>` and skills run as `/radaway:<name>`.
- Layout follows the owner's other plugins (red-thread, cc-python-tools, cc-terraform-harness): a uv workspace under `packages/`, launchers under `bin/` sourcing `bin/radaway-lib`, the shared Makefile, prek groups, ruff and ty config, tier-directory tests, the CI and release workflows, and `claude plugin validate --strict` in CI.
- The scripts became packages. radaway 1.3.0 ran the dosimeter and the report tool by spawning the analyzer as a subprocess and parsing its JSON; the port calls the analysis in process, so there is one parser and one set of types (msgspec Structs at every wire boundary).
- The report directory is `.radaway/`, still excluded through `.git/info/exclude`.
- `check_pack.py` is gone. Its proofs (rules load, every rule fires, clean stays clean, every detector fires, weights and notes exist, expected outputs current, the pack obeys itself) are pytest tests under `tests/plugin/pack/`; noise measurement and rewriting the expected outputs are `radaway-packcheck noise` and `expect`. The fixtures moved to `harness/testkit/fixtures/pack/`, which `ruff.toml`, `ty.toml` and `pytest.toml` exclude because the code there is deliberately bad.
- CI installed `ast-grep-cli==0.51.3` with `uv tool install` in both jobs. Since 2026-12-12 it comes from the astgrep package's pinned dependency instead.

### 2026-12-11: detector and rule changes made during the port

Each was found because the ported code tripped it or because the port refused to game it. Outputs on httpx and SuperAGI were compared with radaway 1.3.0 after every change; the only differences are these.

- **scattered-discriminator ignores the owning type.** A comparison or match on `self.<attr>` is the type switching on its own field, which is the cure the detector recommends, not the smell. httpx 4 to 1 findings, SuperAGI 17 to 16.
- **tramp-parameters requires the parameter to reach the relay.** It used to flag a parameter when any callee in the body forwarded a parameter of the same name, even one this parameter was never passed to. Superseded by the binding-aware check below.
- **lonely-abstraction counts fields as members.** A dataclass field satisfies a Protocol property, as it does for a type checker. No change on httpx or SuperAGI.
- **comment-load skips PEP 723 script metadata.** The `# /// script` block is metadata uv reads, like the `#!` and `# noqa` directives already exempt.
- **type-positional-parameters treats a typed `*args` or `**kwargs` as the separator it is.** `def f(a, b, c, *rest: int)` was reported as four positionals; untyped `*rest` was not. The clean fixture now holds the typed forms.
- **name-single-word exempts `main`.** The owner's Python rules make `main()` the entry point that returns the exit code, so the two rules conflicted. httpx's two `main` functions no longer count (48 to 42 sins of that kind).

### 2026-12-11: detector precision, second pass

Three false positives that the port worked around instead of fixing, now fixed, each with fixtures or scenario tests.

- **tramp-parameters binds arguments and resolves callees.** A forwarded argument is followed to the parameter it binds, by keyword or by position after `self`, so a parameter forwarded under another name is caught and a same-named parameter elsewhere is not. The callee is pinned where Python makes it knowable: a bare call reaches module functions, `self.m()` and `cls.m()` the caller's own class, `super().m()` its bases, and `client.m()` a class the receiver names. An unresolvable receiver falls back to the old same-name heuristic, so `value.decode(encoding)` cannot land on a package's own `decode`. Against radaway 1.3.0: httpx 43 to 37, SuperAGI 40 to 37. Each changed finding was read by hand: the drops are chains into `Exception`, httpcore's pool or a base outside the corpus; the one addition, SuperAGI's `_build_agent_prompt`, forwards `agent_tools` into `replace_main_variables`'s `tools`. The detector moved to `detectors/tramps.py`.
- **dead-flexibility ignores calls through other imported modules.** `subprocess.run(...)` counted as a caller of a `Command.run` and made its options look unset. A call `mod.f()` where `mod` is a module the calling file imports, other than the function's own, is no longer a caller. No change on httpx or SuperAGI.
- **type-tuple-return finds fixed-size tuples structurally.** It flagged `dict[str, tuple[str, ...]]` because its exemption regex only handled a variadic tuple at the top. It now looks for a `tuple[...]` or `Tuple[...]` anywhere in the return type whose parameters hold no `...`, in both shapes tree-sitter gives a type (`generic_type` for `Iterator[...]`, `subscript` for `typing.Iterator[...]`); fixed tuples nested in an iterator or a variadic tuple of pairs still fire. httpx's hits are the same 15 as radaway's; SuperAGI gains its two `Tuple[...]` returns, which radaway never matched because of the capital T.

The sharper tramp check found forwarding chains in radaway's own code that the old one missed (`RuleScanner.scan` through `run_scan`, `build_subject` through `open_repository`, `map_parents` through `walk_statements`); they were restructured, not exempted.

### 2026-12-11: failures that used to look like answers

- **The lint catalog names a linter that cannot answer.** Without ruff or node on PATH it crashed with a raw `FileNotFoundError`; with node present and eslint missing it returned an empty list, which rules-to-linter would read as "no eslint rule exists". It now raises `LinterMissingError`, `EslintMissingError` or `LinterFailedError`, and the command exits 1 with one line saying which. The skill records such an item's evidence as the error.
- **The baseline exports only what exists at the base.** A package with no tests directory made `git archive` fail on the missing pathspec, which radaway had swallowed into an empty baseline. `export_tree` now archives the scopes present at the base and judges against an empty tree only when none is.

### 2026-12-11: sharper agents and skills

- Every skill that runs a launcher, and the agents through the instruments skill, says what to do when one exits non-zero: the skills stop, the agents report the step as not checked. A test holds every skill to it.
- The physician's findings table gained a `signal` column (rule id, detector or `judgment`), and the treatment plan maps F ids to its survey by file, line and signal; a test keeps the two in step.
- The liquidator is dispatched at most twice per finding; after that the finding stays `blocked` with both reasons.
- radiation-therapy says how to pick `--base` on a feature branch and what a package without tests means for fallout and correctness.
- The liquidator runs TESTS exactly as its brief gives it, and falls back to plain `ruff` and `ty` when the repository has no `uv.lock`.

### 2026-12-11: the roster refuses agents outside the plugin too

red-thread's roster leaves a dispatch alone when the callee is not one of its own agents. radaway refuses it when the caller is a radaway agent, because the reviewer dispatching `general-purpose`, which can edit, would defeat the split between grader and fixer.

### 2026-12-11: a missing baseline fails loudly

radaway's `export_tree` returned silently when `git archive` failed, so a judgement could compare against an empty baseline and call every old sin new. radaway lets the git error reach the user.

### 2026-12-12: radaway again, with a nuclear theme, settings, principles and grades

- **Names.** The plugin took back the radaway name, and everything religious went, because some people would take offence. The owner picked every name: wasteland-physician (reviewer), geiger-counter (navigator, unchanged), liquidator (fixer), ham-radio (unchanged); radiation-therapy, treatment-plan, detect-slop and rules-to-linter for the skills; dosimeter for the gauge; `bin/radaway-*`, `.radaway/` and `radaway_*` for launchers, reports and modules. Report kinds became `judgement`, `survey`, `rule` and `linter`, and the liquidator's `penance` mode became `fix`.
- **Layout.** Every package keeps its own `tests/`. The analysis package split three ways: `astgrep` (the declarative rules and their scanner, out of core), `radengine` (the corpus and the detectors) and `fallout`. Shared test support and the fixtures moved to `harness/testkit`, a development-only workspace member, so package tests import `radaway_testkit` instead of reaching into a top-level `tests` package. Plugin-wide tests stay in `tests/plugin/`. The tier check in `conftest.py` now reads the folder after the nearest `tests/`, so a new package needs no registration.
- **ast-grep ships with radaway.** `radaway-astgrep` depends on the pinned `ast-grep-cli` package, so ast-grep is no longer a prerequisite, and the agents run ad hoc queries through `radaway-astgrep query`, which refuses every rewriting flag and any scan without inline rules. The official ast-grep MCP server was considered and left out: it calls itself experimental, has no releases, installs from git, and still needs the CLI.
- **Settings.** Claude Code ignores plugin options (`pluginConfigs`) in project and local settings, because they are substituted into hooks and servers and a cloned repository must not supply them. So radaway reads its own `config.json` from `~/.claude/radaway/` (or `$CLAUDE_CONFIG_DIR/radaway/`), `.claude/radaway/` and `.claude/radaway/local/`, each beside a `rules/` folder. Later files override earlier ones and lists accumulate. The files are checked against msgspec structs on every run (unknown keys, misspelled limits and negative thresholds are errors that name the file), and `schemas/settings.schema.json` is generated from the same structs, with a test that fails when they drift. The detector `Limits` moved into those structs. The files are data only: thresholds, exclusions, disabled rules, weights and declarative rules. radaway writes its own `sgconfig.yml` for every scan, so a repository's ast-grep configuration, including custom language libraries, is never loaded. Custom detectors (Python) are not supported yet; when they are, they will load only from the global folder.
- **detect-slop writes to the user's settings,** never to radaway's source, which an update replaces. It asks for the scope and the principle, keeps fixtures beside the rule, and proves the rule loads through `radaway-astgrep scan`. A rule without `metadata.principle` is refused with the file named. The noise check now reads the configured rules too.
- **Principles.** Every rule and detector names one of nine principles: `dry`, `yagni`, `kiss`, `single-responsibility`, `law-of-demeter`, `tell-dont-ask`, `fail-fast`, `testability`, `intention-revealing-names`. The owner approved the first eight; `intention-revealing-names` was added because 12 rules and 2 detectors (names, unnamed tuple and argument positions, magic literals) fit none of the eight. Reports show the principle per finding and the dosimeter totals weight by principle.
- **Reach** is computed from a finding's sites: `alpha` (one site), `beta` (several in one module), `gamma` (across modules), `neutron` (duplication across several sites). It is never assigned by hand.
- **Grades.** The ten circles became the six stages of acute radiation sickness, with the ceilings of the Japanese Ministry of the Environment's table (1, 2, 4, 6, 8 Gy). One gray is 20 weight per thousand code lines, which keeps the old calibration's anchors: the old 120 and 160 ceilings are now the severe and very severe ceilings. On real code: radaway's packages are subclinical, httpx 3.98 Gy (moderate), SuperAGI 8.28 Gy (lethal), the relational fixture 38.9 Gy. The weights and findings themselves did not change; httpx still weighs 1098 and SuperAGI 3923.
- **Rules per language.** The pack's rules live in `rules/python/`, a test checks every language folder holds only its language, and the loader reads rule folders recursively, so a second language is a new folder.
- **Fixes the self-check forced.** `name-too-short` flagged keyword arguments inside a type alias's value (`ge` in `Annotated[int, Meta(ge=0)]`); it now only checks the alias's own name and type parameters, with no change on httpx or SuperAGI. The scanner factory became `RuleScanner.open_pack()` (pack only, for fixtures and tests) and `RuleScanner.configure(configuration)` (pack plus the user's settings). The base revision of a judgement is measured with the settings re-rooted at the exported tree, so excluded files are excluded there too.

### 2026-12-12: the owner caught the pack being gamed

The owner read the code and found that it passed the pack by contortion, and that rules had been changed when the code tripped them. Both were true.

- **The audit.** No rule was deleted (44 then, 44 before this round) and no detector threshold moved. Four rules and three detectors were changed during the port, every one after the port's own code tripped it: `name-single-word` (exempts `main`), `type-positional-parameters` (a typed `*args` separates), `type-tuple-return` (a variadic tuple anywhere is exempt), `name-too-short` (only the alias's own name), tramp-parameters, dead-flexibility and scattered-discriminator. The `name-too-short` change was the worst: it had caught inline `Annotated[...]` fields, which the Python rules ban, and the rule was narrowed instead of the code fixed. Each change was listed for the owner to keep or revert; the owner kept all seven (repository setup, below).
- **New rules**, each with fixtures, a principle and a noise count on httpx and SuperAGI: `idiom-enumerate-slice`, `idiom-dunder-not-tuple`, `idiom-factory-fills-default` (info, a classmethod passing `field=f()` for a bare zero-argument call), `idiom-print-in-loop`, `type-inline-annotated`, `flow-literal-comparison-in-loop` (comparisons and membership only; `count += 1` and `range(2)` are not flagged), `flow-single-if-loop`.
- **New detectors:** `collection-operator` (`-`, `+`, `|`, `&`, `^` on a value known to be a collection: a display, a comprehension, a builder call, a local bound to one, or a parameter annotated as one), `unmutated-list` (a local list built once that nothing appends to, sorts, subscripts for writing or returns; mutation inside nested functions counts), `accumulator-locals` (three or more empty collections filled in one function).
- **Changed detectors:** `structural-clone` also fingerprints loops of three or more statements with data attributes normalized, which catches loops that differ by one field; `dense-line` now counts operations (calls, subscripts, slices, operators, comparisons, comprehensions; not names, attributes, literals or f-string parts) against `line_expressions`, default 4. Counting every expression node flagged three-field f-strings and missed nothing the operation count catches.
- **The code, rewritten instead of exempted.** Five copies of a frontier walk became `radaway_core.graphs.walk_reachable` with a `Neighbourhood` Protocol. Settings lost their five loose accumulators to `LayeredSettings`, their scopes became a dictionary keyed by `ScopeName`, every constrained field type became a named `type` alias, and `Configuration`, `RuleScanner`, `Baseline` and `Resolution` got `default_factory` fields instead of classmethod factories. Set and list operators became `difference`, `union`, `intersection` and `itertools.chain`; literals in loops became named constants; single-`if` loops filter first; groups at or over a size go through one `keep_crowded` helper; seventy-two never-changed local lists became tuples, with fields that receive them widened to `Sequence`.
- **Doses rose.** The stricter pack reads httpx at 4.68 Gy (severe, was 3.98) and SuperAGI at 9.31 Gy. Every other detector's count on both is unchanged. The grade bands were not recalibrated; the owner later ruled that they stay (repository setup, below).

### 2026-12-12 (later): the rules missed what they were written for

The owner quoted thirteen pieces of radaway's own code and every one passed the pack. Run against those snippets, the pack fired on two. The rules matched the exact shapes the owner had named earlier, not the habit behind them, and the code had been bent around them: `heapq.nlargest(top or len(items))` in place of a sort, a pre-sort by name to break ties in it, `bool(args) and args[0]`, constants that existed only to move a literal out of a comparison.

- **New rules**, each with the owner's snippet as its smell fixture: `idiom-subscript-call-result` (`partition('.')[0]`, `list(...)[:5]`), `idiom-nested-comprehension` (any second `for` clause), `idiom-manual-grouping` (`groups[key].append/add/extend/update`, also through one attribute), `idiom-truthy-then-index`, `idiom-identity-filter` (`filter(None, ...)`), `idiom-list-handed-away` (a list returned, passed or stored is a tuple unless the receiver changes it), `idiom-empty-keyword-arguments` (callers spelling out empty values; an empty collection alone is enough), `idiom-sort-twice` (a sorted list sorted again), `flow-trailing-if-loop` (a loop whose last statement is an if holding the work), `type-collection-field-without-default` (list, dict, set, sequence and mapping fields of a dataclass or Struct need a default). `idiom-sort-misuse` also catches `heapq.nlargest(n or len(items), ...)`.
- **Widened:** `flow-literal-comparison-in-loop` became `flow-literal-in-loop`, any string or number literal inside a loop or comprehension (f-string templates exempt). The owner asked for that the first time; the earlier rule narrowed it to comparisons.
- **New detector:** `enum-spelled-values`, enum members whose values are exactly what `enum.auto()` would produce (a lowercased name in a `StrEnum`, 1..n, powers of two in a `Flag`).
- **Shared helpers instead of hand-rolled ones.** `radaway_core.grouping` (`group_by`, `group_pairs` and `group_by_identity`, all over `itertools.groupby`) replaced 30 grouping loops; identity grouping sorts by `id()` so AST nodes and units, which cannot be ordered, still group. `radaway_core.ranking.rank_top` is the one place a `top` of 0 means everything. The Kosaraju component search in the import-cycle detector is gone: a module's cycle is what it reaches that also reaches it, two `walk_reachable` calls and an intersection; the standard library has no strongly connected components (`graphlib` only orders and reports one cycle). The placement walk of imports uses the same `walk_reachable`. Nothing in the code computes a mean, median or quantile, so `statistics` had nothing to replace.
- **Report values nest.** `Finding` carries a `Decision` (status, note, gate) and an `Enclosure` (function, weight, direct tests) instead of six loose fields, `Report` carries a `Revision` (repository, base, head, branch), and every field that is empty by default has a default. `Status`, `Owner` and `ReportKind` are `StrEnum`s; the report's ordering by owner no longer depends on `'yours'` sorting after `'neighbourhood'`. The saved report format changed with it.
- **One rank key per ordering** (`FindingRank`, `TotalRank`, ordered dataclasses with negated numbers where the order descends) replaced four double sorts.
- **What stays:** one hit, `idiom-empty-keyword-arguments` on `cyclopts.App(exit_on_error=False, print_error=False)`. Both override a library default of `True` and nothing on radaway's side can default them; whether the rule should skip `False` is the owner's call (settled below: it skips it). `idiom-defensive-none` matches any `x is not None and y`, broader than its message (settled below: a type-aware detector replaced it).
- **Doses rose again:** httpx 7.08 Gy (very severe; `flow-literal-in-loop` alone weighs 567 of 1955), SuperAGI 18.9 Gy. The bands and the literal rule's weight stay as they are (settled below).

### 2026-12-12 (latest): rules for tests, and no parametrize

The owner pointed at four assertions in radaway's own tests: a tuple of facts compared to a tuple of expected values, an `all()` over file comparisons, a list of pairs compared in order. Asserting equality on ordered collections was the reason the code kept sorting things: a test that compares lists forces the code under it to produce a fixed order.

- **New rules, test files only** (`tests.yml`, `files` globs on `test_*.py`, `*_test.py`, `conftest.py` and `tests/`): `test-packed-assertion` (a tuple or list on the left of a comparison), `test-sequence-equality` (`==` or `!=` with a list, tuple, comprehension or `sorted`/`list`/`tuple` call on either side), `test-assert-all` (`all()` or `any()` in an assertion, where the failure says nothing about which item failed), `test-parametrize` (an error: `pytest.mark.parametrize`, `pytest.param`, or a fixture with `params=`). Set and dict equality stay allowed; neither has an order. On real suites: httpx 53 parametrize, 84 sequence equalities, 3 packed, 2 all(); SuperAGI 7, 17, 0, 0.
- **Every test rewritten to pass them.** One claim per assertion; `[item] = items` for a single item; a fixed set (every agent, every launcher, every file) is checked in one test that collects the failures into a set and asserts it empty, which names every failing member at once. Order, where order is the behaviour, is a property over `itertools.pairwise`. Hand-written case tables became hypothesis properties over generated inputs: grades and doses, ranking and grouping (with a `Counter` oracle), the refused git and ast-grep flags, settings refusals, the roster hook (generated foreign callers, generated callees, generated unreadable payloads), the tramp detector (generated names), the passage reader (a composite strategy that writes a markdown document and records what it should yield), and the report policy (a model of seven booleans checked against `list_problems`). `radaway_testkit.params` is gone. The suite went from 277 tests to 235 because a table of cases now counts once; the whole suite also passes at 1000 examples per property.
- **What the conversion caught.** `PackPaths.pack` still pointed at the pre-restructure `packages/core` location, so every "every rule has X" test loaded zero rules and passed on the empty set. The test that every rule fires on a smell fixture now asserts the loaded rule ids equal the fired ids, so an empty or stale pack fails. Fixing it exposed that `type-collection-field-without-default` had no smell fixture; it and the four test rules now have smell and clean fixtures. A hypothesis property also caught a flaw in a new test of its own (fenced text matched by content instead of line).
- **Two layers of enforcement for the ban.** Ruff's `banned-api` now lists `pytest.mark.parametrize` and `pytest.param`, so the editor and pre-commit reject them, `from pytest import param` included. Tests had `TID251` switched off wholesale; nothing in them trips a banned API any more, so that ignore went, and so did the dead `FBT001` ignore and the `parametrize-*` style settings. `.claude/rules/testing.md` was rewritten to match: an Assertions section, hypothesis in place of cases functions and Scenario classes, named boundaries pinned with `@example`.
- **No health checks suppressed.** The first rewrite suppressed `function_scoped_fixture` on three test groups and cut the roster properties to 25 examples, which the testing rules forbid. Per-example state now comes from helpers (`tempfile.TemporaryDirectory`, `pytest.MonkeyPatch.context()`, `contextlib.redirect_stderr`), and `repository_root` and `roster_hook`, which never change, are session-scoped. The roster properties run the hook as a child process per example, so the thorough profile takes about five minutes.
- **The self-check covers tests.** `test_self` applies the `test-*` rules to every package's `tests` and to `tests/`. Held to the full pack, test code would carry 281 more hits, mostly `idiom-list-handed-away` (63), `flow-literal-in-loop` (61) and `flow-nested-call-arguments` (42); the repository setup below cleaned every one and holds tests to the whole pack.

### 2026-12-12 (repository setup): our own code in parity with our own rules

The owner's rule for the repository: our code obeys every rule we ship, with no workarounds, because a user who finds one will laugh at the tool. `.claude/CLAUDE.md` now says so under "Parity with our own rules".

- **`idiom-empty-keyword-arguments` skips `False`.** The owner ruled the hit on `cyclopts.App(exit_on_error=False, print_error=False)` a faulty rule. `False` is a decision that often overrides a default of `True`, not an empty value. `''`, `0`, `None` and empty containers still fire, and the clean fixture holds an `argparse` call that turns two defaults off.- **The self-check covers all first-party Python, tests included.** It read only the packages and `hooks/`. It now also reads `harness/testkit/src`, `.claude/hooks` and `.github/actions/test-suite`, and it runs every rule and every detector over every package's tests, `tests/` and `conftest.py`. Every hit was fixed in the code, or was a false positive the owner ruled on (next entry).
- **Two detector modules were over 300 lines and were split.** `duplication.py` gave its structural clones to `clones.py`, and `collections_use.py` gave the function-body reader and the mutation index to `bodies.py`. Their findings did not change.
- **`pytest_ci.py` parses JUnit XML with defusedxml,** a test-group dependency, in place of a suppressed `S314`.
- **Four `noqa: S603` stay, for good.** The two git ones went with the subprocess calls they sat on. The other four start ast-grep, the repository's own linter and the gate command the user approved: each has to start a program, each states its reason, and the owner accepted them as permanent.
- **The roster hook fails closed for radaway agents.** `hooks/dispatch-hook.sh` runs the roster within `RADAWAY_DISPATCH_SECONDS` (8 by default, under the hook's own timeout of 10). When the roster cannot run, a radaway agent's dispatch is refused, because the split between grader and fixer depends on it, and every other dispatch goes ahead with a notice. The pattern comes from the owner's mightymodels plugin. Input the roster can run on but not read is still allowed.
- **The diagnose hook reported nothing when colour was forced.** `pyhooks.py` matched `path:line:column` at the start of a line and ANSI codes broke the match. It now passes `--color never` to ruff and ty, and a regression test runs the hook with colour forced.

### 2026-12-12 (repository setup): no debt leaves the branch that made it

The owner's rule: debt found on a branch is fixed on that branch, because a list of known debt is a list of things someone will forget. Everything this file had listed as open, deferred or owed was settled before the first merge.

- **`defensive-none` is a detector, not a pattern.** The rule matched any `x is not None and y`. The owner's test is whether the type gives a reason why a truth check cannot do, that is, whether None means something an empty or zero value does not. One file's syntax cannot answer that, so the rule became a detector that reads declared types: signatures, fields, properties, return types and once-bound locals. It fires when the declared type can never be falsy (a class without `__bool__` or `__len__` anywhere in its family), or when the test beside it already asks whether the same value is empty. It stays quiet for numbers, text, containers, Protocols, arrays and anything it cannot resolve. SuperAGI went from 43 hits to 7, each read by hand; httpx has none.
- **Four rules were narrowed after the owner saw the evidence.** `flow-literal-membership` matched the word `in` anywhere in a comparison, the one in a comprehension included; it now matches the operator. `name-missing-verb` skips `pytest_*`, because pytest finds its hooks by exact name. `name-conjunction` counts only "and" in a `test_*` name, because such a name is a sentence and only "and" says two claims. `flow-nested-call-arguments` skips Hypothesis strategies, which are built to be composed.
- **Five rules fired on our tests and stayed as they are.** `idiom-single-use-instance`, `type-positional-parameters`, `name-single-word` on fixtures, and `flow-literal-in-loop` on `case` patterns and on what a loop iterates over: our tests changed instead. Only the last rule's note was wrong, and now says that the iterable is evaluated once.
- **Two detectors stopped reporting things that are not there.** `tramp-parameters` took a call to a local or a parameter for a call to the function of the same name elsewhere. `costly-guard-first` asked for a cheap guard to move above the statement that sets the value it tests.
- **The seven rule changes made during the port stay, and so do all the names.** The owner went through both lists.
- **The bands and the weights stay.** One gray is 20 weight per thousand code lines and the ceilings come from the medical table. httpx is not a benchmark for good code, so nothing is tuned until it looks healthy. The corpora show what a rule does to real code and how noisy it is, and that is all they are for.
- **git is read with pygit2** in `history` and `report`, in place of every `git` subprocess. Under git's default configuration the output is the same: history over 1,486 httpx commits is identical, and changed files, base trees and line ranges over four httpx ranges are too, apart from one hunk boundary. What differs is on purpose or rare: libgit2 ignores `diff.external` and the histogram algorithm, cannot open a sha256 repository, and walks 5,000 commits of a history full of committed `node_modules` in 21 seconds against git's 9 (500 commits, the default, take under a second). A bare repository is now refused with one line.
- **The port fixed what the old parsing got wrong.** With `diff.mnemonicPrefix` set, `judge` found no changed line in any tracked file. File names with spaces, quotes or letters outside ASCII were dropped. A scope such as `part[1].py` also matched `part1.py`, files marked `export-ignore` were missing from the base reading, and an absolute symlink ended `judge` in a traceback. Each has a regression test that failed on the old code.
- **The base tree is unpacked through `tarfile`'s `data` filter.** radaway reads repositories nobody vouches for, and a crafted tree can hold one name as both a link and a folder, so that a file written "inside" the folder lands wherever the link points. Links that lead outside are left out, and a tree that contradicts itself is refused.
- **Only files are read as Python.** A dangling link or a folder named `x.py` ended every reading in a traceback; `find_python_files` in `radaway_core` is now the one place that lists them.
- **The roster's properties run in this process.** Each example started a Python process, so a thorough run of that file took four minutes and one property sat seconds under the 60 second limit. The shell hook is still tested as a child process.
- **`--version` works.** The shared command line had switched cyclopts' version flag off and changed its negative flags, two defaults overridden without a reason. Both overrides are gone.
- **A release bumps every workspace member.** `release.sh` bumped the root project and the manifest only, so the first release would have failed the test that keeps all versions equal. It was checked with a full release against a scratch origin.
- **ty reads everything.** `ty.toml` now includes `.claude/hooks`, `.github/actions` and `conftest.py`, and no longer skips PEP 723 scripts; the prek hook runs on that list instead of on `.`, which skips hidden folders.
- **No file is over 300 lines.** `pytest_ci.py` and `pyhooks.py` gave their parts to sibling modules; their output is byte for byte what it was.

What the corpora read now, always with the same two scopes:

| Code | Package alone | Package with its tests |
| --- | --- | --- |
| httpx 0.29.0 | 13.07 Gy | 7.01 Gy |
| SuperAGI (c3c1982) | 18.81 Gy | 14.13 Gy |
| radaway | 0.0 Gy | 0.0 Gy |

Entries above quote httpx with its tests and SuperAGI without, which made the two look further apart than they are.

### 2026-12-13 (repository setup): tests leave the standard streams alone

The owner found our tests replacing stdin, stdout and stderr by hand where pytest has `capsys`, and made it a rule.

- **New rule, test files only: `test-patched-stream`.** It flags `redirect_stdout` and `redirect_stderr`, `setattr` or `patch` on `sys.stdin`, `sys.stdout` or `sys.stderr`, and an assignment to one of them. The owner picked the name and chose to ship it. It caught both of our own offenders and has no hits on httpx or SuperAGI.
- **The cause was `@given`.** `capsys` is function-scoped, so a property cannot take it, and `.claude/rules/testing.md` recommended `redirect_stderr` as the way round that. The properties now run on functions that return their answer: `answer_dispatch` in `hooks/roster.py` and `QueryPolicy.get_query_problem` in `radaway_astgrep`. What reaches the streams is checked by plain tests, with `capsys` or a child process.
- **The read-only query could rewrite files.** `radaway-astgrep query` compared whole arguments with the rewriting flags, so `--rewrite=TEXT` and `-Up PATTERN` passed, and the two together edited a file. It now compares the flag each argument starts with. ast-grep accepts no value that starts with a hyphen as an argument of its own, so nothing legitimate is refused, and `--inline-rules=RULE`, refused before, works.

### 2026-12-13 (placement drift spike): folder distance to importers does not predict fixes

The owner picked placement drift as the first spike. `harness/placement` measures it, `harness/placement/results.md` holds every number, and nothing the plugin ships uses either.

- **Verdict: plain drift fails.** No package of four supports it. The rule was fixed before any correlation was computed: a package supports a formula when its rank correlation with later fixes, with code lines and importer count removed, is at least 0.10, beats the pack's by at least 0.05, and also beats the pack's on later churn; three of four packages must support it. No detector, weight or dosimeter change follows.
- **The two other formulas fail too.** Outside share comes nearest: SuperAGI supports it, and its combined range ends at 0.091, just under 0.10.

| Formula | What it measures | Verdict | Packages in support | Combined score (95% range) | Combined lead over the pack (95% range) |
| --- | --- | --- | --- | --- | --- |
| plain drift | distance from a module's folder to the deepest common folder of its importers | fails | 0 of 4 | -0.028 (-0.098 to 0.041) | -0.006 (-0.106 to 0.094) |
| move gain | mean distance to the importers saved by the best other folder | fails | 0 of 4 | -0.020 (-0.088 to 0.048) | 0.002 (-0.096 to 0.100) |
| outside share | share of a module's import links that leave its folder | fails | 1 of 4 | 0.026 (-0.039 to 0.091) | 0.048 (-0.047 to 0.144) |

Rank correlation with later fixes, plain and then with code lines and importer count removed:

| Measure | SuperAGI (137 files) | dagster (489) | prefect (354) | conda (156) |
| --- | --- | --- | --- | --- |
| plain drift | -0.018, -0.011 | 0.166, 0.130 | -0.078, -0.093 | 0.054, -0.139 |
| move gain | -0.032, -0.032 | -0.061, 0.018 | -0.019, 0.069 | -0.013, -0.134 |
| outside share | 0.148, 0.129 | 0.037, 0.026 | 0.066, -0.028 | 0.162, -0.022 |
| pack weight | 0.150, -0.039 | 0.419, -0.012 | 0.589, 0.094 | 0.376, -0.131 |
| code lines | 0.234 | 0.463 | 0.621 | 0.497 |
| importer count | -0.011 | 0.161 | 0.156 | 0.405 |

- **The rule is stricter than SPEC.md's wording, and the answer is the same under both.** SPEC.md asks for a plain rank correlation that beats the pack's. Plain drift's is below the pack's in all four packages, against fixes and against churn.
- **Placement comes before the fixes.** Each package is measured at one past commit, and fixes and churn are counted after it, following renames. Fix commits are found by whole words in the subject; of 177 subjects read by hand, 8 were not fixes and 9 were too vague to judge.
- **Three extra runs do not change a verdict:** files with no importer scored 0, `TYPE_CHECKING` imports left out, and files deleted before the end left out.
- **httpx and radaway could not test it.** SPEC.md names them beside SuperAGI. httpx has 23 modules in 2 folders, and radaway's history starts on 2026-12-12, too recent to have later fixes to count, so dagster, prefect and conda took their place.
- **Drift does find misplaced files.** Of SuperAGI's ten highest, read by hand, seven are helpers that one tool uses and belong beside it, one is arguable and two are placed on purpose. Such files are not the ones that later need fixing. In dagster the highest values are deep files that the top `__init__.py` re-exports, which the formula cannot tell from misplaced ones.
- **The pack's own ranking is mostly file length.** With length and importer count removed, its correlation with later fixes is between -0.131 and 0.094, and code lines alone rank files better in all four packages. The owner has not ruled on what to do about that.

### 2026-12-13 (placement drift spike): our own code read against our own rules again

The owner asked for parity with our own rules and for every finding of the task checks to be settled before the merge. All first-party Python was read against `.claude/rules/python.md` and `.claude/rules/testing.md`, the older code included.

- **`import-cycle` missed cycles behind a type-checking guard.** It treated everything under an `if` that mentions `TYPE_CHECKING` as guarded, so an import in the `else` or `elif` branch, under `if not TYPE_CHECKING`, under `TYPE_CHECKING or other`, or under a name that only contains the word never counted as a runtime import. Only the branch that a type checker alone reads is guarded now. A regression test holds nine shapes of guard. The spike's numbers did not move: the study, run again on separate clones, gives `harness/placement/results.md` byte for byte.
- **History has a name for "no limit".** A negative commit count already meant the whole history; it is now `WHOLE_HISTORY` in `radaway_history`, and the experiment and the tests use it.
- **A ternary may be returned or yielded.** `python.md` shows `name = a if cond else b`, and our code also has `return a if cond else b` on one line. The owner ruled that this is the same standalone form, so it stays. A ternary inside a call or an f-string is not, and those were rewritten.
- **The pack cannot see most of this.** The scan was clean before the pass. What it found was in the two rule files only: missing blank lines between `if` blocks, a ternary inside a call, arrangement and branching in test bodies, a mutable value type, a test file over 300 lines.

### 2026-12-14 (hidden coupling spike): files that change together without importing each other do not predict fixes

The owner picked hidden coupling as the second spike. `harness/hidden-coupling` measures it, `harness/hidden-coupling/results.md` holds every number, and nothing the plugin ships uses either. A partner of a file is another module that changed in the same commit at least three times; it is hidden when neither file imports the other.

- **Verdict: hidden partners fails.** No package of seven supports it, and its average score is 0.001. The owner approved the rule before any correlation was computed: a package supports a formula when its rank correlation with later fixes, with code lines and past commits removed, is at least 0.10, beats the pack's by at least 0.05, and also beats the pack's on later churn; five of seven packages must support it. No detector, weight or dosimeter change follows.
- **SPEC.md's own wording cannot be told.** SPEC.md calls a pair hidden when no import path joins the two files either way. The owner chose the direct import for the headline and the import path as a formula beside it, unreachable partners. No package supports that one either, but its range still reaches the bar, so the rule does not call it a failure. It is not a pass.

| Formula | What it measures | Verdict | Packages in support | Combined score (95% range) | Combined lead over the pack (95% range) |
| --- | --- | --- | --- | --- | --- |
| hidden partners | number of partners with no direct import either way | fails | 0 of 7 | 0.001 (-0.057 to 0.060) | -0.062 (-0.143 to 0.019) |
| hidden strength | commits shared with hidden partners, divided by the file's past commits | fails | 0 of 7 | -0.019 (-0.075 to 0.037) | -0.082 (-0.162 to -0.003) |
| hidden share | hidden partners divided by all partners | fails | 0 of 7 | -0.070 (-0.124 to -0.015) | -0.133 (-0.211 to -0.055) |
| unreachable partners | number of partners with no chain of imports either way | cannot be told | 0 of 7 | 0.071 (0.012 to 0.131) | 0.008 (-0.073 to 0.089) |

Rank correlation with later fixes, plain and then with code lines and past commits removed:

| Measure | celery (151 files) | pylint (170) | scrapy (161) | sphinx (190) | mitmproxy (223) | matplotlib (145) | SQLAlchemy (232) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hidden partners | 0.417, 0.071 | 0.286, -0.059 | 0.270, 0.019 | 0.312, 0.041 | 0.148, -0.115 | 0.607, 0.048 | 0.350, 0.004 |
| hidden strength | 0.314, 0.059 | 0.242, -0.065 | 0.123, 0.004 | 0.238, 0.007 | 0.018, -0.179 | 0.124, 0.064 | 0.235, -0.021 |
| hidden share | 0.184, -0.052 | 0.215, -0.063 | 0.048, -0.058 | 0.224, 0.037 | 0.073, -0.101 | -0.008, -0.145 | 0.098, -0.108 |
| unreachable partners | 0.365, 0.138 | 0.226, -0.018 | 0.091, 0.037 | 0.181, 0.088 | 0.176, 0.025 | 0.082, 0.217 | 0.028, 0.010 |
| visible partners | 0.420, 0.062 | 0.248, -0.093 | 0.353, 0.084 | 0.312, 0.061 | 0.176, -0.091 | 0.687, 0.208 | 0.450, 0.102 |
| pack weight | 0.548, 0.109 | 0.506, -0.004 | 0.401, -0.051 | 0.290, 0.058 | 0.342, 0.123 | 0.712, 0.197 | 0.420, 0.012 |
| code lines | 0.583 | 0.591 | 0.491 | 0.278 | 0.332 | 0.695 | 0.461 |
| past commits | 0.442 | 0.385 | 0.447 | 0.328 | 0.314 | 0.693 | 0.411 |

- **The plain numbers look like a signal and are not one.** Hidden partners correlates with later fixes in all seven packages, between 0.148 and 0.607. Long files that change often have more partners of every kind and get more fixes; with length and past commits removed, nothing is left.
- **The rule is stricter than SPEC.md's wording, and the answer is the same under both.** SPEC.md asks for a plain rank correlation that beats the pack's on fixes and churn. Hidden partners beats the pack's on fixes in sphinx alone, and on churn nowhere.
- **The packages are new.** celery, pylint, scrapy, sphinx, mitmproxy, matplotlib and SQLAlchemy decide; the placement spike's four, Django and Twisted were measured beside them and do not decide. Of the three SPEC.md names, SuperAGI is among those beside, and httpx and radaway are left out for the reasons in the placement entry above. Only conda's and SuperAGI's hidden partners reach 0.10 there. Of the 324 fix subjects read by hand in the seven, 25 were not fixes and 10 were too vague to judge.
- **Three extra runs do not change a verdict:** every non-test module instead of those with three past commits, `TYPE_CHECKING` imports left out, and files deleted before the end left out.
- **A separate count agrees.** A script that shares no code with the study, except the pack weight it takes from it, repeated the counts, scores, ranges and verdicts. With the same rename detection every number in the seven packages matches, since the correction in the next entry. git and libgit2 disagree on some renames near the 50% similarity line; with git's answer the averages move by at most 0.003 and no verdict changes.
- **Many of the strongest pairs are parallel implementations**, judging by their names: matplotlib's PDF, PS and SVG backends, sphinx's writers, SQLAlchemy's MySQL and PostgreSQL dialects. Others run through an `__init__.py` that re-exports. They do change together; that does not make them the files that need fixes. Of the 35 pairs listed, a chain of imports joins 24.
- **The two spikes share one package.** `harness/study` holds what both need: reading a clone, import links, later fixes, scores, verdicts and report tables. Moving the code changed no byte of the placement report; the correction in the next entry changed one cell.

### 2026-12-14 (hidden coupling review): a renamed file's later history goes to the right file

Pull request 5 was reviewed before the merge. One finding touched the numbers of both spikes, so the counter was corrected, both studies were run again, and the old and the new numbers are given here.

- **The counter kept names it should have dropped.** Later fixes and later churn follow a file through its renames. After a rename the old name still pointed at the renamed file, so a new file that took the old name had its commits counted for the renamed one. The wrong file could also be credited when a file outside the package was renamed onto a measured file's name, or when two renames in one commit shared a name. Every rename in a commit is now resolved against the names held before it, and both names are dropped before the new one is added. The walk over past commits already worked this way.
- **No verdict changes, and no correlation with later fixes changes.** Three things move. They are in `harness/hidden-coupling/results.md` and `harness/placement/results.md`.

| Number | Before | After |
| --- | --- | --- |
| sphinx, hidden partners and later churn, plain and then with code lines and past commits removed | 0.393, -0.109 | 0.400, -0.098 |
| sphinx, pack weight and later churn, the same two | 0.585, -0.114 | 0.587, -0.116 |
| dagster, files deleted before the end commit, in both studies | 2.5% | 2.6% |

- **sphinx's other measures move as little.** No plain or adjusted correlation with later churn moves by more than 0.011 there, and no other package moves at all.
- **The separate count had made the same mistake**, which is why it agreed with the old numbers. With its rename step corrected on its own, it matches every number of the seven deciding packages again.
- **A study refuses two measures with one label.** They used to overwrite each other's score without a word. The study now stops and names the label.

### 2026-12-14 (connascence by distance): skipped before it was built

The owner asked whether connascence weighted by distance was worth a third spike and, on the evidence, ruled to skip it. No connascence score was compared with later fixes or later churn, so this is a judgment of what the test could show and not a failed test. The numbers come from the 13 packages of the two spikes at their measured commits, read by throwaway scripts that are not in the repository.

- **Distance hardly changes the ranking.** `strength * distance` and strength alone order the judged files with a rank correlation of 0.99 to 1.00 in all 13 packages. Even if the part that distance adds correlated with later fixes at 0.2, the score would move by 0.016 to 0.034, and the hidden coupling rule asks for a lead of 0.05. A spike would have judged a count of findings the pack already makes.
- **That count is noisy.** Of 24 instances across modules read by hand, 14 are agreements a developer has to keep in step, 1 is arguable and 9 are coincidences. The four read from `scattered-discriminator` and the four from `repeated-error-mapping` are all coincidences; a wider draw of 12 from each, judged mostly from summaries and locations, found 3 real ones and none. The two supply 31% to 86% of the score in the seven packages that decided hidden coupling. The owner then ruled on both, in the entry below.
- **Three of the nine kinds can be scored.** Name, meaning and algorithm have detectors that record the places that must agree. Position has rules that mark one end only, type and execution order have nothing, and timing, value and identity have at most a hint at one place.
- **Missing data is not the reason.** The seven packages hold 788 instances across modules, and 30% to 70% of their judged files score above zero.
- **What would reopen it:** detectors that record both ends of position and meaning agreements with their values, or the owner naming the count of findings across modules as a hypothesis of its own. Either needs fresh packages, because the pack's scores on the seven are already published.
- **Two definitions below were wrong and are corrected.** Depth was counted in folders, which puts two modules of one folder 0 apart, beside a sentence that said siblings are 2 apart. The owner ruled for 2, so a module counts as a level of its own. The placement spike measured from folder to folder, where those modules are 0 apart, and its numbers stand. Data clumps were called connascence of position, but the detector sorts the parameter names, so what it finds is agreement on name.
- **Test burden comes next, ahead of the shared code map.** The owner named it, and SPEC.md had the map first; no measure that would read the map has passed a gate yet. The ruling approves an investigation and not a build. Its first question is whether the corpora's own test suites run under coverage contexts.

### 2026-12-14 (two noisy detectors): rulings, not built yet

The owner read the reported lines of the 15 sampled `scattered-discriminator` findings and ruled on what the detector is for: constants typed out in many places that should be an enum or a `Literal`. The work waits until after test burden and needs a ticket of its own. Counts are findings across modules in the seven packages that decided hidden coupling, at their measured commits.

- **`scattered-discriminator` counts text only.** Comparisons with `None` and with numbers stop counting. That takes 136 findings to 70, with `__dict__` left out as well. It also loses two findings judged real, matplotlib's `.button` and pylint's `.jobs`, whose values are mostly numbers. A text key looked up in an attribute, such as `'Date' in response.headers`, still counts.
- **An attribute declared as a `Literal` is not reported.** The type checker can already catch a misspelled value there, so declaring the type is a valid fix. Not measured.
- **Attributes of different classes are kept apart.** Today the detector groups by the attribute's name alone, so `arg.value` on a syntax-tree node and `token.value` on a token count together. It does not work out types today, which makes this the largest part of the work. Not measured.
- **Using `__dict__` becomes a rule of its own.** The pack has none.
- **`repeated-error-mapping` counts handlers together only when they raise with the same message.** Today it compares the two exception names and nothing else. Not measured.

### 2026-12-15 (test burden spike): inputs cannot be told

The owner approved an investigation of test burden, not a build, and the first question changed. The plan asked whether the corpora's test suites run under coverage contexts; the owner dropped covering tests as a truth, so the one question is whether a function's inputs predict which functions of a file are fixed later, once its length and branching are set aside. `harness/test-burden` measures it, `harness/test-burden/results.md` holds every number, and nothing the plugin ships uses it. The rule was written and approved before any score was computed, and sits in `harness/test-burden/README.md`.

- **Verdict: inputs cannot be told.** The average score over the seven deciding packages is 0.536, with a 95% range of 0.510 to 0.562. The rule passes at an average of at least 0.55 with the whole range above 0.5, and fails when the whole range is below 0.55. The range is above 0.5 but the average is under 0.55, and the range is not wholly below 0.55, so it is neither. No dosimeter, detector or weight change follows, and nothing is built.
- **The score.** Among pairs of one fixed and one unfixed function in the same file, the share of pairs where the fixed function ranks higher on inputs after code lines and cyclomatic complexity are removed from the ranks. A tie counts half, files weigh by their number of fixed functions, and 0.5 is chance. Inputs are the parameters without `self` or `cls` plus the distinct `self` attributes read. The range comes from leaving out one file at a time.

| Package | Role | Judged functions | Fixed functions | Score (95% range) | Shuffled-label score |
| --- | --- | --- | --- | --- | --- |
| celery | deciding | 2855 | 268 | 0.534 (0.489 to 0.580) | 0.500 |
| pylint | deciding | 1785 | 164 | 0.539 (0.488 to 0.589) | 0.495 |
| scrapy | deciding | 1540 | 89 | 0.538 (0.465 to 0.610) | 0.500 |
| sphinx | deciding | 4348 | 52 | 0.533 (0.437 to 0.628) | 0.497 |
| mitmproxy | deciding | 2567 | 55 | 0.527 (0.434 to 0.620) | 0.503 |
| matplotlib | deciding | 5611 | 338 | 0.545 (0.502 to 0.589) | 0.500 |
| SQLAlchemy | deciding | 9224 | 100 | 0.536 (0.481 to 0.590) | 0.500 |
| SuperAGI | beside | 645 | 80 | 0.482 (0.387 to 0.577) | 0.501 |
| dagster | beside | 8581 | 299 | 0.550 (0.515 to 0.585) | 0.498 |
| prefect | beside | 4411 | 463 | 0.530 (0.491 to 0.570) | 0.500 |
| conda | beside | 2448 | 97 | 0.453 (0.383 to 0.524) | 0.499 |
| django | beside | 8757 | 929 | 0.546 (0.519 to 0.573) | 0.500 |
| twisted | beside | 8706 | 66 | 0.479 (0.395 to 0.562) | 0.501 |

- **All seven deciding packages sit between 0.527 and 0.545.** None passes alone and none is below chance. The shuffled-label scores, the average of 100 shuffles of the fix labels within each file, are all 0.495 to 0.503, so the scoring does not invent a lead. Three packages beside score under 0.5 (SuperAGI 0.482, conda 0.453, Twisted 0.479) and dagster and Django reach 0.550 and 0.546; the packages beside carry no verdict.
- **Formulas beside carry no verdict.** The same score for other measures, on the same pairs:

| Package | parameters alone | self fields alone | SPEC.md's burden in bits | seams |
| --- | --- | --- | --- | --- |
| celery | 0.525 | 0.531 | 0.551 | 0.481 |
| pylint | 0.481 | 0.534 | 0.549 | 0.526 |
| scrapy | 0.456 | 0.586 | 0.521 | 0.512 |
| sphinx | 0.493 | 0.491 | 0.481 | 0.358 |
| mitmproxy | 0.456 | 0.530 | 0.483 | 0.610 |
| matplotlib | 0.530 | 0.542 | 0.551 | 0.488 |
| SQLAlchemy | 0.546 | 0.441 | 0.555 | 0.433 |
| SuperAGI | 0.428 | 0.497 | 0.463 | 0.517 |
| dagster | 0.545 | 0.535 | 0.540 | 0.534 |
| prefect | 0.523 | 0.522 | 0.549 | 0.569 |
| conda | 0.460 | 0.445 | 0.506 | 0.525 |
| django | 0.529 | 0.531 | 0.555 | 0.485 |
| twisted | 0.493 | 0.501 | 0.483 | 0.584 |
| Average of the deciding packages | 0.498 (0.466 to 0.531) | 0.522 (0.496 to 0.549) | 0.527 (0.501 to 0.554) | 0.487 (0.454 to 0.519) |

- **SPEC.md's burden in bits does no better than inputs.** Its average is 0.527 (0.501 to 0.554), under the headline's 0.536. Seams average 0.487, below chance. Parameters alone average 0.498 and self fields alone 0.522, so of the two parts, the self attributes score higher than the signature.
- **The extra run.** Inputs again, with credits of at least half the changed lines: celery 0.540, pylint 0.491, scrapy 0.563, sphinx 0.435, mitmproxy 0.462, matplotlib 0.547, SQLAlchemy 0.568, SuperAGI 0.481, dagster 0.512, prefect 0.553, conda 0.475, django 0.558, twisted 0.482. The average of the deciding packages is 0.515 (0.473 to 0.557). It carries no verdict, and it is lower than the headline, so a stricter credit does not sharpen the signal.
- **Counts agreed with the investigation.** A counts-only run came first, as a gate on the plan's risk R4 that every deciding package's fixed count be within 20% of the investigation's. They were: celery 268 against 255, pylint 164 against 163, scrapy 89 against 100, sphinx 52 against 61, mitmproxy 55 against 57, matplotlib 338 against 307, SQLAlchemy 100 against 97. All 13 packages took 53 minutes, so no package reached the 30-minute blame gate. The full report was produced twice, 47 minutes each, from the same clones, and the two texts are byte-identical.

Rulings and choices made while building it:

- **The share denominator** is the lines added and removed in the package's non-test Python files (owner).
- **The shuffle orders labels by a keyed blake2b hash** of the seed, the word `shuffle` and the file's index, 100 shuffles, and does not use `random.Random`. Ruff flags `random.Random` with S311, and suppressions are banned (owner). A hash with a key gives the same shuffles on every run, which the two byte-identical reports rely on.
- **pygit2 is declared directly** in `harness/test-burden` (owner, `uv add`).
- **Where a function starts and what it owns.** A span starts at its first decorator. Nested `def` lines, branches and `self` reads count for the nested def only. A classmethod's `cls.x` counts as a self field, and a nested def inherits the outer receiver unless it shadows it. A blame-traced line outside every measured function falls to credit by name (the primary's choices, told to the owner).
- **Residualizing happens within a file, on ranks.** Files of three functions or fewer tie at 0.5, since too little remains to rank (the primary's choice).
- **The hidden inputs of the burden in bits** count 1 bit per kind from a fixed standard-library list; seams are CapWords calls plus input and output calls, distinct by callee text; unknown types and enums count 2; a module global is a `global` declaration or a read of a module-level name that is not ALL_CAPS (owner, with the rest the primary's choices; the NPATH mapping is in `task-09.md`).
- **Two detector false positives were fixed on this branch**, not on a ticket of their own (owner). `tramp-parameters` looked up a callee by its bare name across modules, so unrelated functions of the same name matched. `constant-dependencies` counted importers by bare constant name, so three different `STUDY` constants added up to one constant imported by three modules. Both now follow the name to the module that defines it, including a re-exported constant, an assigned name and an aliased re-export. The owner then had `BURDEN_STUDY` renamed back to `STUDY`.
- **The nine pinned packages moved** from `harness/hidden-coupling` into `radaway_study.pinned`, so the two studies read one list (the primary's call, made without asking; the owner kept it). Plan invariant I2 was amended to allow the radengine changes and this move.
- **Shared score-test builders go to `radaway_testkit`** (`burden.py`), which now depends on `radaway-test-burden` (owner). A builder counts as shared when two test files reach it, directly or through another shared builder. The runner's package lists are injected, never monkeypatched. The study value is a frozen struct with empty defaults plus a named constant holding the real lists, as hidden coupling's `CouplingStudy` does.
- **The placebo test runs 15 shuffles** and takes 31 seconds of its 60.

What it does not show:

- **It says nothing about the tests' quality.** It never looks at a test. Covering tests were dropped as a truth, so whether a function is covered, by how many tests or how well is unmeasured.
- **It does not show that inputs cause fixes**, and a lead of 0.536 cannot be told from chance by this rule. A pass would have shown prediction only.
- **The larger formulas are not tested.** SPEC.md's burden in bits, with paths, conditions and a hidden-input domain, ran beside the headline and carries no verdict; its range reaches 0.554 and its average is 0.527.
- **What follows is the owner's to name.** Nothing here chooses between a bigger corpus, another truth, or leaving test burden.

### 2026-12-19 (two noisy detectors): built as ruled, with the recount

The rulings of 2026-12-14 are built, and `idiom-object-storage` is new. The 2026-12-14 entry stays as written; this one says what the code does now. Counts are findings across modules in the seven packages that decided hidden coupling, at their measured commits.

- **`scattered-discriminator` counts text comparisons only.** A text key with `in` still counts. Text-only gives 89 findings, 71 of them with sites in two or more files, where the 2026-12-14 entry said 70.
- **It groups by the receiver's class when the declared-type index resolves it, and by attribute name when it does not.** Class-aware gives 88 findings, 65 across modules. The receiver resolved to a class for 109 of 943 sightings at HEAD, 12%, so most groups still fall back to the name.
- **It skips a field declared `Literal` in its class, directly or through a same-module `type X = Literal[...]` alias, and reads that declaration through the class's bases.** Literal-skip gives 88 and 65, the same as class-aware: no finding in these seven packages is on such a field. The skip is pinned by the fixtures, not by this corpus. The rules that bound the skip follow.
- **An untyped read merged into a Literal field's class is still reported.** This is the owner's ruling: the same field compared through an untyped receiver is still reported (`.mightymodels/noisy-detectors/plan.md:59`). The skip looks only at sightings already typed when it runs, so an untyped read joins the class afterwards and is reported with it. Pinned by `test_scattered_discriminator_literals.py::test_untyped_reads_merged_into_a_literal_field_are_reported_without_the_typed_read`.
- **Nested functions are typed in their own scope.** An untyped parameter of an inner function does not take the type of a local in the enclosing function (`test_scattered_discriminator_types.py::test_an_untyped_inner_parameter_does_not_take_an_outer_local_type`). Untyped reads join the only class that types the attribute (`test_scattered_discriminator_types.py::test_untyped_receivers_join_the_only_class_that_owns_the_attribute`), and stay apart when two classes own it (`test_scattered_discriminator_types.py::test_untyped_receivers_stay_apart_when_two_classes_own_the_attribute`).
- **The Literal filter runs before the join.** `list_free_sightings` drops a typed sighting whose owner declares the field as a Literal (`detectors/discriminator.py:210`), and only then `join_sole_owner` gives the untyped reads the sole owner (`detectors/discriminator.py:211`). An untyped read has no owner when the filter runs, so the filter keeps it.
- **Literal fields are read through bases in Python resolution order.** `read_literal_lineage` (`corpus/literals.py:132`) walks the C3 order (`resolve_order` at `corpus/literals.py:103`, merged by `merge_orders` at `corpus/literals.py:89`), and the first class in that order that annotates the field decides whether it is a Literal. A subclass that redeclares the Literal as text is reported even under a diamond (`test_scattered_discriminator_types.py::test_a_first_base_redeclaring_the_literal_as_text_is_reported_in_a_diamond`). A class whose resolution order cannot be built has no Literal fields (`test_scattered_discriminator_types.py::test_a_class_with_an_unbuildable_resolution_order_has_no_literal_fields`).
- **Ambiguous base names count for nothing.** A base name that more than one class carries resolves to no class (`pick_class` at `corpus/declared.py:142`), so it contributes no Literal field (`test_scattered_discriminator_literals.py::test_a_base_name_shared_by_two_classes_contributes_no_literal_field`), and two classes of one name never lend fields to each other (`test_scattered_discriminator_literals.py::test_two_classes_of_one_name_never_lend_literal_fields_to_each_other`).
- **The detector reports 7 sites on the billing eval's code.** Run over the Python files that `evals/ex3-review-is-not-treatment-plan/fixture.sh` writes, `bin/radaway-detect --only scattered-discriminator` reports `Order.status is switched on at 7 sites in 3 files`, over `src/billing/invoices.py`, `orders.py` and `refunds.py`. That is the line the fixture's report quotes at `fixture.sh:191`. The eval itself needs a logged-in `claude` and was not run.
- **`repeated-error-mapping` groups handlers by the exception pair and the raise's argument text, and leaves the `from` cause out.** It gives 38 findings, 14 across modules, where the exception pair alone gave 70 and 46.
- **`idiom-object-storage` is a rule of its own.** It flags `obj.__dict__` and `vars(obj)`, and not a bare `vars()`. It hits 370 times in the seven packages at HEAD.
- **Where the fixtures live is the owner's ruling.** Packcheck runs detectors only on `smells`, `relational/shop` and `relational/tests`, so the quiet detector cases live in `smells/round_seven.py`, which both detectors and rules scan. `clean/clean_round_seven.py` keeps only the rule-side clean cases.
- **How the recount was made.** A throwaway script ran each detector state on blobless clones of the seven packages at their pinned commits, with each state's source extracted by `git archive`. The states are main, same-message, text-only, class-aware and literal-skip.

| Detector | main | same-message | text-only | class-aware | literal-skip |
| --- | ---: | ---: | ---: | ---: | ---: |
| `scattered-discriminator` | 174 (136) | 174 (136) | 89 (71) | 88 (65) | 88 (65) |
| `repeated-error-mapping` | 70 (46) | 38 (14) | 38 (14) | 38 (14) | 38 (14) |

Each cell is findings, with the findings that have sites in two or more files in brackets.

### 2026-12-20 (two noisy detectors): review fixes and rulings

The review of the 2026-12-19 entry found its test cites out of date, and two owner rulings and some rulings of the review to record. Where this entry says otherwise, it supersedes the 2026-12-19 entry; the rest of that entry stands.

- **Owner ruling: `scattered-discriminator` groups by the declaring class.** A typed receiver's sightings group under the class that declares the attribute in the receiver's resolution order, so the 2026-12-19 phrase "by the receiver's class" is superseded. When no class in that order annotates the attribute, the group stays under the receiver's own class (`test_scattered_discriminator_types.py::test_an_attribute_no_class_annotates_groups_under_the_receivers_class`). A hierarchy groups under the declaring class (`test_scattered_discriminator_types.py::test_receivers_across_a_class_hierarchy_group_under_the_declaring_class`).
- **Owner ruling: unions with None and old-style aliases count as Literal.** `Literal[...] | None`, `None | Literal[...]`, `Optional[Literal[...]]`, `X = Literal[...]` and `X: TypeAlias = Literal[...]` all make the field a Literal, so it is skipped (`test_scattered_discriminator_literals.py::test_a_literal_joined_with_none_through_typed_receivers_is_not_reported` and `test_scattered_discriminator_literals.py::test_an_old_style_literal_alias_through_typed_receivers_is_not_reported`).
- **Ruling of the review: a union counts as Literal only when every member other than `None` is a Literal.** `Literal['open'] | str` and `str | None` are still reported (`test_scattered_discriminator_literals.py::test_a_field_with_an_open_value_set_through_typed_receivers_is_reported`), and an alias value gets the same member check (`test_scattered_discriminator_literals.py::test_an_alias_joining_a_literal_with_text_leaves_the_field_reported`). Imported aliases stay out, since the module does not bind them (`test_scattered_discriminator_literals.py::test_an_alias_not_bound_in_the_module_leaves_the_field_reported`).
- **Module splits.** `ScatteredDiscriminator` moved from `detectors/coupling.py` to `detectors/discriminator.py` (commit a3c5460). Literal field reading and class-order reading moved from `corpus/declared.py` to `corpus/literals.py` (commit e2280ce). The scattered-discriminator tests split into `test_scattered_discriminator.py` and `test_scattered_discriminator_types.py` (commit 0f9aca1). The builders the two test modules share live in `radaway_testkit.corpora`: `build_indexed_corpus`, `SITES_REPORTED`, `SITES_QUIET`, `build_order_checks` and `find_in`.
- **Cites.** The tests cited in the 2026-12-19 entry are now cited by file and test name, not by line. Its code cites now point to where the code lives: `detectors/discriminator.py:210` and `:211` for the Literal filter and the sole-owner join, `corpus/literals.py:89`, `:103` and `:132` for `merge_orders`, `resolve_order` and `read_literal_lineage`, and `corpus/declared.py:142` for `pick_class`.
- **Test count.** `uv run pytest -q --collect-only` collects 798 tests on this branch, not 789. The Status section and SPEC.md now say 798, the 796 of the earlier count plus the two chained-alias tests that `1be7cc9` added. The recount table above was measured before these rulings and was not measured again, so its class-aware row still reflects grouping by the receiver's class.
- **Size.** No first-party Python file is over 300 lines. The largest are `harness/test-burden/src/radaway_test_burden/burden.py` at 300 and `packages/radengine/src/radaway_radengine/detectors/tramps.py` at 299, checked with `fd` over every first-party Python path.
- **Enum-member match cases are not counted, on purpose.** `case Color.RED:` is a value pattern on an enum member, not a text constant, so `read_matched` (`detectors/discriminator.py:86`) skips it (`test_scattered_discriminator.py::test_a_match_on_enum_members_is_not_reported`). The detector is for text constants typed out in many places that should become an enum or a `Literal`, the purpose ruling of the 2026-12-14 entry, and a match on enum members already uses the enum. The text-only ruling of that entry is what keeps them out.
- **A chained Literal alias binds every target name.** In `Status = State = Literal['open', 'closed']` both `Status` and `State` are Literal aliases, because `list_alias_targets` (`corpus/literals.py:32`) returns every target of an assignment, so a field annotated with either name is skipped (`test_scattered_discriminator_literals.py::test_a_chained_literal_alias_through_typed_receivers_is_not_reported_under_either_name`). A chained alias of text, `Status = State = str`, leaves the field reported under either name (`test_scattered_discriminator_literals.py::test_a_chained_alias_of_text_leaves_the_field_reported_under_either_name`).
- **Doses measured again after the merge.** `bin/radaway-dosimeter` at a149aee reads httpx 0.29.0 at 13.08 Gy alone and 7.02 Gy with its tests, and SuperAGI (c3c1982) at 18.83 Gy and 14.15 Gy; the same command at 8ff9815 gives the 13.07, 7.01, 18.81 and 14.13 of the 2026-12-13 table. On httpx the rise is the new `idiom-object-storage` rule (law-of-demeter 151 to 157), less a smaller `repeated-error-mapping` weight (dry 171 to 166); `scattered-discriminator` still reports one finding there, now named `URL.scheme`. README.md and SPEC.md quote the new figures.

### 2026-12-20 (test burden): left

The owner left test burden on 2026-12-20. The earlier entries stay as written; this one says what is true now and supersedes the passages named below.

- **The ruling.** Test burden is left, with no second attempt. The 2026-12-15 spike stands: inputs cannot be told, with an average of 0.536 over the seven deciding packages and a 95% leave-one-file-out range of 0.510 to 0.562. The result was neither a pass nor a fail, so no rule built on the measure ships.
- **Why not a bigger corpus.** It can hardly pass, since the seven average 0.536 against a pass line of 0.55. A clean fail would need about 17 unseen packages, because the six packages already scored beside the seven would pull the average down to about 0.522 if counted. Choosing packages after seeing their scores would contaminate the rule.
- **Why not covering tests.** It answers a new question with a new truth, not the old one. It carries the setup cost that dropped it from the first attempt, running each corpus suite under coverage, made worse by 2024-era dependencies. matplotlib and SQLAlchemy may never build, which would leave fewer than seven deciding packages.
- **What this supersedes.** The 2026-12-14 entry's 'Test burden comes next, ahead of the shared code map' and its 'The work waits until after test burden' are no longer true, and the scattered-discriminator wait on test burden is over (built 2026-12-19). The 2026-12-15 entry's 'What follows is the owner's to name' no longer names test burden as open. The planned test-burden section and 'Where to start' now say test burden was left here.
- **harness/test-burden stays as history.** Nothing the plugin ships uses it: no file under `packages/`, `bin/`, `skills/`, `agents/` or `hooks/` imports it. `radaway_testkit`'s `burden.py` still depends on `radaway-test-burden` as development-only support, and that edge is unchanged.

### 2026-12-31 (feedback from a large codebase): what the dose counts, and four noisy rules

A session on a large codebase judged about 70 of 786 findings wrong and sent five requests. Each claim was checked against the code first, and all five held. Where this entry says otherwise, it supersedes the older ones.

What the dose counts:

- **A line is charged once, for its heaviest finding.** Several findings on one line usually go with one fix, and summing them rewarded clearing cheap repeats. `weight`, `by_kind` and `by_principle` come from the charged findings. `findings` and `items` keep every finding with its own weight, so a report or the liquidator can still see that one is gone. Findings about a whole file sit on line 1 by convention and have nothing to do with each other, so line 1 is exempt and all of them are charged.
- **Files that only pass names on are left out of the code lines.** A file with only imports, a docstring and `__all__`, also under an `if`, holds almost nothing a rule can hit, so it diluted the dose. When a scope holds only such files, their lines count, so the division still works.
- **Owner ruling: tests count both ways.** `--tests` added the tests' lines to the divisor but scanned only the package with the rules. Tests now count with their lines and their rule hits. The rejected option was to leave tests out of both. Test files nested inside the package are read once.
- **Side effect, accepted with the ruling.** A survey now lists the rule hits in tests: 1,345 findings on httpx instead of 659. They have no fallout, so they can rank above findings in the package.
- **Readings saved before this change do not compare with readings taken after it.** Take a new baseline.

Rules and detectors:

- **`import-cycle` checks the import graph.** It reported every project import inside a function as a possible cycle. It now reports one only when the same import at the top of the module would close a cycle, counting the parent packages Python loads on the way. Two such imports that close a cycle only together are each reported as closing none; a scan after moving the first one catches the second.
- **Owner ruling: the rest are `hidden-import`.** A new detector, the 29th, with weight 1 under `kiss`. The owner picked the name.
- **Owner ruling: `verbs` in `config.json`.** A list of verbs `name-missing-verb` also accepts. It adds up across the three settings layers like the other lists. `follow`, `upsert`, `hold`, `interpret` and `forget` joined the built-in list.
- **Owner ruling: `idiom-empty-keyword-arguments` skips `None`.** This reverses the 2026-12-12 ruling that kept it firing, because `None` often means "no limit". `''`, `0` and empty containers still fire.
- **Owner ruling: `idiom-manual-grouping` also flags `setdefault`.** `groups.setdefault(key, []).append(item)` in a loop groups by hand as much as `groups[key].append(item)` does. Our own `build_class_lineage` did it and now uses `group_pairs`.
- **`flow-time-compare` skips `is None` and `Model.column`.** A None test reads no clock, and a comparison on a class attribute builds a query.

Counts before and after, on the packages without their tests:

| Package | `import-cycle` before | `import-cycle` after | `hidden-import` |
| --- | --- | --- | --- |
| pytest (`_pytest`) | 50 | 16 | 32 |
| cyclopts | 75 | 39 | 36 |
| hypothesis | 66 | 47 | 14 |
| rich | 42 | 32 | 10 |
| SuperAGI | 18 | 11 | 7 |
| mdformat | 2 | 0 | 2 |
| httpx | 1 | 1 | 0 |

The sums are lower where one import line used to be reported twice (hypothesis) and where an import only names submodules, which no longer counts as an import of the package itself (pytest: one cycle and one import inside a function). Other rules: `flow-time-compare` went from 18 to 5 on rich and from 38 to 25 on hypothesis; `idiom-empty-keyword-arguments` from 21 to 14 on pytest; `idiom-manual-grouping` from 2 to 10 on cyclopts, 17 to 23 on hypothesis and 2 to 4 on pytest.

Doses before (a149aee) and after, in grays:

| Code | Alone, before | Alone, after | With tests, before | With tests, after |
| --- | --- | --- | --- | --- |
| httpx 0.29.0 | 13.08 | 9.26 | 7.02 | 10.4 |
| SuperAGI c3c1982 | 18.83 | 13.88 | 14.15 | 11.86 |
| radaway `packages/*/src` | 0.02 | 0.02 | 0.0 | 0.0 |

radaway alone reads 0.02 and not 0.0 because of one `dead-flexibility` finding in `packages/history/src/radaway_history/store.py`, whose option only the tests set. With the tests in scope, as the self-check reads it, it is gone.

### 2026-12-31 (the idiom rules against the Python docs)

Ten `python-agent-tools:peptalk` agents checked what the idiom rules advise against the Python 3.14 documentation, and the pack ran over seven packages as installed or cloned (pytest, cyclopts, hypothesis, mdformat, rich, httpx and SuperAGI, 200,714 lines). The owner ruled on the exact lines. Where this entry says otherwise, it supersedes the one above.

- **Owner ruling: `flow-time-compare` reports wall-clock reads only.** It fires when a comparison contains `datetime.now`, `utcnow` or `today`, `date.today`, `time.time` or `time.time_ns`. It used to match names such as `_at` and `_time`, which also name counters (`_next_optimise_at`), and `time.monotonic()`, which its own note recommended. The docs say that only the difference between two monotonic readings is valid, so comparing one with a deadline built from another is sound. A wall-clock value stored in a variable first is missed.
- **Owner ruling: `flow-check-then-use` fires only when the checked path is used.** The same path has to be opened, read, written, listed, copied, created, moved, deleted or passed to `stat`, in the condition, in a branch or below the `if` in the same block. `if path.is_file(): return path.parent` is no race. A use inside another function, or of `str(path)`, is missed.
- **Owner ruling: `idiom-low-level` skips what pathlib cannot do.** `normpath`, `normcase`, `expandvars`, `commonpath`, `commonprefix`, `samestat` and `sameopenfile` have no counterpart in the pathlib docs. `while len(a) < len(b)` is no index loop and is skipped too.
- **Owner ruling: `idiom-string-gymnastics` also flags a prefix or suffix cut off by hand.** `startswith` or `endswith` in the condition and a slice of the same text in the branch, which `removeprefix` and `removesuffix` do. Ruff's FURB188 found none of these lines. A tuple of prefixes is skipped, because `removeprefix` takes one string. The rule does not compare the length of the slice with the length of the prefix.
- **Owner ruling: these stay reported.** `if item is not None` filters, `sum(1 for item in items)` without a condition, `for item in list(items)` when the body changes `items`, and string keys on a call result (`response.json()['message']`).
- **Notes corrected where the docs disagree.** `max` returns the first of tied items and `sorted(...)[-1]` the last; `groupby` yields pairs whose groups can be read only once; `enumerate` over a window needs `islice` over `enumerate(items)` to keep the index. `idiom-count-with-ones` and `idiom-needless-copy` now also say what to do in the cases the owner kept.
- **Not added.** `itertools.pairwise`, `datetime.utcnow` and a tuple for `startswith`: ruff reports every line found (RUF007, DTZ003, PIE810). `itertools.batched`: it returns tuples, and most of the 8 lines cut text or bytes.

Hits before and after over the seven packages:

| Rule | Before | After |
| --- | --- | --- |
| `flow-check-then-use` | 85 | 23 |
| `flow-time-compare` | 39 | 7 |
| `idiom-low-level` | 150 | 137 |
| `idiom-string-gymnastics` | 64 | 91 |

Doses now, in grays: httpx 9.31 alone and 10.4 with tests, SuperAGI 13.84 and 11.82, radaway 0.02 and 0.0.

### 2026-12-31 (what the standard library already does)

Thirteen `python-agent-tools:peptalk` agents listed, module by module, the hand-written code each standard library function replaces. A syntax tree counter then looked for about 110 of those patterns in 18 projects that stopped at Python 3.8 or earlier (872,900 lines) and in the seven newer packages of the entry above. What ruff already reports was dropped, and the owner ruled on the exact lines of the rest.

- **Owner ruling: 14 new rules, named after the smell, under the prefix `stdlib-`.** They live in `rules/python/stdlib.yml`. The severities were announced, not ruled on: warning for the four that can go wrong or never run, info for the other ten.
- **Owner ruling: `idiom-string-gymnastics` grows by two forms.** It reports a text cut at the index `find` or `index` returned, because `find` returns -1 for a missing text and the slice then drops the last character. It also reports `find` compared with -1 or 0. A slice with a search at both ends is skipped. A list cut at `.index(...)` is reported too, because the type is not visible.
- **`stdlib-copy-then-update` recommends `{**first, **second}`, not `first | second`.** The owner approved the rule with `|` as the fix. `collection-operator` reports `|` on collections, so that advice would have traded one finding for another. Unpacking also takes any mapping.
- **What the rules skip.** `stdlib-elapsed-wall-clock` needs the start to come from `time.time()` in the same file, so a stored timestamp or a fixed offset is quiet. `stdlib-dollar-anchor` reports only a match used as yes or no, and skips `re.MULTILINE` and a top-level `|`. `stdlib-bare-wrapper` needs `*args` passed on to the first parameter of the outer function. `stdlib-dead-import-fallback` knows a fixed list of modules that every supported Python has on every platform, and leaves out names added since 3.11 or since removed. `stdlib-errno-compare` knows only the numbers that have an exception class. `stdlib-hand-cached-property` takes only `if self._x is None`, one assignment and the return, without a setter or `__slots__`. `stdlib-ordered-dict` skips a file that calls `move_to_end` or `popitem(last=...)`; equality that depends on the order is missed. `stdlib-match-then-if` skips a match that is read after the `if`.
- **Not added, as a matter of taste.** An assignment expression after any call (1,483 lines), `match` for a chain of comparisons or `isinstance` checks (250) and `itertools.product` (110).
- **Not added, because `flow-single-if-loop` reports them.** First-match loops and ordered de-duplication.
- **Our own code.** `read_passed_arguments` in `packages/radengine` merged by copy and update, and `mark_line` in `packages/instructions` tested two matches on the next line. Both are fixed.

Hits, with the number of projects among the 18 that have at least one:

| Rule | Severity | 18 old projects | Seven newer packages |
| --- | --- | --- | --- |
| `stdlib-match-then-if` | info | 154 in 9 | 4 |
| `stdlib-elapsed-wall-clock` | warning | 87 in 11 | 1 |
| `stdlib-ordered-dict` | info | 84 in 10 | 0 |
| `stdlib-copy-then-update` | info | 68 in 6 | 2 |
| `stdlib-json-through-string` | info | 40 in 10 | 1 |
| `stdlib-strptime-iso` | info | 33 in 4 | 2 |
| `stdlib-dead-import-fallback` | warning | 30 in 7 | 1 |
| `stdlib-exc-info-index` | info | 22 in 4 | 3 |
| `stdlib-dollar-anchor` | warning | 21 in 4 | 3 |
| `stdlib-errno-compare` | info | 17 in 3 | 0 |
| `stdlib-popen-communicate` | info | 15 in 8 | 0 |
| `stdlib-bare-wrapper` | warning | 14 in 7 | 0 |
| `stdlib-logged-format-exc` | info | 12 in 5 | 0 |
| `stdlib-hand-cached-property` | info | 5 in 4 | 1 |
| `idiom-string-gymnastics`, new forms only | warning | 48 | 8 |

Doses now, in grays: httpx 9.31 alone and 10.4 with tests, SuperAGI 13.87 and 11.85, radaway 0.02 and 0.0.

### 2027-01-01 (values stored to be tested, merged dicts and field copies)

The owner showed three pieces of our own code the pack was silent about: a dict built from three unpacked ones, a function that copied nine of ten fields by hand, and a call stored on one line and tested on the next. The owner ruled on the scope, the thresholds and the names.

- **Owner ruling: `stdlib-assign-then-if` replaces `stdlib-match-then-if`.** It covers any call or `await`, not only a regex match, when the next statement is an `if` on that name alone: `name`, `not name`, `is None` or `is not None`. A name read again after the `if` is reported too. This reverses "an assignment expression after any call" under "Not added" in the entry above. A statement over 70 characters is skipped, because the joined line gets too long, and so is an `if` that assigns the name again, which is a default.
- **ty decides the form of the fix, not whether there is one.** `truthiness-test-of-none-union` refuses `if not (chosen := pick(...))` on `str | None` and accepts `if (chosen := pick(...)) is None`. The rule's note gives both.
- **Owner ruling: `stdlib-unpacked-merge` reports a dict built only from three or more unpacked ones.** The fix is `dict(ChainMap(last, middle, first))`: the first mapping wins in a `ChainMap`, so the order is reversed. The result has the same items in the same order. Two unpacked dicts stay the advice of `stdlib-copy-then-update`, and a dict with keys of its own is skipped.
- **Owner ruling: `field-by-field-copy` is a detector, with `limits.copied_fields` (3).** It reports a function whose last statement returns a new object or a dict, when at least that many fields, and at least half of all, are `name=source.name` or `name=source['name']` from one source. Only the last `return` is read, so an object built first and returned by name is missed.
- **Our own code.** 23 stored calls, one merged dict and ten field copies are fixed. `msgspec.convert(source, Target, from_attributes=True)` does most of the copies. It takes about 2.3 µs against 0.3 µs by hand, and none of these functions runs in a hot loop. `convert_item`, `build_finding` and the class `Placement` are gone.
- **Known overlap with `dense-line`.** In 95 of the 2,324 lines found, joining the two lines puts more than four expressions on one, often for a query chain or a lambda. There the call belongs in a function of its own.

Hits over the 25 projects of the entry above, with the number of projects that have at least one:

| Name | Severity or weight | 18 old projects | Seven newer packages |
| --- | --- | --- | --- |
| `stdlib-assign-then-if` | info | 1,978 in 17 | 346 in 7 |
| `stdlib-unpacked-merge` | info | 1 in 1 | 1 in 1 |
| `field-by-field-copy` | 2 | 21 in 7 | 31 in 4 |

youtube-dl alone has 1,274 of the stored calls. The rule reports 2.7 lines per thousand, under the noise limit of 5.

Doses now, in grays: httpx 9.39 alone and 10.45 with tests, SuperAGI 14.13 and 12.04, radaway 0.02 and 0.0.

### 2027-01-01 (Python only): no support for other languages

**Owner ruling: radaway reads Python and nothing else.** Every rule and detector already did. This removes the parts that were ready for more, and supersedes "Rules per language" of 2026-12-12 (later).

- **The lint catalog asks ruff only.** `eslint-rules` is gone, and with it the only use of `node`. `rules-to-linter` leaves an instruction about another language in its file, as "stays".
- **A rule of the user's own for another language is refused.** ast-grep would run it, but radaway would weigh its hits against Python lines only. The scan stops with the rule's id and language.
- **The pack's rules sit in `rules/`,** without a folder per language. Rules are still read recursively, so a user's `rules/python/ID.yml` keeps working.
- **`wasteland-physician` names files in another language** and leaves them out of the review. It used to write queries for them by hand.

### 2027-01-01 (one core, one cli): two packages and seven commands

Nine shipped packages became two, eight launchers became one, and 18 commands became seven. Entries before this one keep the names that were true when they were written.

**Owner ruling: one core package and one for the command line.** `packages/core` holds the work, `packages/cli` the arguments, the printing and the exit codes. Only the cli depends on cyclopts. The plugin still ships as one install, so the nine packages never gave a user a smaller one; they gave us nine `pyproject.toml` files and imports between packages that nothing kept in order.

**Owner ruling: the core is layered as `source`, `checks`, `measures`, beside `report`, `settings` and `instructions`.** The first merge kept the nine old package names as folders, and the owner called that layout uncohesive. The folders now follow the order of the calculation: read the code, find and price the debt, measure it, write it down. `tests/plugin/layers` fails when a layer imports one above it, or when the core imports cyclopts or the cli.

**Rules and detectors are one thing to a user.** `checks/selection.py` joins them in a `CheckSet`, so `--only` takes the name of either, `--list` lists both, and no command asks which engine finds what.

**Owner ruling: one `radaway` command, with "less command verbs and more flags".** The old launchers are gone and have no aliases.

| Before | Now |
| --- | --- |
| `radaway-astgrep scan`, `radaway-detect`, `radaway-dosimeter` | `radaway check PATHS` |
| `radaway-fallout` | `radaway check PATHS --fallout` |
| `radaway-hotspots` | `radaway check PATHS --history COMMITS` |
| `radaway-packcheck noise` | `radaway check PATHS --noise LIMIT` |
| `radaway-astgrep query` | `radaway query` |
| `radaway-instructions` with its two subcommands | `radaway instructions` |
| `radaway-report judge` and `survey`, then `open` | `radaway report open`, with `--kind survey` for a whole package |
| `radaway-report decide`, `record`, `verify` | `radaway report decide`, `record`, `verify` |
| `radaway-report reread`, `show` | gone: `verify` reads the code again, and `report.md` is the view |
| `radaway-packcheck expect` | `make pack.expected`, in `harness/testkit`, because only this repository has those fixtures |

- **Findings never change the exit code of `check`.** 0 is done, 1 is a failure or a check over `--noise`, and 2 is wrong arguments, a missing path included.
- **Something new to measure becomes a flag on `check`,** not a command.
- **Skills and agents are held to the real command line.** A component test reads every command and every flag they name and fails on one that does not exist.

**Files of two folders with one name are told apart.** A file was named from its root's parent, so `packages/core/tests/conftest.py` and `packages/cli/tests/conftest.py` were both `tests/conftest.py`. A detector finding in the second was reported in the first, and fallout lent the fixtures of one folder to the tests of the other. `open_source_roots` in `source/files.py` now names every file from the nearest folder the roots share when two of them have one name. Modules keep their names, so two modules with the same name still count as one in the import graph.

**Owner ruling: the experiments share one package.** `harness/study` holds `placement`, `hidden_coupling` and `test_burden`. Nothing shipped uses it.

**ast-grep stays.** 81 of the 111 checks are ast-grep rules. A user's own rule is a YAML file, and `detect-slop` writes and proves one without writing Python. The rules could be rewritten over `ast`, but each would become code of ours, and `radaway query` would have no pattern language.

### 2027-01-01 (survey ranking): the heaviest findings come first

**Owner ruling: a survey sorts by weight, then puts the lowest fallout first among equals.** It used to sort by weight divided by fallout. Code outside a function, and all code in tests, has no fallout and counted as 1, while the median function counts 12 in httpx and 15 in SuperAGI. So everything without a fallout came before nearly everything with one.

| Top 100 | In functions | Outside | In tests | Errors | First error in a function |
| --- | --- | --- | --- | --- | --- |
| httpx (1,358 findings), before | 0 | 21 | 79 | 65 | rank 898 |
| httpx, now | 17 | 11 | 72 | 72 | rank 1 |
| SuperAGI (2,868 findings), before | 0 | 86 | 14 | 18 | rank 705 |
| SuperAGI, now | 54 | 33 | 13 | 48 | rank 1 |

- **Code without a fallout counts the package's median,** so it stands among its equals and not before them.
- **Not taken: the old formula with the median filled in.** Two-line functions with findings of weight 3 then fill the top: 83 of the first 100 in SuperAGI, with 3 errors.

## Planned, not built

Recorded 2026-12-12 at the owner's request. Nothing here is implemented; each item names what it replaces and what has to be checked first.

### Dependencies

| Dependency | Replaces | Gain | Check first |
| --- | --- | --- | --- |
| libcst | fallout's name resolution (`resolve.py`, the import tables, receiver guessing, `read_tail_name`), the hand-built parent map, the mutation index in `bodies.py` | qualified and fully qualified names from scope analysis instead of guesses, so fewer ambiguous references; the liquidator could apply fixes as codemods that keep formatting | speed: a concrete tree with metadata is much slower than `ast`, so only fallout and the fixer move, not every detector |
| grimp | the import-cycle detector's graph building and `read_import_targets` | a Rust-built import graph that already separates TYPE_CHECKING imports and reports each import's line | it builds graphs from importable package names; radaway scans folders that may not be importable |
| coverage contexts (pytest-cov `--cov-context=test`) | nothing; a second, measured fallout mode | which test ran which line, measured, instead of resolved statically | it runs the user's suite, so it can only be opt-in |

Not taken: networkx (the graphs are small and `walk_reachable` plus `graphlib` cover them), GitPython and pydriller (they wrap the same subprocess calls), radon (ruff covers complexity), rich (the output is JSON for agents).

### Test burden: how hard a function is to test, as a number

Today a detector answers yes or no against a limit. The proposal is a measure per function that estimates how many tests it needs and how much setup each one costs, computed from Python syntax alone.

Parts, each from the syntax tree:

- **Paths.** Cyclomatic complexity is the number of basis paths, the floor for branch coverage. NPATH (Nejmeh, 1988) multiplies across sequential statements and adds across branches, counting each loop as zero or more iterations; it is the ceiling for path coverage. Report NPATH as `log2`, bits of path entropy, because it grows exponentially.
- **Conditions.** A decision with `n` boolean conditions needs at least `n + 1` tests for MC/DC; summed over decisions.
- **Input domain.** The product, over parameters, of a partition count per type: `bool` 2, `Literal` or enum `k`, optional `+1`, collections 3 (empty, one, many), numbers 3 (negative, zero, positive), strings 2 (empty, not), unannotated 2. The exhaustive ceiling is the product; the pairwise floor is the product of the two largest domains. Reported in bits.
- **Hidden inputs.** What the function reads that is not in its signature: the clock, randomness, the environment, the filesystem, the network, module globals, and `self` fields (the instance's state space, the product of its field partitions). Each one widens the domain and needs a seam.
- **Seams.** Collaborators built inside the function and every input/output call: each one is a fake or a patch a test has to supply.
- **Observability.** What a test can assert on: the return value, mutated arguments, side effects only. A function that returns nothing and only acts is harder to check.

Combined:

- `minimum tests = max(cyclomatic, sum of MC/DC n + 1, pairwise floor)`
- `burden (bits) = log2(NPATH) + log2(input domain) + log2(hidden domain)`
- `setup = seams`, reported beside the burden rather than folded into it, since one fake shared by every test costs once
- adequacy from fallout: `min(1, direct tests / minimum tests)`
- risk in the CRAP form (Savoia), complexity squared times the untested share cubed, plus complexity: `burden^2 * (1 - adequacy)^3 + burden`
- hotspot: risk times churn from `history`

Thresholds relative to the code being read, not fixed: flag a function in the top decile of its package (`statistics.quantiles`) or more than three median absolute deviations above the median (`statistics.median`). A fixed limit stays only as a floor. This is where the `statistics` module earns its place.

The gate first planned, before the dosimeter weighs anything: check it against measured truth on the corpora, by comparing it with the tests that actually reach each function (coverage contexts) and with the functions bug-fix commits touched (`history`), by rank correlation (`statistics.correlation(..., method='ranked')`). It would not ship if it did not predict those better than cyclomatic complexity alone.

The gate that ran on 2026-12-15 was narrower and replaced covering tests: among functions of one file, do those with more inputs get more later fixes once code lines and cyclomatic complexity are removed. It could not be told; see the entry dated 2026-12-15 (test burden spike). Test burden was left on 2026-12-20; see the entry dated 2026-12-20 (test burden: left).

Known weak points: partition counts are a heuristic, and unannotated code is guessed at 2 per parameter; NPATH explodes and only the logarithm is usable; hidden inputs are found by name (`datetime.now`, `random`, `os.environ`, `open`), so a wrapper hides them.

### Structure: where code sits, what reaches it, and what that says

Recorded 2026-12-12 at the owner's request, after the test-burden proposal. The aim is a diagnosis with a reason, not another count: each measure below ends in a sentence a reviewer could say out loud.

**One map first.** Every measure here reads the same model, so it is built once per run: modules as positions in the folder tree, import edges with their placement, call edges from fallout, test-to-code edges from fallout, co-change edges from `history`, and identifiers per module. The detectors query it; none of them walks the corpus again. What to call it is the owner's choice.

**Distance in the tree.** For modules `a` and `b`, with `depth` counted in levels below the package root, a module being one level below its folder, and `lca` their deepest common folder: `d(a, b) = depth(a) + depth(b) - 2 * depth(lca(a, b))`, and a module is 0 from itself. Two modules in one folder are 2 apart; a module four folders down is 6 from one at the top level. The placement spike measured from folder to folder instead, where two modules in one folder are 0 apart. Direction is the sign of `depth(imported) - depth(importer)`: positive reaches down into something deeper, negative leans on something shallower, zero is sideways.

| Measure | How | What it says |
| --- | --- | --- |
| Placement drift | for a module, `lca` of the folders of everything that imports it; drift is its distance from that folder | "this is shared code buried inside one feature; it belongs at `pkg/common`, where its users meet" (the owner's example: a deeply nested file used from the top level) |
| Reach-in | imports that go down more than one level into another package, or import `_private` names or `_internal` modules from outside them | "callers depend on how that package is built inside, not on what it offers; it has no public face" |
| Lateral imports | imports between sibling packages, and their cycles at package level | "these two features are one feature, or there is a layer between them nobody named" |
| Inferred layers | order packages topologically (`graphlib`); every edge against the order is a back-edge | "the architecture says A sits on B; this import says B sits on A" |
| Folders against clusters | cluster the import graph (modularity, Newman's Q) and compare the clusters with the folder partition (normalised mutual information) | "the folders describe a design the imports stopped following" |
| Blast radius | transitive fan-in per module with `walk_reachable` on the reversed graph; propagation cost (MacCormack) is the mean share of the system a change can reach | "touching this file can break 40% of the package" |
| Core and periphery | classify modules by transitive fan-in and fan-out (Baldwin and MacCormack): core, shared, control, peripheral | "the core is a third of the code, so almost every change is a core change" |
| Main-sequence distance | Martin's instability `I = Ce / (Ca + Ce)`, abstractness `A` (share of Protocols and ABCs), `D = abs(A + I - 1)` | "stable and concrete: everything depends on it and it cannot be extended without editing" |
| Hidden coupling | file pairs that change together in `history` but have no import path between them in either direction | "they share knowledge that no code states: a format, a key, an order of calls" |
| Scattered changes | the mean tree distance between files that change together | "one feature lives in five folders, so every change to it is shotgun surgery" |
| Test distance | tree distance between each function and the tests fallout says reach it directly | "the only tests are far-away integration tests, so this cannot be tested on its own" |
| Fixture depth | the longest support chain from a test to its fixtures, helpers and fakes | "a test needs six layers of setup before it can call this" |
| Test-only code | modules under the source tree that only tests import | "test scaffolding shipped as product code" |
| Unused exports | names in `__all__` or public module scope that nothing in the corpus imports | "public by accident; the surface is wider than the use" |

**Connascence weighted by distance.** This ties the table together. Page-Jones's connascence names what two pieces of code must agree on, from weakest to strongest: name, type, meaning (the same magic value on both sides), position (argument or tuple order), algorithm (the same encoding or hashing written twice), execution order, timing, value, identity. Several detectors already find instances of it (implicit schemas are connascence of name on string keys; data clumps are connascence of name on parameters, because the detector ignores their order; positional tuples are connascence of position, but the rule marks the function that returns one and none of its callers). The rule of thumb is that strong connascence is acceptable only close together. So score each instance as `strength * distance`, where strength is its rank in that list and distance is the tree distance between the two sites: the same magic value in two functions of one module is cheap; the same value in two packages four folders apart is the expensive kind. The owner skipped it on 2026-12-14, before it was built; the entry of that date says why.

**Inside a module and a function.**

| Measure | How | What it says |
| --- | --- | --- |
| Misplaced by vocabulary | split identifiers into words, weight them (TF-IDF), and compare each module with the centroid of its own package and of the others (cosine) | "this module talks like the billing package; it lives in the shipping one" |
| Responsibility entropy | Shannon entropy of what a module's functions import and call, grouped by target package | "this module talks to everything; it has no single job" |
| Working-memory load | the most locals live at once in a function (defined earlier, used later), and the mean line distance from a definition to its use | "a reader has to hold nine values at once to follow this" |
| Return shape | the distinct shapes a function returns (types, `None`, early sentinels) | "callers have to check what they got back" |
| Exception surface | exception types a function can raise, its own and from its callees, against what its callers catch | "callers cannot know what to handle" |
| Argument order drift | the same parameter names in different orders across functions | "every call site has to remember which of the three orders this one uses" |

**History-derived**, read with pygit2:

| Measure | How | What it says |
| --- | --- | --- |
| Knowledge spread | distinct authors per file and the share of lines owned by the top author (blame) | "one person knows this; or nobody does, because ten people touched it once" |
| Stability against reach | age of the last change against blast radius | "old and widely used is a foundation; churning and widely used is a risk" |
| Fix proxy | commits whose message says fix, bug or revert, per file and function | the measured truth the other measures are checked against |

**How they combine.** Each measure is continuous and judged against its own distribution in the code being read (quantiles and median absolute deviations, as for test burden), never against a fixed limit alone. The dose takes them as weighted standard scores, so one extreme value counts more than many mild ones. Each measure has to earn its place the same way test burden does: on the corpora, it must rank files and functions against fix commits and churn better than the measures already in the pack, by rank correlation, or it stays out. Several of these overlap (blast radius, core and periphery, main-sequence distance); the overlap is a reason to keep the one that predicts best, not all three.

**Where to start.** Placement drift and hidden coupling reused data radaway already has (imports, co-change), ran as spikes without a new dependency, and failed. Connascence by distance would have reused the existing detectors and was skipped. Test burden ran on 2026-12-15 on the inputs of a function, could not be told, and was left on 2026-12-20; Ryan names what comes next. Folder clusters, blame and vocabulary need the map and pygit2 first.

### Reading time: how long code takes to understand, in seconds

Recorded 2026-12-12 at the owner's request. An estimate of the time a reader needs to understand a function, a module or a change, built from what the research measured and fitted to its data, so the number means something in seconds and not only in rank.

What the research gives:

- Cognitive complexity (Campbell, SonarSource) is the one purely code-based measure validated against human comprehension: a meta-analysis of about 24,000 understandability ratings of 427 snippets found it correlates positively with comprehension time and with subjective ratings, with mixed results for correctness and physiological measures (Muñoz Barón, Wyrich and Wagner, ESEM 2020). Their data, code and documentation are public on Zenodo (record 3949828); that is the calibration set.
- Programmers read code less linearly than prose, and experts less linearly than novices (Busjahn et al.); a replication found the difference is mostly driven by the code's execution order (Peitek et al., ICPC 2020). So the model reads in execution order and charges for jumps, not top to bottom.
- Identifiers that are words beat abbreviations and single letters: developers found defects about 20% faster (Hofmeister, Siegmund and Holt, 2017 and 2019).
- Halstead's time, effort divided by the Stroud number 18 in seconds, is the classic estimate, and a NIST review found its units do not hold together and its early validations poorly designed. It is the baseline the model has to beat, not a part of it.

The model, per function, in seconds:

- **The pass.** Tokens in execution order, each costing a base time, scaled up for identifiers that are not words (abbreviations, single letters; the 20% finding is the starting prior) and for identifiers rare in the corpus.
- **Jumps.** Every move against the line order, at a cost growing with the logarithm of the distance in lines.
- **Lookups.** Every name defined elsewhere costs a lookup by where it lives: in the function, nothing; in the module, a little plus the line distance; in another module, more plus the tree distance from the structure section; the standard library and well-known packages, little. A lookup is cheaper the second time, until more names are in play than working memory holds (about four), after which they cost again; that is where the working-memory load measure feeds in.
- **Branching.** Each cognitive complexity increment, which already weights nesting, costs a fixed time.

The base time, the lookup costs and the per-increment time are parameters, fitted on the Zenodo data and checked on a held-out part of it. The fit needs least squares over several variables, which `statistics` does not do (it has only simple linear regression), so it runs once in a development script with numpy and the fitted numbers ship as constants beside the weights; numpy never becomes a runtime dependency.

What it is for:

- **Review cost of a change:** the reading time of the changed functions plus the lookups the change forces outside the diff, so a report can say "about 12 minutes to review, 5 of them spent outside the diff".
- **Onboarding cost:** the reading time of everything reachable from an entry point (`walk_reachable` over imports and calls).
- **Test cost:** the time to understand a failing test, including its fixture chain from fallout.
- **Relative findings:** functions in the top decile of reading time for their package, as for every other measure here.

Checks before it ships: on held-out snippets it must rank comprehension time better than cognitive complexity alone and better than Halstead's time, by rank correlation; and the dataset has to hold Python, the only language radaway reads, since a fit on another language transfers only partly. The seconds are calibrated averages, not a promise for any one reader; reports show them rounded, as minutes for anything over one.

## Status

- Verified here: ruff, ty and the structural rules of `.claude/rules/python.md` on all first-party Python; every rule and detector over the same code, tests included, with no hits; 852 tests in random order (hypothesis properties in place of parametrize), all passing, with 98.3% coverage of statements and branches, and again at 1000 examples per property; `claude plugin validate --strict .` passes; `bin/radaway` starts from outside the repository; a full release of a scratch clone against a scratch origin; CI's quality and integration jobs on GitHub; the release workflow's recover path on GitHub, which passed on 2026-12-13.
- Not verified: the skills and agents run end to end inside Claude Code (the evals under `evals/` exist for that and need a logged-in `claude`); the release workflow's patch, minor and major paths, which have not run on GitHub; the workflow runs only from `main`.
