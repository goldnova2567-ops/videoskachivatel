"""Залить в релиз GitHub два файла: установщик и портабльный exe.

usage: python тест/github_publish_two.py [--version 2.3]
Версия по умолчанию берётся из core/config.py (APP_VERSION).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.config import APP_VERSION  # noqa: E402

OWNER = "goldnova2567-ops"
REPO = "videoskachivatel"
VERSION = APP_VERSION


def token() -> str:
    path = os.path.join(os.path.dirname(__file__), "..", "data", "github_token.txt")
    return open(path, encoding="utf-8").read().strip()


def api(method: str, path: str, body: dict | None = None) -> dict:
    url = path if path.startswith("http") else "https://api.github.com" + urllib.parse.quote(path, safe="/")
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token())
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "videoskachivatel")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            print("HTTP", exc.code, exc.read().decode("utf-8", "replace")[:200])
            if exc.code in (404, 422):
                return {}
        except Exception as exc:
            print("ошибка:", exc)
    return {}


def upload(upload_url: str, name: str, path: str) -> dict:
    with open(path, "rb") as fh:
        raw = fh.read()
    req = urllib.request.Request(upload_url + "?name=" + urllib.parse.quote(name),
                                 data=raw, method="POST")
    req.add_header("Authorization", "Bearer " + token())
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/octet-stream")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                got = json.loads(resp.read().decode("utf-8"))
                print("загружен:", got.get("browser_download_url"), got.get("size"))
                return got
        except Exception as exc:
            print("не получилось (попытка", attempt + 1, "):", exc)
    return {}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--version", default=VERSION, help="Версия релиза (по умолчанию APP_VERSION)")
    args = p.parse_args()
    version = args.version

    root = os.path.dirname(os.path.abspath(__file__))
    dist = os.path.join(root, "..", "dist")
    files = {
        f"Videoskachivatel-{version}-setup.exe": os.path.join(dist, f"Видеоскачиватель-{version}-установщик.exe"),
        f"Videoskachivatel-{version}-portable.exe": os.path.join(dist, f"Видеоскачиватель-{version}-portable.exe"),
    }
    for name, path in files.items():
        if not os.path.isfile(path):
            raise SystemExit(f"нет файла: {path}")
        print(name, os.path.getsize(path))

    rel = api("GET", f"/repos/{OWNER}/{REPO}/releases/tags/v{version}")
    if not rel:
        rel = api("POST", f"/repos/{OWNER}/{REPO}/releases",
                  {"tag_name": f"v{version}", "name": f"v{version}", "body": ""})
    upload_url = rel.get("upload_url", "").split("{")[0]
    if not upload_url:
        print("релиз не найден")
        return

    for asset in rel.get("assets", []):
        print("удаляю старый ассет:", asset["name"])
        api("DELETE", asset["url"])

    for name, path in files.items():
        upload(upload_url, name, path)

    body = (
        f"**{version}** — два файла:\n"
        f"- `Videoskachivatel-{version}-setup.exe` — установщик (выбор папки, ярлык, Uninstall.bat)\n"
        f"- `Videoskachivatel-{version}-portable.exe` — портабльный: запустил и работает\n"
    )
    api("PATCH", f"/repos/{OWNER}/{REPO}/releases/{rel['id']}", {"body": body})
    print("готово")


if __name__ == "__main__":
    main()
