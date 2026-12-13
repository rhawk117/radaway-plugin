"""Every agent and skill names itself correctly and only refers to things the plugin ships."""

import os
from typing import TYPE_CHECKING

import pytest
from radaway_report.cli import create_report_app

from tests.plugin.components.catalog import (
    LAUNCHER,
    PLUGIN_AGENT,
    REPORT_COMMAND,
    PluginCatalog,
)
from tests.plugin.frontmatter import read_flow_list

if TYPE_CHECKING:
    from pathlib import Path

    from tests.plugin.components.catalog import Component

AGENT_TOOLS = frozenset((
    'Read',
    'Grep',
    'Glob',
    'Bash',
    'Edit',
    'Write',
    'Agent',
    'WebFetch',
    'WebSearch',
))
AGENT_MODELS = frozenset(('claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5'))
READ_ONLY_AGENTS = frozenset(('wasteland-physician', 'geiger-counter', 'ham-radio'))
EDITING_TOOLS = frozenset(('Edit', 'Write'))


AGENTS = frozenset(('wasteland-physician', 'geiger-counter', 'liquidator', 'ham-radio'))
LAUNCHING_SKILLS = 5


def read_tools(component: Component) -> set[str]:
    return {tool.strip() for tool in component.read_field('tools').split(',')}


class TestAgents:
    @pytest.fixture
    def catalog(self, repository_root: Path) -> PluginCatalog:
        return PluginCatalog(root=repository_root)

    def test_the_plugin_ships_exactly_the_four_agents(self, catalog: PluginCatalog) -> None:
        assert set(catalog.agents) == AGENTS

    def test_every_agent_file_names_its_agent(self, catalog: PluginCatalog) -> None:
        misnamed = {
            name for name, agent in catalog.agents.items() if agent.read_field('name') != name
        }
        assert not misnamed

    def test_every_agent_runs_on_a_current_model(self, catalog: PluginCatalog) -> None:
        models = {name: agent.read_field('model') for name, agent in catalog.agents.items()}
        assert not {name for name, model in models.items() if model not in AGENT_MODELS}

    def test_every_agent_asks_only_for_known_tools(self, catalog: PluginCatalog) -> None:
        tools = {name: read_tools(agent) for name, agent in catalog.agents.items()}
        assert not {name for name, asked in tools.items() if not asked <= AGENT_TOOLS}

    def test_no_reviewing_agent_can_edit(self, catalog: PluginCatalog) -> None:
        reviewers = {name: catalog.agents[name] for name in READ_ONLY_AGENTS}
        editing = {name for name, agent in reviewers.items() if read_tools(agent) & EDITING_TOOLS}
        assert not editing

    def test_every_preloaded_skill_exists(self, catalog: PluginCatalog) -> None:
        agents = catalog.agents.values()
        preloaded = {
            skill for agent in agents for skill in read_flow_list(agent.frontmatter, 'skills')
        }
        assert not preloaded.difference(catalog.skills)


class TestSkills:
    @pytest.fixture
    def catalog(self, repository_root: Path) -> PluginCatalog:
        return PluginCatalog(root=repository_root)

    def test_every_skill_is_named_after_its_directory(self, catalog: PluginCatalog) -> None:
        misnamed = {
            name for name, skill in catalog.skills.items() if skill.read_field('name') != name
        }
        assert not misnamed

    def test_every_dispatched_agent_exists(self, catalog: PluginCatalog) -> None:
        mentioned = catalog.list_mentions(PLUGIN_AGENT)
        assert mentioned <= set(catalog.agents) | set(catalog.skills)

    def test_every_launcher_named_in_the_text_exists(self, catalog: PluginCatalog) -> None:
        assert catalog.list_mentions(LAUNCHER) <= catalog.launchers

    def test_every_report_command_named_in_the_text_exists(self, catalog: PluginCatalog) -> None:
        commands = set(create_report_app().resolved_commands())
        assert catalog.list_mentions(REPORT_COMMAND) <= commands

    def test_every_launcher_is_executable(
        self, catalog: PluginCatalog, repository_root: Path
    ) -> None:
        launchers = {name: repository_root.joinpath('bin', name) for name in catalog.launchers}
        locked = {name for name, path in launchers.items() if not os.access(path, os.X_OK)}
        assert not locked


class TestHandOffs:
    @pytest.fixture
    def catalog(self, repository_root: Path) -> PluginCatalog:
        return PluginCatalog(root=repository_root)

    def test_five_skills_run_a_launcher(self, catalog: PluginCatalog) -> None:
        launching = [skill for skill in catalog.skills.values() if '/radaway-' in skill.text]
        assert len(launching) == LAUNCHING_SKILLS

    def test_every_skill_that_runs_a_launcher_says_what_to_do_when_it_fails(
        self, catalog: PluginCatalog
    ) -> None:
        skills = catalog.skills.items()
        launching = {name: skill.text for name, skill in skills if '/radaway-' in skill.text}
        assert not {name for name, text in launching.items() if 'exits non-zero' not in text}

    def test_the_review_table_has_a_signal_column(self, catalog: PluginCatalog) -> None:
        assert '| where | signal |' in catalog.agents['wasteland-physician'].text

    def test_the_treatment_plan_matches_on_the_signal_column(self, catalog: PluginCatalog) -> None:
        assert '`signal` column' in catalog.skills['treatment-plan'].text
