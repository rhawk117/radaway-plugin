#!/usr/bin/env bash
# Lists what radaway needs on this machine and, for anything missing, how to install it.
# Exits non-zero only when a required tool is missing.

set -euo pipefail

report_tool() {
  local name=$1 required=$2 hint=$3 version
  if command -v "${name}" >/dev/null 2>&1; then
    version=$("${name}" --version 2>/dev/null | head -n 1)
    printf '  ok       %-8s %s\n' "${name}" "${version}"
    return 0
  fi
  printf '  missing  %-8s %s\n' "${name}" "${hint}"
  [[ ${required} == optional ]]
}

main() {
  local failed=0
  printf 'radaway precheck\n'
  report_tool claude required 'https://code.claude.com/docs/en/setup' || failed=1
  report_tool uv required 'https://docs.astral.sh/uv/getting-started/installation/' || failed=1
  report_tool git required 'https://git-scm.com/downloads' || failed=1
  report_tool rg optional 'ripgrep, used by the geiger-counter agent for text search: https://github.com/BurntSushi/ripgrep' || true
  if [[ ${failed} -ne 0 ]]; then
    printf 'A required tool is missing.\n'
    return 1
  fi
  printf 'Ready. uv downloads Python 3.14 and ast-grep on the first run of each launcher.\n'
}

main "$@"
