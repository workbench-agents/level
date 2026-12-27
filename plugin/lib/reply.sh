# What a hook of the plugin tells the session; sourced by the hooks, never run.

# say <event> <text>: the text as the hook's reply, in JSON. Only ASCII is kept: a tool's output may not be UTF-8.
say() {
  printf '%s' "$2" | tr -d '\000-\010\013-\037\200-\377' | awk -v RS='\001' -v event="$1" '{
    gsub(/\\/, "\\\\"); gsub(/"/, "\\\""); gsub(/\t/, "\\t"); gsub(/\n/, "\\n")
    printf "{\"hookSpecificOutput\": {\"hookEventName\": \"%s\", \"additionalContext\": \"%s\"}}\n", event, $0
  }'
}
