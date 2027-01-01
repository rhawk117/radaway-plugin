---
paths:
  - '**/tests/**/*.py'
  - '**/test_*.py'
  - '**/conftest.py'
---

# Python tests

These rules add to the Python rules, which still apply in full.

## Shape

- Test behavior, not the current code. Arrangement lives in fixtures, never in the test body, so the code under test can change without rewriting the test.
- A fixture lives in the narrowest scope that uses it: inside the test class when only that class needs it, at module level when several classes in one file do, in the nearest `conftest.py` beyond that. A class-scoped or wider fixture is always a module-level function, because pytest 10 removes those written as `self` methods.
- A fixture's name says what it provides, so one module can hold several (`broken_hook` and `stuck_hook`, not two fixtures named `hook`).
- A value that a fixture or a single test reads sits as an immutable class attribute; the situation computed from it (collaborators, a harness) is a fixture.
- Bundle collaborators into a frozen dataclass fixture. Use `@pytest.mark.usefixtures` for fixtures the body never references.
- Fake repositories over mocks. `monkeypatch` is a last resort for process state the code reads directly; inject the value instead, since `monkeypatch.chdir()` means the code should take a root path.
- No side effects, no races, no inline imports of the code under test.
- Builders, harnesses, suites and fakes that a package's tests share live in `harness/testkit/src/radaway_testkit/` and are imported from there (`radaway_testkit.reports`, `radaway_testkit.ledger`, `radaway_testkit.children`). Plugin-level helpers stay beside their tests and are imported by absolute path (`tests.plugin.roster.hook`). A `conftest.py` holds fixtures only.

## Tiers

- Tests live in `<package>/tests/<concept>/{unit,integration,smoke,e2e}/` for every package under `packages/` and `harness/`; a concept of `packages/core` is named by its path in the source, such as `tests/measures/fallout/`. They live in `tests/plugin/<concept>/<tier>/` for the plugin as a whole. The directory sets the tier. The root `conftest.py` marks each test from its directory, and a test module under a `tests/` folder outside a tier directory fails collection. Never write a tier mark by hand.
- `unit` tests use fakes and memory. `integration` tests touch real git, a child process (ast-grep included) or the filesystem. `smoke` tests run a package's command line through `main(argv)` over real resources (a fixture package, a scratch git repository). `e2e` tests run the plugin from outside, through `bin/radaway` in a child process.
- A test that needs a child process runs it through `ChildRunner` in `radaway_testkit.children`.
- Code a test reads as input (a package with planted smells, a ledger weighed by hand) lives under `harness/testkit/fixtures/`, which pytest, ruff and ty all leave alone. Its expected outputs sit beside it and are rewritten only by `make pack.expected`.

## Assertions

The `test-*` rules of the pack enforce this section (`tests.yml`); `radaway check` reports them on any test file.

- One claim per `assert`. Never pack facts into a tuple and compare it with a tuple of expected values (`test-packed-assertion`): the failure shows two tuples and leaves the reader to find which fact broke.
- Never compare an ordered collection for equality (`test-sequence-equality`): a list, a tuple, a comprehension, or a `sorted`/`list`/`tuple` call on either side of `==`. Comparing lists forces the code under test to produce a fixed order it does not otherwise need, which is how sorting creeps into code that has no reason to sort. Compare sets or dicts, which have no order, or unpack: `[item] = items` for exactly one, `first, second = pair` for exactly two.
- Where order is the behaviour, state it as a property: no adjacent pair out of order, over `itertools.pairwise`, collected into a set and asserted empty.
- Never put `all()` or `any()` in an assertion (`test-assert-all`): it fails with `False` and no member. Collect the failing members into a set and `assert not failures`, which names every one at once. The same goes for a fixed set the test enumerates (every agent, every launcher, every rule): one test over all of them, failures collected.
- Compare files with `filecmp.cmpfiles(..., shallow=False)` and assert its mismatch and error lists empty.

## Standard streams

- Never replace `sys.stdin`, `sys.stdout` or `sys.stderr` in a test (`test-patched-stream`): no `monkeypatch.setattr`, no `patch`, no `redirect_stdout` or `redirect_stderr`, no assignment. pytest already captures them.
- Read printed output with `capsys`, or with `capfd` when a child process printed it.
- Keep the reading and printing in `main()` and the decision in a function from text to text (`answer_dispatch` in `hooks/roster.py`). Test that function directly, and cover stdin with one test that starts the real program through `ChildRunner(...).run(..., stdin=text)`.
- `capsys` is function-scoped, so a `@given` test cannot take it. State the property on the function that returns the text or the problem, and check what is printed in one plain test.

## Helpers

- A repeated act-and-assert becomes a helper method on the class, named for the outcome it proves, so each test body reads as one scenario and one expectation.
- A helper takes the scenario and the harness as arguments; building collaborators stays in fixtures or in a module-level factory the fixtures share.
- A helper that only acts is named for what it returns and leaves the assert to the test (`find_storage_issue` below).
- A property needs per-example state (a scratch folder, an environment variable) built inside a helper: `tempfile.TemporaryDirectory()`, `pytest.MonkeyPatch.context()`.

