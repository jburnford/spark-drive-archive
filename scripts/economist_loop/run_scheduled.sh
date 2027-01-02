#!/bin/bash
# Run by economist-update.service (every 6 hours, economist-update.timer): one update of the Economist sites.
# Writes update_MMDD_HHMM.log and one line on the latest run in last_run.txt; exits with the update's exit code.
# last_run.txt says "running" from the start, so a run that was killed outright still shows as unfinished.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$HERE" || exit 1
MIN_GB=${MIN_GB:-30}                      # the 1843-1869 search index needs about 17 GB; earlyoom stops jobs when memory is short
MARK='# run_scheduled.sh'                 # first line of this script's logs; logs without it are never deleted
LOG=update_$(date +%m%d_%H%M).log
START=$(date '+%Y-%m-%d %H:%M')

record() { printf '%s\n' "$1" > last_run.txt.tmp && mv last_run.txt.tmp last_run.txt; echo "$1"; }

find . -maxdepth 1 -type f -name 'update_[0-9][0-9][0-9][0-9]_[0-9][0-9][0-9][0-9].log' -mtime +60 -print0 |
while IFS= read -r -d '' f; do
  if head -n 1 "$f" | grep -qF "$MARK"; then rm -- "$f"; fi
done

echo "$MARK $START" >> "$LOG"
avail_kb=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
if [ "$avail_kb" -lt $((MIN_GB * 1024 * 1024)) ]; then
  echo "skipped: low memory ($((avail_kb / 1024 / 1024)) GB available, $MIN_GB GB wanted)" >> "$LOG"
  record "$START | exit 0 | $(tail -n 1 "$LOG") | $LOG"
  exit 0
fi

record "$START | running | $LOG"
PYTHONUNBUFFERED=1 python3 update_economist_site.py >> "$LOG" 2>&1
code=$?
last=$(grep -v '^[[:space:]]*$' "$LOG" | tail -n 1 | tr '\t' ' ' | cut -c1-300)
# the list of all the OCR, jimclifford.ca/ocr: its own step, so that a failure there leaves the site's result as it is
landing=$(PYTHONUNBUFFERED=1 timeout 2400 python3 update_landing.py 2>&1 | tail -n 1 | tr '\t' ' ' | cut -c1-250)
echo "${landing:=landing page: STOP: no answer}" >> "$LOG"
record "$START to $(date '+%H:%M') | exit $code | $last | $landing | $LOG"
exit $code
