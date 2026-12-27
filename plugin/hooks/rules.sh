#!/bin/sh
# level's rules, loaded into the agent's context in slots (blueprint/level/plugin D003).
#
#   rules.sh <event> <slot> <slots>
#
# Claude Code cuts one hook's text at about 10,000 characters, so the rules go out in parts: each hook entry runs this
# script with its own slot number, and slot k prints part k of the expanded rules, cut at a rule's boundary (a line
# starting "## ") and under BUDGET bytes. The parts arrive in no fixed order; the rules do not depend on order. When
# there are more parts than slots, the last slot says which were not loaded.
#
# The rules are those of the version the repo pins in .workbench.toml, [level] version, kept in the user's cache, a folder
# for each version, so only the first session on a version fetches anything (blueprint/level/plugin D007). The index's
# "@<path>" lines are replaced by the files they name. In a repo that still has its pin in .level.toml, the first slot
# says that the repo needs to move. In a repo with neither it prints nothing.
# When the rules cannot be loaded, the first slot says so and the others are silent. Fetching them is given
# FETCH_SECONDS, less than the 60 hooks.json gives the hook, and a fetch that fails is not tried again by any session or
# subagent for a few minutes (failed_lately in lib/pin.sh), which are told why meanwhile (D010).
# It needs only sh, git and awk once the version is in the cache.
export LC_ALL=C
INDEX=CONTRACTS.md
NAME="level's rules"
BUDGET=9000
FETCH_SECONDS=45

event=$1 slot=$2 slots=$3
cat >/dev/null  # the hook's input, not needed

dir=${CLAUDE_PROJECT_DIR:-$(pwd)}
root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || exit 0
here=$(dirname -- "$0")
. "$here/../lib/pin.sh"
. "$here/../lib/bounded.sh"

# emit <text>: the text as the hook's reply, in JSON. Only ASCII is kept: a tool's output may not be UTF-8.
emit() {
  printf '%s' "$1" | tr -d '\000-\010\013-\037\200-\377' | awk -v RS='\001' -v event="$event" '{
    gsub(/\\/, "\\\\"); gsub(/"/, "\\\""); gsub(/\t/, "\\t"); gsub(/\n/, "\\n")
    printf "{\"hookSpecificOutput\": {\"hookEventName\": \"%s\", \"additionalContext\": \"%s\"}}\n", event, $0
  }'
}

not_loaded() {
  [ "$slot" = 1 ] && emit "level's rules were not loaded in this repo, so none of them bind this session. Tell the user, and show them why: $1"
  exit 0
}

# The files an index names, one on each line, without the "@".
named() {
  tr -d '\r' <"$1" | sed -n 's/^@[[:space:]]*//p' | sed 's/[[:space:]]*$//'
}

# Every file the index in $base names is there: a cache some cleaner went through is written again.
complete() {
  [ -f "$base/$INDEX" ] || return 1
  missing=$(named "$base/$INDEX" | while IFS= read -r path; do [ -f "$base/$path" ] || echo "$path"; done)
  [ -z "$missing" ]
}

if ! has_section "$root/$SETTINGS"; then
  [ -f "$root/$OLD_SETTINGS" ] || exit 0
  not_loaded "this repo pins level in $OLD_SETTINGS, which level no longer reads: the pin goes in $SETTINGS at the repo's root, one file for the workbench's tools, as version in [level]. If the repo's main branch has $SETTINGS already, bring it in. If not, the repo needs to move, in a PR of its own and when the user says so: delete $OLD_SETTINGS and run level repo setup, which writes [level]."
fi
pin=$(pin_of "$root/$SETTINGS")
[ -n "$pin" ] || not_loaded "$SETTINGS pins no version of level that the plugin can read: it needs a line version = \"<x.y.z>\" in its [level] table."
base=$(cache_dir)/rules/level--v$pin
failed=$(failed_file "$pin")  # why the last fetch failed
if complete; then
  [ ! -f "$failed" ] || rm -f "$failed"
