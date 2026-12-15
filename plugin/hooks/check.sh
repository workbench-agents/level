#!/bin/sh
# At the start of a session in a repo set up with level, runs `level repo check` at the pinned version and, when the
# rules in .level/ are not as that version writes them, tells the agent so (blueprint/level/cli D003). level ships no
# git hook, so this is where drift shows. Says nothing when all is well, or outside such a repo.
export LC_ALL=C
cat >/dev/null  # the hook's input, not needed
dir=${CLAUDE_PROJECT_DIR:-$(pwd)}
root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || exit 0
[ -f "$root/.level.toml" ] || exit 0
reply=$(cd "$root" && "${LEVEL:-$(dirname -- "$0")/../bin/level}" repo check 2>&1)
case $reply in
  *'"ok": true'*) exit 0 ;;
  *'"error": "drift"'* | *'"error": "bad_settings"'* | *'"error": "version_mismatch"'* | *'"error": "not_a_file"'*)
    text="level repo check did not pass in this repo, so the rules loaded from .level/ may not be the ones its pinned version ships. Tell the user, and show them its reply: $reply" ;;
  *)
    text="level could not run in this repo, so it could not check the rules in .level/ against its pinned version (they were still loaded). Tell the user, and show them what it printed: ${reply:-nothing}" ;;
esac
printf '%s' "$text" | tr -d '\000-\010\013-\037' | awk -v RS='\001' '{
  gsub(/\\/, "\\\\"); gsub(/"/, "\\\""); gsub(/\t/, "\\t"); gsub(/\n/, "\\n")
  printf "{\"hookSpecificOutput\": {\"hookEventName\": \"SessionStart\", \"additionalContext\": \"%s\"}}\n", $0
}'
