"""A small clone of one package with a function a later fix commit changes."""

from typing import TYPE_CHECKING

from radaway_testkit.repositories import make_clone_folder

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.repositories import ScratchRepository

MODULE = 'src/demo/mod.py'
BASE = """
def alpha(value):
    first = value + 1
    second = first + 1
    return second


def beta(value):
    return value
"""
ALPHA_FIXED = BASE.replace('first + 1', 'first + 2')


def create_demo_repository(clones: Path, name: str, text: str) -> ScratchRepository:
    repository = make_clone_folder(clones=clones, name=name)
    return repository.create({MODULE: text})