```python
@dataclass(slots=True, kw_only=True, frozen=True)
class UploadHarness:
    storage: MemoryUploadStorage
    service: UploadService


def create_harness(storage: MemoryUploadStorage) -> UploadHarness:
    return UploadHarness(storage=storage, service=UploadService(storage=storage))


class TestStoreUpload:
    photo = Upload(filename='photo.png', size=2_048)

    @pytest.fixture
    def stocked_harness(self) -> UploadHarness:
        stocked = MemoryUploadStorage(uploads={self.photo.filename: self.photo})
        return create_harness(stocked)

    def test_duplicate_upload_is_rejected(self, stocked_harness: UploadHarness) -> None:
        stored_before = len(stocked_harness.storage)
        with pytest.raises(VaultError):
            stocked_harness.service.store(self.photo)
        assert len(stocked_harness.storage) == stored_before
```

## Suites

- Test classes never inherit from each other, with one exception: a suite.
- A contract that several tiers or implementations share is one suite class in a helper file. Its name does not start with `Test`, so pytest does not collect it, and it nests the `Test*` groups. Each tier module holds a bare subclass of the suite. Each tier `conftest.py` defines only the suite's fixtures (`harness`, plus `open_harness` when the suite holds a property), and every other fixture is defined once, in the concept `conftest.py`. Any other inheritance between test classes stays banned.

## Hypothesis, never parametrize

- `pytest.mark.parametrize`, `pytest.param` and fixtures with `params=` are banned (`test-parametrize`, an error). A hand-written table of cases samples an input space by hand and stops where the author's imagination did; a property states the claim and lets Hypothesis search for the counterexample.
- `@given` states a claim that holds for every value of a kind, over a strategy. Strategies sit as class or module attributes beside the test, built from the domain types with `st.builds`, `st.from_regex`, `st.sampled_from` over a production collection, or `@st.composite` when the input is a structure the test also needs the expected answer for (write the document and record what reading it must yield).
- Where an oracle exists, use it: a `collections.Counter` for anything that should keep every item, a model of the inputs for a policy (`ReportState.expect_problems()` beside `list_problems`).
- A boundary a reader should see by name (empty, at the limit, one over) and a regression are both pinned with `@example(...)` on the property that covers them; a regression's test follows Regressions below.
- `@given` tests take no function-scoped fixtures; Hypothesis reuses them across examples and fails its `function_scoped_fixture` health check. Never suppress that check: build per-example state in a helper (see Helpers), or make a fixture whose value never changes session-scoped (`repository_root`, `roster_hook`).
- `@given` is allowed in every tier, suites included. An integration property opens a fresh backend per example, from `tmp_path_factory` or a helper context manager.
- A property inside a suite takes a session-scoped `open_harness` fixture. Each tier `conftest.py` defines it beside `harness`, which is built from it. The test carries `@settings(suppress_health_check=[HealthCheck.differing_executors])` on that test alone, because the same method runs once per tier.
- No other test sets `settings`, `max_examples` or `deadline`. The root profiles (`dev` 50, `ci` 300, `thorough` 1000 examples) stay, and the suite passes under `--hypothesis-profile=thorough`.

```python
class TestUploadPolicy:
    options = UploadOptions(max_bytes=100)
    allowed_uploads = st.builds(
        Upload,
        filename=st.sampled_from(('photo.png', 'scan.jpg')),
        size=st.integers(min_value=1, max_value=100),
    )
    oversized_uploads = st.builds(
        Upload,
        filename=st.just('scan.png'),
        size=st.integers(min_value=101),
    )

    def find_storage_issue(self, upload: Upload) -> VaultError | None:
        return UploadPolicy(upload=upload, options=self.options).get_storage_issues()

    @pytest.mark.regression
    @given(upload=allowed_uploads)
    @example(upload=Upload(filename='scan.PNG', size=50)).via('upper-case suffix was rejected')
    @example(upload=Upload(filename='scan.png', size=100))
    def test_allowed_upload_has_no_issue(self, upload: Upload) -> None:
        assert not self.find_storage_issue(upload)

    @given(upload=oversized_uploads)
    @example(upload=Upload(filename='scan.png', size=101))
    def test_upload_over_the_limit_is_too_large(self, upload: Upload) -> None:
        assert isinstance(self.find_storage_issue(upload), UploadTooLargeError)

    def test_an_empty_upload_is_refused(self) -> None:
        empty = Upload(filename='blank.png', size=0)
        assert isinstance(self.find_storage_issue(empty), EmptyUploadError)
```

## Regressions

- `@pytest.mark.regression` means one thing: this behavior was broken once and has been fixed. Never put it on a test for new behavior, an edge case you thought of, or a bug you only imagined.
- Every bug fix adds one. Run the test against the broken code first and see it fail; a test that passes there does not pin the bug.
- Pin the failing input with `@example(...).via('<what went wrong>')` on the property that covers it, and mark that test. When no property covers it, write the property first.
- When the bug needs a real resource and no property fits, mark a plain test that recreates the condition that triggered it.
- Mark the single test function, never a class or a module.
- Name the test for the correct behavior, not for the bug. A regression test is never deleted or loosened to make a change pass.

## Markers

- Custom markers are registered and unknown ones fail collection:

```toml
[tool.pytest]
strict_markers = true
markers = [
    'regression: pins a case that once broke',
    'integration: touches a real backend',
]
```

## Functions

- A module-level test function is right only for a pure function tested through its parameters or `@given` alone: no fixtures, no scenarios, no helpers.
- Once a test needs any of those, it moves into a class, as `TestStoreUpload` above does.

```python
@given(upload=st.builds(Upload))
def test_description_starts_with_the_filename(upload: Upload) -> None:
    assert describe_upload(upload).startswith(upload.filename)
```
