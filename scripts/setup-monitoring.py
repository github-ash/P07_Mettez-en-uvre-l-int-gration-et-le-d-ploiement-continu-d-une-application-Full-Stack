#!/usr/bin/env python3
"""Install the local demonstration dashboard and its Discover data view."""

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from demo_backup import api_url


def call(base, path, method="GET", body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = Request(
        base + path,
        data=data,
        method=method,
        headers={"kbn-xsrf": "orion", "Content-Type": "application/json"},
    )
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description="Installer le tableau de bord Orion local.")
    parser.add_argument("--url", default="http://127.0.0.1:5601", help="Origine HTTP locale de Kibana")
    args = parser.parse_args()
    try:
        base = api_url(args.url)
        try:
            view = call(base, "/api/data_views/data_view/orion-logs")["data_view"]
        except HTTPError as exc:
            if exc.code != 404:
                raise
            view = call(base, "/api/data_views/data_view", "POST", {
                "data_view": {
                    "id": "orion-logs",
                    "title": "orion-logs-*",
                    "name": "Orion - Journaux",
                    "timeFieldName": "@timestamp",
                }
            })["data_view"]
        if view["title"] != "orion-logs-*" or view["timeFieldName"] != "@timestamp":
            raise ValueError("La vue orion-logs existe avec une configuration différente.")
        path = Path(__file__).resolve().parents[1] / "monitoring" / "dashboard.json"
        with path.open(encoding="utf-8") as file:
            dashboard = json.load(file)
        call(base, "/api/dashboards/orion-microcrm", "PUT", dashboard)
        print(f"Tableau de bord : {base}/app/dashboards#/view/orion-microcrm")
    except (OSError, ValueError, KeyError, TypeError, HTTPError, URLError) as exc:
        print(f"Échec : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
