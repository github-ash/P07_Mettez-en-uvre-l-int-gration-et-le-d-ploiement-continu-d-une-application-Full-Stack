#!/usr/bin/env python3
"""Export and restore the demo CRM through its local REST API."""

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

PERSON_FIELDS = ("firstName", "lastName", "email", "phone", "bio")
ORGANIZATION_FIELDS = ("name",)


def api_url(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in ("localhost", "127.0.0.1", "::1")
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("L'URL doit désigner uniquement une instance HTTP locale.")
    return value.rstrip("/")


def request(base, path, method="GET", body=None, content_type=None):
    headers = {"Accept": "application/json"}
    if content_type:
        headers["Content-Type"] = content_type
    req = Request(base + path, data=body, headers=headers, method=method)
    with urlopen(req, timeout=15) as response:
        data = response.read()
        return (json.loads(data) if data else None), response.headers


def collection(base, path, name):
    result = []
    page = 0
    while True:
        separator = "&" if "?" in path else "?"
        data, _ = request(base, f"{path}{separator}size=100&page={page}")
        if not isinstance(data, dict) or not isinstance(data.get("_embedded"), dict):
            raise ValueError(f"Réponse de collection inattendue : {path}.")
        items = data["_embedded"].get(name)
        if not isinstance(items, list):
            raise ValueError(f"Collection {name} absente de la réponse : {path}.")
        result.extend(items)
        page_info = data.get("page")
        if not page_info or page + 1 >= page_info["totalPages"]:
            return result
        page += 1


def checked_id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError("Identifiant invalide dans la sauvegarde.")
    return value


def attributes(item, fields):
    if set(item) != set(fields):
        raise ValueError("Champs manquants ou inconnus dans la sauvegarde.")
    if any(value is not None and not isinstance(value, str) for value in item.values()):
        raise ValueError("Valeur de champ invalide dans la sauvegarde.")
    return item


def validate(snapshot):
    if not isinstance(snapshot, dict) or set(snapshot) != {"version", "persons", "organizations"}:
        raise ValueError("Format de sauvegarde invalide.")
    if snapshot["version"] != 1 or not isinstance(snapshot["persons"], list) or not isinstance(snapshot["organizations"], list):
        raise ValueError("Version ou collections de sauvegarde invalides.")
    person_ids = set()
    organization_ids = set()
    for person in snapshot["persons"]:
        if not isinstance(person, dict) or set(person) != {"id", "fields"} or not isinstance(person["fields"], dict):
            raise ValueError("Personne invalide dans la sauvegarde.")
        ident = checked_id(person["id"])
        if ident in person_ids:
            raise ValueError("Identifiant de personne dupliqué.")
        person_ids.add(ident)
        attributes(person["fields"], PERSON_FIELDS)
    for organization in snapshot["organizations"]:
        if not isinstance(organization, dict) or set(organization) != {"id", "fields", "person_ids"}:
            raise ValueError("Organisation invalide dans la sauvegarde.")
        if not isinstance(organization["fields"], dict) or not isinstance(organization["person_ids"], list):
            raise ValueError("Champs d'organisation invalides.")
        ident = checked_id(organization["id"])
        if ident in organization_ids:
            raise ValueError("Identifiant d'organisation dupliqué.")
        organization_ids.add(ident)
        attributes(organization["fields"], ORGANIZATION_FIELDS)
        ids = [checked_id(value) for value in organization["person_ids"]]
        if len(set(ids)) != len(ids) or not set(ids).issubset(person_ids):
            raise ValueError("Association invalide ou dupliquée dans la sauvegarde.")
    return snapshot


def snapshot(base):
    persons = collection(base, "/api/persons", "persons")
    organizations = collection(base, "/api/organizations", "organizations")
    result = {
        "version": 1,
        "persons": [
            {"id": p["id"], "fields": {key: p.get(key) for key in PERSON_FIELDS}}
            for p in persons
        ],
        "organizations": [],
    }
    for org in organizations:
        ident = checked_id(org["id"])
        members = collection(base, f"/api/organizations/{ident}/persons", "persons")
        result["organizations"].append({
            "id": ident,
            "fields": {key: org.get(key) for key in ORGANIZATION_FIELDS},
            "person_ids": [p["id"] for p in members],
        })
    return validate(result)


def create(base, name, fields):
    _, headers = request(
        base, f"/api/{name}", "POST", json.dumps(fields).encode("utf-8"), "application/json"
    )
    location = headers.get("Location")
    if not location:
        raise ValueError(f"Réponse de création sans Location pour {name}.")
    path = urlsplit(location).path
    prefix = f"/api/{name}/"
    if not path.startswith(prefix) or not path[len(prefix):].isdigit():
        raise ValueError(f"Location de création inattendue pour {name}.")
    return path


def restore(base, data):
    validate(data)
    if collection(base, "/api/persons", "persons") or collection(base, "/api/organizations", "organizations"):
        raise ValueError("La cible doit être vide ; aucune donnée n'a été modifiée.")
    person_paths = {}
    for person in data["persons"]:
        person_paths[person["id"]] = create(base, "persons", person["fields"])
    for org in data["organizations"]:
        path = create(base, "organizations", org["fields"])
        if org["person_ids"]:
            uris = "\n".join(base + person_paths[ident] for ident in org["person_ids"]) + "\n"
            request(base, path + "/persons", "PUT", uris.encode("utf-8"), "text/uri-list")


def main():
    parser = argparse.ArgumentParser(description="Sauvegarde logique de démonstration ; données fictives uniquement.")
    parser.add_argument("action", choices=("export", "restore"))
    parser.add_argument("--url", required=True, help="Origine locale HTTP du CRM")
    parser.add_argument("--file", required=True, type=Path, help="Fichier JSON de démonstration")
    args = parser.parse_args()
    try:
        base = api_url(args.url)
        if args.action == "export":
            data = snapshot(base)
            with args.file.open("x", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
                file.write("\n")
            print(f"Export : {len(data['persons'])} personne(s), {len(data['organizations'])} organisation(s).")
        else:
            with args.file.open(encoding="utf-8") as file:
                data = json.load(file)
            restore(base, data)
            print(f"Restauration : {len(data['persons'])} personne(s), {len(data['organizations'])} organisation(s).")
    except (OSError, ValueError, KeyError, TypeError, HTTPError, URLError) as exc:
        print(f"Échec : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
