#!/bin/sh
# Runs roster.py on one Agent call, within a time limit.
# When the roster cannot run, a radaway agent's dispatch is refused and any other goes through.
set -u

here=$(cd -- "$(dirname -- "$0")" && pwd -P)
limit_seconds=${RADAWAY_DISPATCH_SECONDS:-8}
input=$(cat)

run_roster() {
  exec uv run --quiet --script "${here}/roster.py"
}

run_roster_within_limit() {
  printf '%s' "${input}" | run_roster &
  roster=$!
  { sleep "${limit_seconds}" && kill "${roster}"; } >/dev/null 2>&1 &
  timer=$!
  wait "${roster}"
  status=$?
  kill "${timer}" 2>/dev/null
  return "${status}"
}

if output=$(run_roster_within_limit); then
  test -z "${output}" || printf '%s\n' "${output}"
  exit 0
fi

compact=$(printf '%s' "${input}" | tr -d '[:space:]')
case ${compact} in
  *'"agent_type":"radaway:'*)
    printf '%s\n' 'radaway: the roster hook could not run, so this dispatch by a radaway agent is refused' >&2
    exit 2
    ;;
esac
printf '%s\n' 'radaway: the roster hook could not run, so this dispatch was not checked' >&2
exit 0
