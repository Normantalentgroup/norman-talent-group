#!/bin/bash
# Makes sure the website shows the counts saved in creators.json.
# Why: GitHub does not republish a site for a save made by a job, so the job
# has to ask for it. If the page does not show the new counts in time, this
# fails, and GitHub marks the run red.
# Runs on main only (see .github/workflows/refresh-counts.yml).
set -u
URL="${URL:-https://normantalentgroup.com/creators.json}"
TRIES="${TRIES:-40}"      # 40 looks, 15 seconds apart: about 10 minutes
PAUSE="${PAUSE:-15}"
page="$(mktemp)"
matches() {
  curl -fsS --max-time 20 "$URL?look=$(date +%s)-$1" -o "$page" && cmp -s "$page" creators.json
}
if matches 0; then echo "The website already shows these counts."; exit 0; fi
echo "Asking GitHub to republish the website."
gh api -X POST "repos/$GITHUB_REPOSITORY/pages/builds" --jq .status || echo "::warning::GitHub refused the republish request."
for i in $(seq 1 "$TRIES"); do
  sleep "$PAUSE"
  if matches "$i"; then echo "The website shows the new counts."; exit 0; fi
done
echo "::error::The counts were saved but the website does not show them yet."
exit 1
