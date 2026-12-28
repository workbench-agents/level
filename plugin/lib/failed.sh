# Whether fetching a version's rules failed a moment ago; sourced by the hooks, after pin.sh.

# A failed fetch is not tried again for this long. The file says when it failed, in seconds since 1970, and from the
# second line why. A time still to come, from a clock set back, does not count.
# Seconds and not ISO-8601, as sh cannot reckon with the latter.
RETRY_MINUTES=5
failed_file() { echo "$(cache_dir level)/rules/level--v$1.failed"; }
failed_lately() {
  since=$(sed 1q "$(failed_file "$1")" 2>/dev/null) now=$(date +%s)
  case $since in "" | 0* | *[!0-9]*) return 1 ;; esac
  [ "$since" -le "$now" ] && [ "$now" -lt $((since + RETRY_MINUTES * 60)) ]
}
