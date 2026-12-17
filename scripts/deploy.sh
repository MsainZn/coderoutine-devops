#!/usr/bin/env bash
# Deploy one container image to a Render web service and verify it.
#
# Usage:  scripts/deploy.sh ghcr.io/msainzn/coderoutine-devops:<commit-sha>
# Needs:  DEPLOY_HOOK  Render deploy hook URL of the target service (secret)
#         APP_URL      public URL of the same service
#
# The script asks Render to run the given image, then calls /health until
# the service reports the commit SHA of that image (smoke test). It fails if
# the new version is not live after 15 minutes.
set -euo pipefail

image="$1"
expected="${image##*:}"
: "${DEPLOY_HOOK:?DEPLOY_HOOK is not set for this environment}"
: "${APP_URL:?APP_URL is not set for this environment}"

encoded=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$image")
started=$(date +%s)
echo "Requesting deployment of ${image}"
curl --fail --silent --show-error -X POST "${DEPLOY_HOOK}&imgURL=${encoded}" > /dev/null

deadline=$((started + 900))
while true; do
  body=$(curl --silent --max-time 20 "${APP_URL}/health" || true)
  if [[ "$body" == *"\"version\":\"${expected}\""* ]]; then
    break
  fi
  if (( $(date +%s) > deadline )); then
    echo "::error::${APP_URL} did not report version ${expected} within 15 minutes. Last answer: ${body}"
    exit 1
  fi
  sleep 15
done

seconds=$(( $(date +%s) - started ))
echo "Smoke test passed: ${APP_URL}/health answered ${body}"
{
  echo "### Deployment verified"
  echo "| Item | Value |"
  echo "|---|---|"
  echo "| Repository | ${GITHUB_REPOSITORY:-local} |"
  echo "| Image | \`${image}\` |"
  echo "| URL | ${APP_URL} |"
  echo "| /health | \`${body}\` |"
  echo "| Time until live | ${seconds} s |"
  echo "| Finished | $(date -u '+%Y-%m-%d %H:%M UTC') |"
} >> "${GITHUB_STEP_SUMMARY:-/dev/stdout}"
