#!/usr/bin/env python3
"""Resumable direct-URL downloader for authorized content."""
import argparse, re, sys, time
from pathlib import Path
from urllib.parse import unquote, urlparse
import requests

def fmt(n):
    for u in ('B','KB','MB','GB','TB'):
        if n < 1024 or u == 'TB': return f'{n:.1f} {u}'
        n /= 1024

def name(url, header):
    m = re.search(r'filename\*?=(?:UTF-8\'\')?([^;]+)', header or '', re.I)
    return Path(unquote(m.group(1).strip('\"'))).name if m else (Path(unquote(urlparse(url).path)).name or 'download.bin')

def download(url, out, filename=None):
    out.mkdir(parents=True, exist_ok=True)
    h = {'User-Agent':'easyloader/1.0'}
    r = requests.get(url, headers=h, stream=True, timeout=30)
    r.raise_for_status()
    target = out / (filename or name(r.url, r.headers.get('content-disposition')))
    part = target.with_name(target.name + '.part')
    old = part.stat().st_size if part.exists() else 0
    total = int(r.headers.get('content-length', 0)); r.close()
    if old: h['Range'] = f'bytes={old}-'
    r = requests.get(url, headers=h, stream=True, timeout=30)
    r.raise_for_status()
    resumed = old and r.status_code == 206
    if not resumed: old = 0
    total = old + int(r.headers.get('content-length', 0) or total)
    got, started = old, time.monotonic()
    with part.open('ab' if resumed else 'wb') as f:
        for chunk in r.iter_content(262144):
            if not chunk: continue
            f.write(chunk); got += len(chunk)
            speed = (got-old)/max(time.monotonic()-started,.001)
            pct = f'{got/total*100:6.2f}%' if total else '  ??%'; eta = (total-got)/speed if total and speed else 0
            print(f'\r{pct}  {fmt(got)}  {fmt(speed)}/s  ETA {eta:5.0f}s', end='', flush=True)
    print(); part.replace(target); return target

def main():
    p=argparse.ArgumentParser(description='Download an authorized file from a direct HTTP(S) URL.')
    p.add_argument('url'); p.add_argument('-o','--output',default='downloads'); p.add_argument('-f','--filename')
    a=p.parse_args()
    if not a.url.lower().startswith(('http://','https://')): p.error('URL must begin with http:// or https://')
    try: print(f'Saved to: {download(a.url,Path(a.output),a.filename)}')
    except requests.RequestException as e: print(f'Download failed: {e}',file=sys.stderr); return 1
    return 0
if __name__ == '__main__': raise SystemExit(main())
