"""Settings layer global, repository and local files over the defaults, and refuse a bad file."""

import contextlib
import json
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

import msgspec
import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.settings import (
    Configuration,
    Limits,
    Settings,
    SettingsError,
    build_settings_schema,
    load_configuration,
)

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

SETTINGS_KEYS = frozenset(field.encode_name for field in msgspec.structs.fields(Settings))
LIMIT_NAMES = tuple(field.encode_name for field in msgspec.structs.fields(Limits))
VERB = re.compile(r'^[a-z]+$')
KEYS = st.from_regex(r'[a-z][a-z_]{2,15}', fullmatch=True)
VALUES = st.one_of(st.booleans(), st.integers(), st.text(max_size=5), st.lists(st.text(max_size=5)))


def write_settings(folder: Path, settings: Mapping[str, object]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    folder.joinpath('config.json').write_text(json.dumps(settings), encoding='utf-8')


class TestLayers:
    global_envy = 6
    repository_envy = 8
    global_line_expressions = 8

    @pytest.fixture
    def repository(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        claude = tmp_path.joinpath('claude-home')
        monkeypatch.setenv('CLAUDE_CONFIG_DIR', str(claude))
        root = tmp_path.joinpath('shop')
        root.joinpath('.git').mkdir(parents=True)
        global_limits = {
            'envy_accesses': self.global_envy,
            'line_expressions': self.global_line_expressions,
        }
        write_settings(
            claude.joinpath('radaway'),
            {'disable': ['name-too-short'], 'limits': global_limits},
        )
        write_settings(
            root.joinpath('.claude', 'radaway'),
            {
                'exclude': ['src/shop/migrations/**'],
                'verbs': ['follow', 'settle'],
                'limits': {'envy_accesses': self.repository_envy},
            },
        )
        write_settings(
            root.joinpath('.claude', 'radaway', 'local'),
            {
                'disable': ['lonely-abstraction'],
                'verbs': ['settle', 'adjudicate'],
                'weights': {'detector': {'data-clumps': 1}},
            },
        )
        return root

    @pytest.fixture
    def settings(self, repository: Path) -> Settings:
        return load_configuration(repository.joinpath('src')).settings

    def test_a_closer_file_wins(self, settings: Settings) -> None:
        assert settings.limits.envy_accesses == self.repository_envy

    def test_disabled_names_accumulate_across_files(self, settings: Settings) -> None:
        assert set(settings.disable) == {'name-too-short', 'lonely-abstraction'}

    def test_verbs_accumulate_across_files(self, settings: Settings) -> None:
        assert Counter(settings.verbs) == {'follow': 1, 'settle': 1, 'adjudicate': 1}

    def test_a_setting_only_one_file_holds_is_kept(self, settings: Settings) -> None:
        [excluded] = settings.exclude
        assert settings.limits.line_expressions == self.global_line_expressions
        assert excluded == 'src/shop/migrations/**'
        assert settings.weights.detector == {'data-clumps': 1}

    def test_the_repository_root_is_found_from_below(self, repository: Path) -> None:
        nested = repository.joinpath('src', 'shop')
        nested.mkdir(parents=True)
        assert load_configuration(nested).root == repository.resolve()

    def test_an_excluded_path_matches_relative_to_the_root(self, repository: Path) -> None:
        configuration = load_configuration(repository)
        migration = repository.joinpath('src', 'shop', 'migrations', '0001_initial.py')
        kept = repository.joinpath('src', 'shop', 'models.py')
        assert configuration.check_excluded(migration)
        assert not configuration.check_excluded(kept)

    def test_a_path_outside_the_root_is_never_excluded(
        self, repository: Path, tmp_path: Path
    ) -> None:
        configuration = load_configuration(repository)
        assert not configuration.check_excluded(tmp_path.joinpath('elsewhere.py'))

    def test_a_moved_root_keeps_the_settings(self, repository: Path, tmp_path: Path) -> None:
        configuration = load_configuration(repository)
        moved = configuration.move_root(tmp_path)
        assert moved.root == tmp_path.resolve()
        assert moved.settings == configuration.settings


def check_unknown_key(key: str) -> bool:
    return key not in SETTINGS_KEYS


def check_no_verb(text: str) -> bool:
    return not VERB.search(text)


def check_unknown_limit(key: str) -> bool:
    return key not in LIMIT_NAMES


@contextlib.contextmanager
def open_repository(settings: Mapping[str, object]) -> Generator[Path]:
    with tempfile.TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as patch:
        root = Path(folder).joinpath('repository')
        claude_home = Path(folder).joinpath('claude-home')
        root.joinpath('.git').mkdir(parents=True)
        write_settings(root.joinpath('.claude', 'radaway'), settings)
        patch.setenv('CLAUDE_CONFIG_DIR', str(claude_home))
        yield root


def check_refused(settings: Mapping[str, object]) -> bool:
    with open_repository(settings) as root:
        try:
            load_configuration(root)
        except SettingsError:
            return True
    return False


class TestRefusals:
    @pytest.fixture
    def isolated_global(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        claude_home = tmp_path.joinpath('claude-home')
        monkeypatch.setenv('CLAUDE_CONFIG_DIR', str(claude_home))

    @pytest.fixture
    def root(self, tmp_path: Path) -> Path:
        tmp_path.joinpath('.git').mkdir()
        return tmp_path

    @given(key=KEYS.filter(check_unknown_key), value=VALUES)
    def test_an_unknown_key_is_refused(self, key: str, value: object) -> None:
        assert check_refused({key: value})

    @given(name=KEYS.filter(check_unknown_limit), value=st.integers(min_value=0))
    def test_an_unknown_limit_is_refused(self, name: str, value: int) -> None:
        assert check_refused({'limits': {name: value}})

    @given(name=st.sampled_from(LIMIT_NAMES), value=st.integers(max_value=-1))
    def test_a_negative_limit_is_refused(self, name: str, value: int) -> None:
        assert check_refused({'limits': {name: value}})

    @given(text=st.text())
    def test_a_string_where_a_list_belongs_is_refused(self, text: str) -> None:
        assert check_refused({'exclude': text})

    @given(verb=st.text().filter(check_no_verb))
    @example(verb='follow_up')
    @example(verb='')
    def test_a_verb_that_is_not_one_lowercase_word_is_refused(self, verb: str) -> None:
        assert check_refused({'verbs': (verb,)})

    @given(key=KEYS.filter(check_unknown_key))
    def test_the_refusal_names_the_file(self, key: str) -> None:
        with open_repository({key: True}) as root, pytest.raises(SettingsError) as refused:
            load_configuration(root)
        assert 'config.json is not valid radaway settings' in str(refused.value)

    @pytest.mark.usefixtures('isolated_global')
    def test_broken_json_names_the_file(self, root: Path) -> None:
        folder = root.joinpath('.claude', 'radaway')
        folder.mkdir(parents=True)
        folder.joinpath('config.json').write_text('{"exclude": [', encoding='utf-8')
        with pytest.raises(SettingsError, match=r'config\.json'):
            load_configuration(root)


class TestSchema:
    def test_the_published_schema_is_the_generated_one(self, repository_root: Path) -> None:
        published = repository_root.joinpath('schemas', 'settings.schema.json')
        generated = json.dumps(build_settings_schema())
        assert json.loads(published.read_text(encoding='utf-8')) == json.loads(generated)

    def test_defaults_need_no_file(self, tmp_path: Path) -> None:
        defaults = Configuration(root=tmp_path.resolve())
        assert defaults.settings == Settings()
        assert not defaults.rule_folders
