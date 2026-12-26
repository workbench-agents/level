# Sourced by bin/level and the hooks: the version of level a repo pins, where level's cache is, and
# whether a fetch into it failed a moment ago.

# pin_of <file>: the version key of the file's [level] table, or nothing when it pins none. level itself checks the
# file; this only picks the release. [ \t] rather than a character class, for old awks.
pin_of() {
  tr -d '\r' <"$1" | awk '
    /^[ \t]*\[/ { inside = ($0 ~ /^[ \t]*\[[ \t]*"?level"?[ \t]*\][ \t]*(#.*)?$/); next }
    inside && /^[ \t]*version[ \t]*=/ {
      if (match($0, /["\047][0-9]+\.[0-9]+\.[0-9]+["\047]/)) { print substr($0, RSTART + 1, RLENGTH - 2); exit }
    }'
}

cache_dir() {
  case ${XDG_CACHE_HOME-} in
    /*) echo "$XDG_CACHE_HOME/level" ;;
    *) echo "$HOME/.cache/level" ;;
  esac
}

# A failed fetch of a version's rules is not tried again for this long. The file says why it failed.
RETRY_MINUTES=5
failed_file() { echo "$(cache_dir)/rules/level--v$1.failed"; }
failed_lately() { [ -n "$(find "$(failed_file "$1")" -mmin "-$RETRY_MINUTES" 2>/dev/null)" ]; }
