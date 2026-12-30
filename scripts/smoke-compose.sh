#!/usr/bin/env bash
set -euo pipefail

base_url="${1:-http://127.0.0.1:8080}"

curl --silent --show-error --fail --retry 30 --retry-all-errors --retry-delay 2 \
  --connect-timeout 2 --max-time 5 "$base_url/api/persons" |
  jq -es 'length == 1 and (.[0]._embedded.persons | type == "array")' >/dev/null
curl --silent --show-error --fail "$base_url/api/organizations" |
  jq -es 'length == 1 and (.[0]._embedded.organizations | type == "array")' >/dev/null
curl --silent --show-error --fail "$base_url/" | grep -F '<app-root'
curl --silent --show-error --fail "$base_url/persons/1" | grep -F '<app-root'

printf '%s\n' "Smoke test réussi : front, route SPA et collections API."
