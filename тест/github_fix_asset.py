"""Перезалить .exe в релиз с ASCII-именем, удалить лишние ассеты."""
import json, os, sys, urllib.request

TOKEN = open(os.path.join(os.path.dirname(__file__), "..", "data", "github_token.txt"), encoding="utf-8").read().strip()
OWNER, REPO = "goldnova2567-ops", "videoskachivatel"
VER = sys.argv[1] if len(sys.argv) > 1 else "2.2"
EXE = sys.argv[2] if len(sys.argv) > 2 else "dist/Видеоскачиватель.exe"


def api(method, path, body=None, raw=None):
    import time
    for attempt in range(5):
        url = path if path.startswith("http") else "https://api.github.com" + path
        try:
            data = raw if raw is not None else (json.dumps(body).encode() if body else None)
            req = urllib.request.Request(url, data=data, method=method)
            req.add_header("Authorization", "Bearer " + TOKEN)
            req.add_header("Accept", "application/vnd.github+json")
            if raw is not None:
                req.add_header("Content-Type", "application/octet-stream")
            with urllib.request.urlopen(req, timeout=180) as r:
                text = r.read().decode("utf-8", "replace")
            return json.loads(text) if text else {}
        except Exception as exc:
            print("attempt", attempt + 1, exc)
            if attempt == 4:
                raise
            time.sleep(4)


rel = api("GET", f"/repos/{OWNER}/{REPO}/releases/latest")
for asset in rel.get("assets", []):
    api("DELETE", asset["url"])
    print("deleted asset", asset["name"])
upload = rel["upload_url"].split("{")[0]
with open(EXE, "rb") as fh:
    out = api("POST", upload + "?name=Videoskachivatel-" + VER + ".exe", raw=fh.read())
print("asset:", out.get("browser_download_url"), out.get("size"))
