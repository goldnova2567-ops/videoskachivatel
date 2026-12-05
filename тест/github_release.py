"""Создать релиз на GitHub и залить в него .exe (asset).

usage: python тест/github_release.py <путь_к_exe> <версия>
"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.parse
import urllib.request

TOKEN = ""
OWNER = "goldnova2567-ops"
REPO = "videoskachivatel"


def token() -> str:
    path = os.path.join(os.path.dirname(__file__), "..", "data", "github_token.txt")
    return open(path, encoding="utf-8").read().strip()


def api(method: str, path: str, body: dict | None = None) -> dict:
    url = "https://api.github.com" + urllib.parse.quote(path, safe="/")
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token())
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "videoskachivatel")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print("HTTP", exc.code, exc.read().decode("utf-8", "replace")[:300])
        return {}


def main() -> None:
    if len(sys.argv) < 3:
        print("usage: github_release.py <exe> <version>")
        return
    exe, version = sys.argv[1], sys.argv[2]
    size = os.path.getsize(exe)
    print("exe size:", size)

    tag = "v" + version
    rel = api("POST", f"/repos/{OWNER}/{REPO}/releases",
              {"tag_name": tag, "name": tag, "body": "Готовый .exe"})
    if not rel.get("upload_url"):
        rel = api("GET", f"/repos/{OWNER}/{REPO}/releases/latest")
    upload = rel.get("upload_url", "").split("{")[0]
    if not upload:
        print("не создан релиз")
        return

    with open(exe, "rb") as fh:
        raw = fh.read()
    asset = "Videoskachivatel-" + version + ".exe"
    req = urllib.request.Request(upload + "?name=" + asset,
                                 data=raw, method="POST")
    req.add_header("Authorization", "Bearer " + token())
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/octet-stream")
    with urllib.request.urlopen(req, timeout=300) as resp:
        got = json.loads(resp.read().decode("utf-8"))
    print("asset:", got.get("browser_download_url"), got.get("size"))


if __name__ == "__main__":
    main()
