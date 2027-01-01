"""Every agent and skill names itself correctly and only refers to things the plugin ships."""

import itertools
import os
from typing import TYPE_CHECKING

import pytest
from radaway_cli.cli import create_radaway_app
from radaway_cli.commands.report import create_report_app

from tests.plugin.components.catalog import (
    COMMAND,
    PLUGIN_AGENT,
    REPORT_COMMAND,
    PluginCatalog,
)

if TYPE_CHECKING:
    from pathlib import Path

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

PASSED_ON = 'query'
AGENTS = frozenset(('wasteland-physician', 'geiger-counter', 'liquidator', 'ham-radio'))
LAUNCHING_SKILLS = 5


def list_known_flags(command: str) -> set[str]:
    app = create_radaway_app()
    for name in command.split():
        app = app[name]
    arguments = app.assemble_argument_collection()
    return set(itertools.chain.from_iterable(argument.names for argument in arguments))


@pytest.fixture
def plugin_catalog(repository_root: Path) -> PluginCatalog:
    return PluginCatalog(root=repository_root)


class TestAgents:
    def test_the_plugin_ships_exactly_the_four_agents(self, plugin_catalog: PluginCatalog) -> None:
        assert set(plugin_catalog.agents) == AGENTS

    def test_every_agent_file_names_its_agent(self, plugin_catalog: PluginCatalog) -> None:
        misnamed = {
            name for name, agent in plugin_catalog.agents.items() if agent.frontmatter.name != name
        }
        assert not misnamed

    def test_every_agent_runs_on_a_current_model(self, plugin_catalog: PluginCatalog) -> None:
        models = {name: agent.frontmatter.model for name, agent in plugin_catalog.agents.items()}
        assert not {name for name, model in models.items() if model not in AGENT_MODELS}

    def test_every_agent_asks_only_for_known_tools(self, plugin_catalog: PluginCatalog) -> None:
        tools = {
            name: agent.frontmatter.tool_names for name, agent in plugin_catalog.agents.items()
        }
        assert not {name for name, asked in tools.items() if not asked <= AGENT_TOOLS}

    def test_no_reviewing_agent_can_edit(self, plugin_catalog: PluginCatalog) -> None:
        reviewers = {name: plugin_catalog.agents[name] for name in READ_ONLY_AGENTS}
        tools = {name: agent.frontmatter.tool_names for name, agent in reviewers.items()}
        assert not {name for name, asked in tools.items() if asked & EDITING_TOOLS}

    def test_every_preloaded_skill_exists(self, plugin_catalog: PluginCatalog) -> None:
        preloads = (agent.frontmatter.skills for agent in plugin_catalog.agents.values())
        preloaded = set(itertools.chain.from_iterable(preloads))
        assert not preloaded.difference(plugin_catalog.skills)


class TestSkills:
    def test_every_skill_is_named_after_its_directory(self, plugin_catalog: PluginCatalog) -> None:
        misnamed = {
            name for name, skill in plugin_catalog.skills.items() if skill.frontmatter.name != name
        }
        assert not misnamed

    def test_every_dispatched_agent_exists(self, plugin_catalog: PluginCatalog) -> None:
        mentioned = plugin_catalog.list_mentions(PLUGIN_AGENT)
        assert mentioned <= set(plugin_catalog.agents) | set(plugin_catalog.skills)

    def test_every_command_named_in_the_text_exists(self, plugin_catalog: PluginCatalog) -> None:
        assert plugin_catalog.list_mentions(COMMAND) <= set(create_radaway_app())

    def test_every_report_command_named_in_the_text_exists(
        self, plugin_catalog: PluginCatalog
    ) -> None:
        assert plugin_catalog.list_mentions(REPORT_COMMAND) <= set(create_report_app())

    def test_every_flag_named_in_the_text_exists(self, plugin_catalog: PluginCatalog) -> None:
        calls = (call for call in plugin_catalog.list_calls() if call.command != PASSED_ON)
        unknown = {
            call.command: missing
            for call in calls
            if (missing := call.flags.difference(list_known_flags(call.command)))
        }
        assert not unknown

    def test_every_launcher_is_executable(self, plugin_catalog: PluginCatalog) -> None:
        locked = {
            name for name, path in plugin_catalog.launchers.items() if not os.access(path, os.X_OK)
        }
        assert not locked


class TestHandOffs:
    def test_five_skills_run_a_launcher(self, plugin_catalog: PluginCatalog) -> None:
        launching = {name for name, skill in plugin_catalog.skills.items() if skill.runs_launcher}
        assert len(launching) == LAUNCHING_SKILLS

    def test_every_skill_that_runs_a_launcher_says_what_to_do_when_it_fails(
        self, plugin_catalog: PluginCatalog
    ) -> None:
        launching = {
            name: skill for name, skill in plugin_catalog.skills.items() if skill.runs_launcher
        }
        assert not {name for name, skill in launching.items() if not skill.explains_failure}

    def test_the_review_table_has_a_signal_column(self, plugin_catalog: PluginCatalog) -> None:
        assert '| where | signal |' in plugin_catalog.agents['wasteland-physician'].text

    def test_the_treatment_plan_matches_on_the_signal_column(
        self, plugin_catalog: PluginCatalog
    ) -> None:
        assert '`signal` column' in plugin_catalog.skills['treatment-plan'].text
