#!/bin/sh
# At the start of a session in a repo set up with level, runs `level repo check` at the pinned version and, when it
# does not pass, such as with a copy of the rules an earlier level left in .level/, tells the agent so
# (blueprint/level/cli D003). level ships no git hook, so this is where it shows. Says nothing when all is well, or
# outside such a repo.
export LC_ALL=C
cat >/dev/null  # the hook's input, not needed
dir=${CLAUDE_PROJECT_DIR:-$(pwd)}
root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || exit 0
. "$(dirname -- "$0")/../lib/pin.sh"
has_section "$root/$SETTINGS" || exit 0  # rules.sh speaks up for a repo that has only the old file
# The version could not be fetched a moment ago: rules.sh says so, and this would only try the network again.
pin=$(pin_of "$root/$SETTINGS")
[ -n "$pin" ] && ! older "$pin" "$SINCE" || exit 0  # rules.sh says so
[ ! -f "$(cache_dir)/rules/level--v$pin/CONTRACTS.md" ] && failed_lately "$pin" && exit 0
reply=$(cd "$root" && "${LEVEL:-$(dirname -- "$0")/../bin/level}" repo check 2>&1)
case $reply in
  *'"ok": true'*) exit 0 ;;
  *'"error": "environment"'* | *'"error": "internal"'*) ran= ;;
  *'"ok": false'*) ran=1 ;;
  *) ran= ;;
esac
if [ -n "$ran" ]; then
  text="level repo check did not pass in this repo, so the rules loaded may not be the ones its pinned version ships. Tell the user, and show them its reply: $reply"
else
  text="level could not run in this repo, so it could not check the repo against its pinned version. Tell the user, and show them what it printed: ${reply:-nothing}"
fi
printf '%s' "$text" | tr -d '\000-\010\013-\037\200-\377' | awk -v RS='\001' '{
  gsub(/\\/, "\\\\"); gsub(/"/, "\\\""); gsub(/\t/, "\\t"); gsub(/\n/, "\\n")
  printf "{\"hookSpecificOutput\": {\"hookEventName\": \"SessionStart\", \"additionalContext\": \"%s\"}}\n", $0
}'
