"""The round-five smells, copied from the owner's review: every one must fire."""

import ast
from enum import StrEnum


class Reach(StrEnum):
    ALPHA = 'alpha'
    BETA = 'beta'
    GAMMA = 'gamma'
    NEUTRON = 'neutron'


def read_bound_name(alias):
    return alias.asname or alias.name.partition('.')[0]


def read_bound_other(alias):
    return alias.name if alias.asname is not None else alias.name.partition('.')[0]


def collect_calls(nodes, calls, site):
    for node in nodes:
        calls[read_tail_name(node.func)].append(site)


def flatten(parsed):
    functions = tuple(function for source in parsed.files for function in collect_functions(source))
    return functions


def open_report(repository, kind, required):
    identity = repository.read_identity('HEAD')
    return Report(
        kind=kind,
        created=format_now(),
        repo=str(repository.root),
        base=identity.base,
        head=identity.head,
        branch=identity.branch,
        package='',
        tests='',
        files=[],
        readings={},
        findings=[],
        functions=[],
        sections={},
        required=list(required),
        residue=[],
    )


def read_arguments(named, call):
    arguments = tuple(ast.unparse(argument).strip('\'"') for argument in named)
    literal = bool(call.args) and isinstance(call.args[0], ast.Constant)
    return arguments, literal


def keep_targets(targets):
    return [target for target in targets if target is not None]


def place(files):
    return Finding(sites=[Site(file=path, line=1) for path in sorted(files)])


class DenseLines:
    def find_problems(self, corpus):
        for source in corpus.code_files:
            counts = count_expressions(source.tree)
            dense = sorted(
                line for line, count in counts.items() if count > self.limits.line_expressions
            )
            if dense:
                summary = f'{source.path}: {len(dense)} lines'
                worst = max(counts[line] for line in dense)
                yield Finding(detector=self.name, summary=summary, measure=worst)


def rank(loads, top):
    named = sorted(loads, key=NAME_ORDER)
    return heapq.nlargest(top or len(named), named, key=LOAD_ORDER)