else
  if ! failed_lately "$pin"; then
    reply=$(cd "$root" && bounded "$FETCH_SECONDS" "${LEVEL:-$here/../bin/level}" rules write "$base" 2>&1)
    status=$?
    if complete; then
      rm -f "$failed"
    else
      case $reply in
        *'"error": "usage"'* | *'"error": "no_pin"'*) not_loaded "level $pin is older than 0.4.0 and does not read $SETTINGS. Move the repo to a newer level (the skill level:init says how)." ;;
      esac
      did="did not write them into $base"
      [ "$status" = 124 ] && did="$did within $FETCH_SECONDS seconds and was stopped, as on a network that hangs"
      why="at $(date -u +%Y-%m-%dT%H:%M:%SZ), level $pin $did. It printed: $(printf '%s' "${reply:-nothing}" | head -c 3000)."
      # Only a failed fetch is remembered. Without uv nothing was fetched, and a refusal of level's own, such as
      # bad_settings, is about this repo, while the file is read in every repo on the version.
      command -v uvx >/dev/null 2>&1 || not_loaded "$why"
      case $reply in *'"error": "environment"'*) ;; *'"ok": false'*) not_loaded "$why" ;; esac
      # The slots run side by side, and one that fetched may be about to finish: its files serve them all. Each writes
      # a file of its own and moves it into place, so none reads half a reason.
      sleep 2
      if complete; then
        rm -f "$failed"
      else
        { mkdir -p "$(dirname -- "$failed")" && printf '%s\n%s\n' "$(date +%s)" "$why" >"$failed.$$" && mv -f "$failed.$$" "$failed"; } 2>/dev/null ||
          not_loaded "$why"
      fi
    fi
  fi
  complete || not_loaded "$(sed 1d "$failed") It is not tried again for $RETRY_MINUTES minutes from then; to try sooner, delete $failed and start a session."
fi

# The index, with each "@<path>" line replaced by that file beside it. A path that leaves the folder or names no readable file is not loaded, and a line says so. Carriage returns and control characters
# other than tab and newline are dropped, so the text is always valid JSON once escaped.
body() {
  cat "$1"
  echo
}

expand() {
  body "$base/$INDEX" | while IFS= read -r line || [ -n "$line" ]; do
    line=$(printf '%s' "$line" | tr -d '\r')
    case $line in
      @*)
        path=$(printf '%s' "${line#@}" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
        case /$path/ in
          */../*) echo "(level: $path, named in $INDEX, leaves its folder and was not loaded.)" ;;
          *) if [ -f "$base/$path" ] && [ -r "$base/$path" ]; then body "$base/$path"
             else echo "(level: $path, named in $INDEX, could not be read and was not loaded.)"; fi ;;
        esac ;;
      *) printf '%s\n' "$line" ;;
    esac
  done | tr -d '\000-\010\013-\037'
}

expand | awk -v want="$slot" -v slots="$slots" -v budget="$BUDGET" -v event="$event" -v name="$NAME" -v idx="$base/$INDEX" '
  function flush() { if (cur != "") { parts[++n] = cur; cur = "" } }
  function add(block,   room) {
    # A rule goes whole into the next part when it fits one; a rule larger than a part fills parts as it goes.
    if (cur != "" && length(cur) + length(block) > budget && length(block) <= budget) flush()
    while (length(cur) + length(block) > budget) {
      room = budget - length(cur)
      # Never cut inside a UTF-8 character: back off while the next byte continues one.
      while (room > 1 && substr(block, room + 1, 1) >= "\200" && substr(block, room + 1, 1) < "\300") room--
      parts[++n] = cur substr(block, 1, room); cur = ""; block = substr(block, room + 1)
    }
    cur = cur block
  }
  function json(s) {
    gsub(/\\/, "\\\\", s); gsub(/"/, "\\\"", s); gsub(/\t/, "\\t", s); gsub(/\r/, "\\r", s); gsub(/\n/, "\\n", s)
    return s
  }
  /^## / { add(block); block = "" }
  { block = block $0 "\n" }
  END {
    add(block); flush()
    if (want > n) exit 0
    text = name ", part " want " of " n ":\n\n" parts[want]
    if (want == slots && n > slots)
      text = text "\nParts " (slots + 1) " to " n " of " name " did not fit the hook slots: read " idx " and the files it names."
    printf "{\"hookSpecificOutput\": {\"hookEventName\": \"%s\", \"additionalContext\": \"%s\"}}\n", event, json(text)
  }
'
