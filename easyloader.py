#!/usr/bin/env python3
"""Resumable direct-URL downloader for content you are authorized to access."""
from __future__ import annotations
import argparse, re, sys, time
from pathlib import Path
from urllib.parse import unquote, urlparse
import requests

def safe_name(url, content_disposition):
    if content_disposition:
        match = re.search(r"filename\*?=(?:UTF-8''|\")?([^\";]+)", content_disposition, re.I)
        if match:
            candidate = unquote(match.group(1).strip('\"'))
            if candidate:
                return re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", Path(candidate).name).strip(" .") or "download.bin"
    candidate = Path(unquote(urlparse(url).path)).name or "download.bin"
    return re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", candidate).strip(" .") or "download.bin"

def format_bytes(value):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB": return f"{value:.1f} {unit}"
        value /= 1024

def download(url, output_dir, filename=None):
    output_dir.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "easyloader/1.1"}
    probe = requests.get(url, headers=headers, stream=True, timeout=(10, 30), allow_redirects=True)
    probe.raise_for_status()
    total = int(probe.headers.get("content-length", 0))
    requested_name = filename or safe_name(probe.url, probe.headers.get("content-disposition"))
    target = output_dir / Path(requested_name).name
    temp = target.with_name(target.name + ".part")
    existing = temp.stat().st_size if temp.exists() else 0
    probe.close()
    if existing and total and existing >= total:
        temp.replace(target); return target
    if existing: headers["Range"] = f"bytes={existing}-"
    response = requests.get(url, headers=headers, stream=True, timeout=(10, 30), allow_redirects=True)
    response.raise_for_status()
    resumed = bool(existing and response.status_code == 206)
    if not resumed: existing = 0
    remaining = int(response.headers.get("content-length", 0))
    match = re.search(r"/([0-9]+)$", response.headers.get("content-range", ""))
    total = int(match.group(1)) if resumed and match else (existing + remaining or total)
    started, downloaded = time.monotonic(), existing
    with temp.open("ab" if resumed else "wb") as handle:
        for chunk in response.iter_content(chunk_size=1024 * 256):
            if not chunk: continue
            handle.write(chunk); downloaded += len(chunk)
            elapsed = max(time.monotonic() - started, 0.001)
            speed = (downloaded - existing) / elapsed
            percent = f"{downloaded / total * 100:6.2f}%" if total else "   ??%"
            eta = max(0, (total - downloaded) / speed) if total and speed else 0
            sys.stdout.write(f"\r{percent}  {format_bytes(downloaded)}  {format_bytes(speed)}/s  ETA {eta:5.0f}s"); sys.stdout.flush()
    print(); temp.replace(target); return target

def main():
    parser = argparse.ArgumentParser(description="Download an authorized file from a direct HTTP(S) URL.")
    parser.add_argument("url", help="Direct HTTP(S) URL"); parser.add_argument("-o", "--output", default="downloads")
    parser.add_argument("-f", "--filename", help="Override output filename")
    args = parser.parse_args()
    if not args.url.lower().startswith(("http://", "https://")): parser.error("URL must begin with http:// or https://")
    try: print(f"Saved to: {download(args.url, Path(args.output), args.filename)}")
    except requests.RequestException as exc: print(f"Download failed: {exc}", file=sys.stderr); return 1
    return 0
if __name__ == "__main__": raise SystemExit(main())
