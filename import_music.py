import json, pathlib, tempfile, urllib.request, zipfile, shutil, hashlib, datetime
ROOT = pathlib.Path(__file__).resolve().parent
tracks = json.loads((ROOT / "catalog.json").read_text())["tracks"]
def download(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, tmp.open("wb") as out:
            shutil.copyfileobj(response, out)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
sources = sorted({t["source"] for t in tracks})
for source in sources:
    for name in ("README.md", "LICENSE"):
        download(f"https://raw.githubusercontent.com/{source}/main/{name}", ROOT / "licence-evidence" / source / name)
with tempfile.TemporaryDirectory() as tmp:
    archive = pathlib.Path(tmp) / "openlofi.zip"
    download("https://github.com/btahir/open-lofi/releases/latest/download/openlofi.zip", archive)
    with zipfile.ZipFile(archive) as z:
        by_name = {pathlib.PurePosixPath(n).name: n for n in z.namelist() if not n.endswith("/")}
        for t in tracks:
            dest = ROOT / "music" / t["source"].split("/")[-1] / t["filename"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                continue
            if t["source"] == "btahir/open-lofi":
                with z.open(by_name[t["filename"]]) as src, dest.open("wb") as out:
                    shutil.copyfileobj(src, out)
            else:
                download(f"https://raw.githubusercontent.com/{t['source']}/main/mp3/{t['filename']}", dest)
for playlist in sorted({t["playlist"] for t in tracks}):
    for approved in (False, True):
        folder = ROOT / "playlists" / ("approved" if approved else "audition")
        folder.mkdir(parents=True, exist_ok=True)
        selected = [t for t in tracks if t["playlist"] == playlist and (not approved or t["status"] == "approved")]
        lines = ["#EXTM3U"] + ["../../music/" + t["source"].split("/")[-1] + "/" + t["filename"] for t in selected]
        (folder / (playlist + ".m3u")).write_text("\n".join(lines) + "\n", encoding="utf-8")
evidence = [{"title":t["title"],"source":t["source"],"license":t["license"],"status":t["status"],"sha256":hashlib.sha256((ROOT / "music" / t["source"].split("/")[-1] / t["filename"]).read_bytes()).hexdigest()} for t in tracks]
(ROOT / "licence-evidence" / "download-register.json").write_text(json.dumps({"recorded_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"tracks":evidence},indent=2))
print(f"Imported {len(tracks)} candidate tracks; approved playlists contain only reviewed tracks.")
