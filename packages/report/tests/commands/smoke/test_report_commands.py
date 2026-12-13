"""Survey, reread, show, open with items and record from a file, in a real git repository."""

import json
from pathlib import Path
from typing import Any

import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_report import main
from radaway_testkit.repositories import ScratchRepository
from radaway_testkit.scratch import BASE_FILES, NONE_ON_FAILURE

type State = dict[str, Any]

RAISING = {
    'pkg/totals.py': """
        def add_prices(prices: list[int]) -> int:
            return sum(prices)


        def read_price(text: str) -> int:
            return int(text)
        """,
}
ITEMS = [
    {
        'identifier': 'I1',
        'file': 'CLAUDE.md',
        'line': 3,
        'heading': 'Style',
        'text': 'single quotes',
        'apply_to': '',
    }
]


def read_state(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, State]:
    capsys.readouterr()
    code = main(argv)
    return code, json.loads(capsys.readouterr().out)


def name_folder(state: State) -> str:
    return str(Path(state['report']).parent)


class TestSurvey:
    @pytest.fixture
    def surveyed(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> State:
        repository = ScratchRepository(root=tmp_path).create({**BASE_FILES, **NONE_ON_FAILURE})
        root = str(repository.root)
        argv = ['survey', root, '--package', f'{root}/pkg', '--tests', f'{root}/tests']
        _, state = read_state(argv, capsys)
        return state

    def test_a_survey_starts_with_every_finding_left_for_the_user(self, surveyed: State) -> None:
        assert 'E1' in surveyed['findings']['left']
        assert not surveyed['findings']['pending']

    def test_a_survey_needs_a_plan_before_it_signs_off(self, surveyed: State) -> None:
        [missing] = surveyed['sections_missing']
        assert missing == 'plan'


class TestReread:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> ScratchRepository:
        repository = ScratchRepository(root=tmp_path).create(BASE_FILES)
        repository.write_files(NONE_ON_FAILURE)
        return repository

    @pytest.fixture
    def fixed(self, repository: ScratchRepository, capsys: pytest.CaptureFixture[str]) -> str:
        root = str(repository.root)
        argv = ['judge', root, '--package', f'{root}/pkg', '--tests', f'{root}/tests']
        _, judged = read_state(argv, capsys)
        folder = name_folder(judged)
        pending = judged['findings']['pending']
        main([
            'decide',
            folder,
            *pending,
            '--status',
            'fixed',
            '--note',
            'raised',
            '--gate',
            'true',
        ])
        main([
            'record',
            folder,
            'correctness',
            '--text',
            '| read_price | blank | - | left: known |',
        ])
        return folder

    def test_a_fix_that_still_fires_is_caught_on_reread(
        self, fixed: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code, state = read_state(['reread', fixed], capsys)
        firing = {problem for problem in state['problems'] if 'still fires' in problem}
        assert code == EXIT_OK
        assert firing

    def test_a_real_fix_signs_off_after_reread(
        self, fixed: str, repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
    ) -> None:
        repository.write_files(RAISING)
        main(['reread', fixed])
        code, state = read_state(['verify', fixed], capsys)
        assert code == EXIT_OK
        assert not state['problems']

    def test_show_changes_nothing(self, fixed: str, capsys: pytest.CaptureFixture[str]) -> None:
        _, before = read_state(['show', fixed], capsys)
        _, after = read_state(['show', fixed], capsys)
        assert after == before


class TestOpenWithItems:
    @pytest.fixture
    def opened(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> State:
        repository = ScratchRepository(root=tmp_path).create({
            'CLAUDE.md': '# Style\n\n- single quotes\n'
        })
        items = tmp_path.joinpath('items.json')
        items.write_text(json.dumps(ITEMS), encoding='utf-8')
        argv = ['open', str(repository.root), '--kind', 'linter', '--title', 'instructions']
        argv.extend(['--require', 'plan', '--items', str(items)])
        _, state = read_state(argv, capsys)
        return state

    def test_every_item_starts_pending(self, opened: State) -> None:
        [pending] = opened['findings']['pending']
        assert pending == 'I1'

    def test_a_section_recorded_from_a_file_fills_the_requirement(
        self, opened: State, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        plan = tmp_path.joinpath('plan.md')
        plan.write_text('| item | route |\n|---|---|\n| I1 | linter |\n', encoding='utf-8')
        folder = name_folder(opened)
        code, state = read_state(['record', folder, 'plan', '--file', str(plan)], capsys)
        assert code == EXIT_OK
        assert not state['sections_missing']

    def test_an_undecided_item_blocks_sign_off(
        self, opened: State, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code, state = read_state(['verify', name_folder(opened)], capsys)
        assert code == EXIT_FAILED
        assert 'I1 is still pending: decide it' in state['problems']


class TestUntrackedModule:
    def read_owners(self, state: State) -> dict[str, str]:
        record = Path(state['report']).with_suffix('.json').read_text(encoding='utf-8')
        return {finding['file']: finding['owner'] for finding in json.loads(record)['findings']}

    def test_a_new_untracked_module_is_judged_as_yours(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        repository = ScratchRepository(root=tmp_path).create(BASE_FILES)
        repository.write_files({'pkg/prices.py': NONE_ON_FAILURE['pkg/totals.py']})
        root = str(repository.root)
        argv = ['judge', root, '--package', f'{root}/pkg', '--tests', f'{root}/tests']
        _, judged = read_state(argv, capsys)
        assert self.read_owners(judged)['pkg/prices.py'] == 'yours'


@pytest.mark.regression
class TestPackageWithoutTests:
    def read_owners(self, state: State) -> dict[str, str]:
        record = Path(state['report']).with_suffix('.json').read_text(encoding='utf-8')
        findings = json.loads(record)['findings']
        return {
            f'{finding["kind"]} {finding["enclosure"]["function"]}': finding['owner']
            for finding in findings
        }

    def test_a_package_with_no_tests_directory_is_judged_against_its_base(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        package_only = {name: text for name, text in BASE_FILES.items() if name.startswith('pkg/')}
        repository = ScratchRepository(root=tmp_path).create(package_only)
        repository.write_files(NONE_ON_FAILURE)
        root = str(repository.root)
        argv = ['judge', root, '--package', f'{root}/pkg', '--tests', f'{root}/tests']
        _, judged = read_state(argv, capsys)
        owners = self.read_owners(judged)
        assert owners['flow-failure-as-none pkg.totals:read_price'] == 'yours'
