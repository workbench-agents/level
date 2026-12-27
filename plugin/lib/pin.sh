# Sourced by bin/level and the hooks: the version of level a repo pins, where level's cache is, and
# whether a fetch into it failed a moment ago.

# The repo's settings, in one file with those of the workbench's other tools; level's are in the section [level]. Before
# it, the pin was in OLD_SETTINGS, which nothing reads any more.
SETTINGS=.workbench.toml
OLD_SETTINGS=.level.toml
SINCE=0.4.0  # the first version that reads SETTINGS; an earlier one finds no pin here

# The start of the awk programs below. It leaves of each line what is code: without comments, the inside of multi-line
# strings, and the lines within an array, where what looks like a header is not one.
SKIP='
    function code(line,   out, c, q, t) {  # sets bare too: the code without its strings, to count brackets in
      out = bare = ""
      while (line != "") {
        if (long != "") {
          t = line
          if (long == "\"\"\"") gsub(/\\./, "  ", t)
          if (!(q = index(t, long))) break
          for (q += 3; q < index(t, long) + 5 && substr(t, q, 1) == substr(long, 1, 1); q++) {}  # it may end in one or two
          line = substr(line, q); long = ""
          continue
        }
        if (!match(line, /["\047#]/)) { out = out line; bare = bare line; break }
        out = out substr(line, 1, RSTART - 1); bare = bare substr(line, 1, RSTART - 1); line = substr(line, RSTART)
        c = substr(line, 1, 1)
        if (c == "#") break
        q = substr(line, 1, 3)
        if (q == "\"\"\"" || q == "\047\047\047") { long = q; line = substr(line, 4); out = out q; continue }
        if (c == "\"") match(line, /^"([^"\\]|\\.)*"/)
        else match(line, /^\047[^\047]*\047/)
        if (RSTART == 0) break
        out = out substr(line, 1, RLENGTH); line = substr(line, RLENGTH + 1)
      }
      return out
    }
    {
      inner = (long != "" || depth > 0)
      $0 = code($0)
      if (inner || $0 !~ /^[ \t]*\[/) { depth += gsub(/\[/, "", bare) - gsub(/\]/, "", bare); if (depth < 0) depth = 0 }
      if (inner) next
    }'

# has_section <file>: whether it has the table [level], or one beneath it.
has_section() {
  [ -f "$1" ] && tr -d '\r' <"$1" | awk "$SKIP"'
    /^[ \t]*\[[ \t]*["\047]?level["\047]?[ \t]*[].]/ { found = 1; exit }
    END { exit !found }'
}

# pin_of <file>: the version key of the file's [level] table, or nothing when it pins none. That of another table, such
# as [caliper] or [caliper.release], is not it. level itself checks the file; this only picks the release. [ \t] rather
# than a character class, for old awks.
pin_of() {
  tr -d '\r' <"$1" | awk "$SKIP"'
    /^[ \t]*\[/ { inside = ($0 ~ /^[ \t]*\[[ \t]*["\047]?level["\047]?[ \t]*\][ \t]*(#.*)?$/); next }
    inside && /^[ \t]*version[ \t]*=/ {
      if (match($0, /["\047][0-9]+\.[0-9]+\.[0-9]+["\047]/)) { print substr($0, RSTART + 1, RLENGTH - 2); exit }
    }'
}

# older <version> <version>: whether the first comes before the second.
older() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -t . -k 1,1n -k 2,2n -k 3,3n | sed 1q)" = "$1" ]; }

cache_dir() {
  case ${XDG_CACHE_HOME-} in
    /*) echo "$XDG_CACHE_HOME/level" ;;
    *) echo "$HOME/.cache/level" ;;
  esac
}

# A failed fetch of a version's rules is not tried again for this long. The file says when it failed, in seconds since
# 1970, and from the second line why. A time still to come, from a clock set back, does not count.
# Seconds and not ISO-8601, as sh cannot reckon with the latter.
RETRY_MINUTES=5
failed_file() { echo "$(cache_dir)/rules/level--v$1.failed"; }
failed_lately() {
  since=$(sed 1q "$(failed_file "$1")" 2>/dev/null) now=$(date +%s)
  case $since in "" | 0* | *[!0-9]*) return 1 ;; esac
  [ "$since" -le "$now" ] && [ "$now" -lt $((since + RETRY_MINUTES * 60)) ]
}
