"""тест/github_publish.py — создать репозиторий и залить код через GitHub API.

Токен читается из data/github_token.txt (не попадает в репозиторий).
Загружает только файлы из Архив\\github-репозиторий.

    python -m тест.github_publish --owner goldnova2567-ops --name videoskachivatel
"""

from __future__ import annotations

import argparse
import base64
import json
import pathlib
import sys
import urllib.parse
import urllib.request
import urllib.error

TOKEN_FILE = pathlib.Path(__file__).resolve().parent.parent / "data" / "github_token.txt"
API = "https://api.github.com"


def api(method: str, path: str, payload: dict | None = None) -> dict:
    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    req = urllib.request.Request(
        API + urllib.parse.quote(path, safe="/"),
        method=method,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "User-Agent": "Videoskachivatel-uploader",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return {}
            body = exc.read().decode("utf-8", errors="replace")
            raise SystemExit(f"HTTP {exc.code} {path}: {body[:400]}") from exc
        except (TimeoutError, OSError) as exc:
            if attempt == 2:
                raise SystemExit(f"сеть: {path}: {exc}") from exc


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--owner", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--src", default=str(pathlib.Path(__file__).resolve().parent.parent
                                       / "Архив" / "github-репозиторий"))
    p.add_argument("--private", action="store_true")
    args = p.parse_args()

    me = api("GET", "/user")
    print("токен принадлежит:", me.get("login"))

    repo = api("GET", f"/repos/{args.owner}/{args.name}")
    if repo.get("name") == args.name:
        print("репозиторий уже существует")
    else:
        created = api("POST", "/user/repos", {
            "name": args.name,
            "description": "Видеоскачиватель — автономный загрузчик видео (yt-dlp + Tkinter), версия 2.1",
            "private": bool(args.private),
            "auto_init": False,
        })
        print("создан:", created.get("full_name"), created.get("html_url"))

    src = pathlib.Path(args.src)
    files = sorted(p for p in src.rglob("*") if p.is_file())
    uploaded = 0
    skipped = 0
    for f in files:
        rel = f.relative_to(src).as_posix()
        data = base64.b64encode(f.read_bytes()).decode("ascii")
        # существующий файл нужно обновить с его sha
        existing = api("GET", f"/repos/{args.owner}/{args.name}/contents/{rel}")
        body = {"message": f"Обновлен файл {rel}", "content": data}
        if existing.get("sha"):
            body["sha"] = existing["sha"]
        res = api("PUT", f"/repos/{args.owner}/{args.name}/contents/{rel}", body)
        if res.get("commit"):
            uploaded += 1
        else:
            skipped += 1
            print("не загрузился:", rel)
    print(f"загружено файлов: {uploaded}, пропущено: {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
