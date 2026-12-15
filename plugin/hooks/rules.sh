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
# The rules are the repo's .level/CONTRACTS.md, with each "@<path>" line replaced by that file under .level/, and the
# mark line level writes on each file dropped. Outside a repo that has .level/CONTRACTS.md it prints nothing.
# It needs only sh, git and awk, so another tool can copy it: change INDEX, NAME and BUDGET.
export LC_ALL=C
INDEX=.level/CONTRACTS.md
NAME="level's rules"
BUDGET=9000

event=$1 slot=$2 slots=$3
cat >/dev/null  # the hook's input, not needed

dir=${CLAUDE_PROJECT_DIR:-$(pwd)}
root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || exit 0
[ -f "$root/$INDEX" ] || exit 0
base=$(dirname -- "$root/$INDEX")

expand() {
  awk -v base="$base" '
    function body(path,   line, n) {
      n = 0
      while ((getline line < path) > 0) {
        n++
        if (n == 1 && line ~ /wrote this file/) continue
        print line
      }
      close(path)
    }
    FNR == 1 && /wrote this file/ { next }
    /^@[^ ]+$/ { body(base "/" substr($0, 2)); next }
    { print }
  ' "$root/$INDEX"
}

expand | awk -v want="$slot" -v slots="$slots" -v budget="$BUDGET" -v event="$event" -v name="$NAME" -v idx="$INDEX" '
  function flush() { if (cur != "") { parts[++n] = cur; cur = "" } }
  function add(block,   room) {
    # A rule goes whole into the next part when it fits one; a rule larger than a part fills parts as it goes.
    if (cur != "" && length(cur) + length(block) > budget && length(block) <= budget) flush()
    while (length(cur) + length(block) > budget) {
      room = budget - length(cur)
      parts[++n] = cur substr(block, 1, room); cur = ""; block = substr(block, room + 1)
    }
    cur = cur block
  }
  function json(s,   out, i, c) {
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
