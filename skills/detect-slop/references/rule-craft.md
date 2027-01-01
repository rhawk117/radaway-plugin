# Rule craft for your own radaway rules

Read this before writing or changing a rule. Every ast-grep claim below was tested on ast-grep 0.51 while the pack was built; anything not tested is marked "inferred".

## Where a rule lives

Your rules never go into radaway's own source: a plugin update replaces it. They go into one of three settings folders, which every radaway scan reads on each run:

| scope | folder | who it applies to | committed |
|---|---|---|---|
| global | `~/.claude/radaway/` (or `$CLAUDE_CONFIG_DIR/radaway/`) | you, in every repository | no |
| repository | `REPO/.claude/radaway/` | everyone who works in the repository | yes |
| just you | `REPO/.claude/radaway/local/` | you, in this repository | no; radaway adds it to `.git/info/exclude` |

Inside the folder, a rule is `rules/LANGUAGE/ID.yml` and its fixtures are `fixtures/ID/bad.EXT` and `fixtures/ID/clean.EXT`. Rules are read recursively, so the language folder is for people, but keep it: it is how radaway's own pack is laid out too.

The same folder can hold `config.json`, which `/schemas/settings.schema.json` in the radaway repository describes: `exclude` (glob patterns relative to the repository), `disable` (rule ids and detector names), `verbs` (extra verbs `name-missing-verb` accepts), `limits` (detector thresholds) and `weights`. A `disable` entry turns a rule off, yours or radaway's.

| the smell needs | write |
|---|---|
| one site: a node, its children, its ancestors | an ast-grep rule, in a settings folder |
| aggregation: across call sites, functions, classes, modules or tests | a detector; custom detectors are not supported yet, so record the smell and stop |
| judgment no pattern can express | nothing; raise it with the wasteland-physician in review |

## Rule anatomy

```yaml
id: shop-example
language: Python
severity: warning
message: What the window looks like, in one short sentence.
metadata:
  principle: kiss
note: The rot underneath and the fix, written as a reason, because the agent applies the reason rather than the pattern.
rule:
  kind: ...
```

- `id` is kebab-case and must not collide with radaway's own: avoid the `flow-`, `idiom-`, `name-`, `stdlib-`, `test-` and `type-` prefixes.
- `metadata.principle` is required, and radaway refuses a rule without it. It is one of: `dry`, `yagni`, `kiss`, `single-responsibility`, `law-of-demeter`, `tell-dont-ask`, `fail-fast`, `testability`, `intention-revealing-names`.
- `language` is any language ast-grep supports; the rule only runs on files of that language.

Severity is also the dosimeter weight:
- `error` (5): broken behaviour, such as a swallowed failure or a race. It needs near-zero false positives.
- `warning` (3): design rot.
- `info` (1): a heuristic the agent must confirm by reading.
- `hint` (0): counted, never weighed.

## ast-grep facts (tested)

- A duplicate mapping key (two `has:` at one level) is a config error: `ast-grep scan` exits 8 and reports `duplicate mapping key`. Combine with `all: [...]`.
- YAML merge keys (`<<: *anchor`) are not supported. Anchors and aliases for whole values work (`any: &checks [...]` then `any: *checks`).
- `kind: true` parses as a boolean and fails. Quote it: `kind: 'true'`, `kind: 'false'`.
- `has` matches descendants, never the node itself. To match "the condition is X or contains X", use `any: [{pattern: X}, {has: {stopBy: end, pattern: X}}]` under `has: {field: condition, ...}`.
- Relational rules (`has`, `inside`, `precedes`, `follows`) stop at the nearest neighbour by default. Use `stopBy: end` to search all the way, or `stopBy: {kind: function_definition}` to stay inside one function.
- `field:` pins a child role: `has: {field: return_type, ...}`, `inside: {kind: function_definition, field: name}`. It is only valid on the relational rule itself: `any: [{kind: for_statement, field: right}]` is a config error (`unknown field`), so write `any: [{inside: {kind: for_statement, field: right}}, ...]`.
- Counting: `has: {nthChild: N, ...}` matches when an N-th named child exists, so it means "at least N". `nthChild: {position: 1, reverse: true}` is the last child (the right operand of a comparison, for example). For counts over text, repeat in a regex: `(?s)(\n\s*elif\b.*){4,}`.
- `regex` runs against the whole node's text and uses Rust regex, which has no lookahead and no backreferences. To mean "exactly four spaces of indent", write `\n {4}\w`.
- A metavariable used in two clauses must bind the same text (`$K` in the parameters and in the `**$K` call unify).
- `constraints:` on a metavariable accept `kind`, `regex` and `not`. Constrain `kind: identifier` when the variable should be a bare name, or `$C` will also match a whole chained expression.
- A pattern must parse as standalone code. Class-body fragments and `except` clauses on their own do not parse, so use `kind` plus `regex` for those.
- Debug a node's shape with `BIN/radaway-astgrep query run -l python -p 'SNIPPET' --debug-query=cst`.
- Try a rule file before it is saved with `BIN/radaway-astgrep query scan --inline-rules "$(cat RULE.yml)" PATHS`; once saved, run it alone with `BIN/radaway-astgrep scan --rule-filter '^RULE_ID$' PATHS`.
- A typed `*args` or `**kwargs` parameter is a `typed_parameter` whose child is a `list_splat_pattern` or `dictionary_splat_pattern`. A rule that counts parameters must treat it as the separator it is, or `def f(a, b, c, *rest: int)` reads as four positionals.

## Python node kinds the pack already relies on

`function_definition` (fields `name`, `parameters`, `return_type`, `body`), `decorated_definition`, `decorator`, `class_definition` (`superclasses`, `body`), `parameters`, `typed_parameter`, `default_parameter`, `typed_default_parameter`, `type`, `generic_type`, `call` (`function`, `arguments`), `attribute`, `subscript`, `list`, `tuple`, `set`, `dictionary`, `pair`, `list_splat`, `for_statement` (`left`, `right`, `body`), `for_in_clause`, `while_statement`, `if_statement` (`condition`, `consequence`), `elif_clause`, `else_clause`, `match_statement`, `case_clause` (`guard`: `if_clause`), `try_statement`, `except_clause`, `comparison_operator`, `boolean_operator` (`left`, `right`), `not_operator`, `lambda`, `comment`, `assignment` (`left`, `right`), `expression_statement`, `module`, `integer`, `float`, `string`.

## Fixtures and noise

- **Fixtures:** `fixtures/ID/bad.EXT` must fire and `fixtures/ID/clean.EXT` must stay silent. Keep them next to the rule, so whoever reads the rule later can rerun the proof.
- **Noise:** measure hits per 1,000 lines on real code with `BIN/radaway-packcheck noise CORPUS --rule ID`, run from the repository so your settings load. The default limit is 5 per KLOC. Read at least five real hits by hand before accepting a rule. A rule that is right only half the time trains the reader to ignore all of them.
