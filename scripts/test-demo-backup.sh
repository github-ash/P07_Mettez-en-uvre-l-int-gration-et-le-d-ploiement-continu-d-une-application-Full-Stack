#!/usr/bin/env bash
set -euo pipefail

source_url="${1:-http://127.0.0.1:8080}"
target_port="${ORION_RESTORE_TEST_PORT:-18083}"
target_url="http://127.0.0.1:${target_port}"
project="orion-restore-test-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-$$}"
python_cmd="${PYTHON:-python3}"
temp_dir="$(mktemp -d)"

existing="$(docker compose -p "$project" -f docker-compose.yml ps -aq)"
if [[ -n "$existing" ]]; then
  echo "Projet de test déjà présent : $project" >&2
  rmdir "$temp_dir"
  exit 1
fi

cleanup() {
  docker compose -p "$project" -f docker-compose.yml down
  rm -f "$temp_dir/source.json" "$temp_dir/restored.json"
  rmdir "$temp_dir"
}
trap cleanup EXIT

"$python_cmd" scripts/demo_backup.py export --url "$source_url" --file "$temp_dir/source.json"
CRM_PORT="$target_port" docker compose -p "$project" -f docker-compose.yml up --detach --no-build
curl -fsS --retry 30 --retry-all-errors --retry-delay 2 --connect-timeout 2 \
  "$target_url/api/persons" > /dev/null

curl -fsS "$target_url/api/persons" | "$python_cmd" -c \
  'import json,sys; p=json.load(sys.stdin)["_embedded"]["persons"]; assert len(p)==1 and p[0]["id"]==1 and p[0]["email"]=="jdoe@example.net"'
curl -fsS "$target_url/api/organizations" | "$python_cmd" -c \
  'import json,sys; o=json.load(sys.stdin)["_embedded"]["organizations"]; assert len(o)==1 and o[0]["id"]==1 and o[0]["name"]=="Orion Incorporated"'

if "$python_cmd" scripts/demo_backup.py restore --url "$target_url" --file "$temp_dir/source.json"; then
  echo "La restauration doit refuser une cible non vide." >&2
  exit 1
fi

curl -fsS -X DELETE "$target_url/api/organizations/1/persons/1" > /dev/null
curl -fsS -X DELETE "$target_url/api/persons/1" > /dev/null
curl -fsS -X DELETE "$target_url/api/organizations/1" > /dev/null
"$python_cmd" scripts/demo_backup.py restore --url "$target_url" --file "$temp_dir/source.json"
"$python_cmd" scripts/demo_backup.py export --url "$target_url" --file "$temp_dir/restored.json"

"$python_cmd" - "$temp_dir/source.json" "$temp_dir/restored.json" <<'PY'
import json
import sys

def canonical(path):
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    people = {p["id"]: json.dumps(p["fields"], sort_keys=True) for p in data["persons"]}
    organizations = [
        json.dumps({"fields": org["fields"], "persons": sorted(people[i] for i in org["person_ids"])}, sort_keys=True)
        for org in data["organizations"]
    ]
    return sorted(people.values()), sorted(organizations)

if canonical(sys.argv[1]) != canonical(sys.argv[2]):
    raise SystemExit("La restauration ne correspond pas aux données exportées.")
print("Restauration vérifiée : attributs et associations identiques.")
PY
