#!/usr/bin/env python3
"""Download candidate music, never automatically approve it for shop playback."""
import argparse, hashlib, json, pathlib, shutil, subprocess, sys, tempfile, urllib.request, zipfile, webbrowser
from urllib.parse import quote
ROOT = pathlib.Path(__file__).resolve().parent
ALBUMS = {"Townies":"townies","Everything Hurts":"everything-hurts","Makeshift Salvation":"makeshift-salvation","Music From The Vault":"music-from-the-vault","Mouth Music":"mouth-music"}
p=argparse.ArgumentParser()
p.add_argument("--fma-zips", type=pathlib.Path, default=pathlib.Path.home()/"Downloads")
p.add_argument("--open-fma",action="store_true",help="Open official album pages for manual licence confirmation and download")
args=p.parse_args()
music=ROOT/"music"
evidence=ROOT/"licence-evidence"
evidence.mkdir(exist_ok=True)
errors=[]
def download(url,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and path.stat().st_size>0: return
    part=path.with_suffix(path.suffix+".part")
    try:
        with urllib.request.urlopen(url,timeout=120) as src,part.open("wb") as dst:
            shutil.copyfileobj(src,dst)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
def attempt(url,path):
    try: download(url,path); return True
    except Exception as e: errors.append(f"{url}: {e}"); return False
def extract(z,member,dst):
    if dst.exists() and dst.stat().st_size>0: return
    dst.parent.mkdir(parents=True,exist_ok=True)
    part=dst.with_suffix(dst.suffix+".part")
    try:
        with z.open(member) as src,part.open("wb") as out: shutil.copyfileobj(src,out)
        part.replace(dst)
    finally: part.unlink(missing_ok=True)
tracks=json.loads((ROOT/"catalog.json").read_text())["tracks"]
for source in sorted({t["source"] for t in tracks}):
    for name in ("LICENSE","README.md"):
        attempt(f"https://raw.githubusercontent.com/{source}/main/{name}",evidence/source/name)
lofi=[t for t in tracks if t["source"]=="btahir/open-lofi"]
def target(t): return music/t["source"].split("/")[-1]/t["filename"]
if any(not target(t).exists() for t in lofi):
    archive=ROOT/".download-cache"/"openlofi.zip"
    if attempt("https://github.com/btahir/open-lofi/releases/latest/download/openlofi.zip",archive):
        try:
            with zipfile.ZipFile(archive) as z:
                members={pathlib.PurePosixPath(n).name:n for n in z.namelist()}
                for t in lofi:
                    try: extract(z,members[t["filename"]],target(t))
                    except Exception as e: errors.append(f"{t['title']}: {e}")
        except Exception as e: errors.append(str(e)); archive.unlink(missing_ok=True)
for t in tracks:
    if t["source"]=="uncle-sheepsky/duru-ai-cc0-bgm":
        attempt(f"https://raw.githubusercontent.com/{t['source']}/main/mp3/{quote(t['filename'])}",target(t))
def norm(s): return "".join(c.lower() for c in s if c.isalnum())
fma=[]
for album,slug in ALBUMS.items():
    url=f"https://freemusicarchive.org/music/holiznacc0/{slug}/"
    folder=music/"HoliznaCC0"/slug
    folder.mkdir(parents=True,exist_ok=True)
    # Accept official album ZIPs downloaded by the user. Never bypass FMA login or licence confirmation.
    candidates=[z for z in args.fma_zips.glob("*.zip") if norm(album) in norm(z.stem)]
    for archive in candidates:
        try:
            with zipfile.ZipFile(archive) as z:
                for member in z.namelist():
                    name=pathlib.PurePosixPath(member).name
                    if name.lower().endswith(".mp3"): extract(z,member,folder/name)
        except Exception as e: errors.append(f"{archive}: {e}")
    mp3s=sorted(folder.glob("*.mp3"))
    if not mp3s:
        print(f"FMA album needs official download: {album}\n  {url}")
        if args.open_fma: webbrowser.open(url)
    for file in mp3s:
        fma.append({"title":file.stem,"artist":"HoliznaCC0","album":album,"source_url":url,"path":str(file.relative_to(ROOT)),"license":"unverified","status":"pending_review"})
local=[{**t,"path":str(target(t).relative_to(ROOT))} for t in tracks if target(t).is_file()]+fma
for t in local:
    with (ROOT/t["path"]).open("rb") as f: t["sha256"]=hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(f.read()).hexdigest()
    t["status"]="pending_review"
(evidence/"local-catalog.json").write_text(json.dumps(local,indent=2))
playlist=ROOT/"playlists"/"audition"; playlist.mkdir(parents=True,exist_ok=True)
(playlist/"All candidates.m3u").write_text("#EXTM3U\n"+"\n".join("../../"+t["path"] for t in local)+"\n")
print(f"Ready for audition: {len(local)} files, including {len(fma)} FMA files.")
for e in errors: print("FAILED:",e,file=sys.stderr)
if errors: sys.exit(1)
