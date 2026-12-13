"""Comments are counted; directives and PEP 723 script metadata are not."""

from radaway_radengine.detectors.density import count_comments

SCRIPT = '''# /// script
# requires-python = ">=3.14"
# ///
"""A script."""
import sys  # noqa: F401
# a real remark
print(sys.argv)
'''


def test_script_metadata_and_directives_are_not_comments() -> None:
    assert count_comments(SCRIPT).comments == 1


def test_code_lines_are_counted_apart_from_comments() -> None:
    assert count_comments(SCRIPT).code_lines == 3
