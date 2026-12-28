#!/bin/bash
# usage: leaders_run.sh YYYY-MM-DD OUTFILE  : one-time key, run the list on GitHub, open it here
set -e
R=repos/adityalanghe27-ctrl/niffty-paper-trading-; K=$(mktemp -d); trap 'rm -rf "$K"' EXIT
openssl req -x509 -newkey rsa:3072 -nodes -keyout $K/k -out $K/c -days 2 -subj /CN=leaders 2>/dev/null
OLD=$(gh api "$R/actions/workflows/leaders.yml/runs?per_page=1" --jq '.workflow_runs[0].id // 0')
gh api -X POST $R/actions/workflows/leaders.yml/dispatches -f ref=main -f "inputs[day]=$1" -f "inputs[cert]=$(cat $K/c)"
for i in $(seq 50); do sleep 10; L=$(gh api "$R/actions/workflows/leaders.yml/runs?per_page=1" --jq '.workflow_runs[0]|"\(.id) \(.status) \(.conclusion)"'); set -- $1 $2 $L; [ "$3" != "$OLD" ] && [ "$4" = completed ] && break; done
echo "run $3 $4 $5"
J=$(gh api $R/actions/runs/$3/jobs --jq '.jobs[0].id'); gh api $R/actions/jobs/$J/logs | cut -c30- | tr -d '\r' > $K/log
grep -E '^(DONE|Stopped)' $K/log || true
sed -n '/^-----BEGIN CMS-----/,/^-----END CMS-----/p' $K/log > $K/m
openssl cms -decrypt -inform PEM -inkey $K/k -in $K/m -out $2
