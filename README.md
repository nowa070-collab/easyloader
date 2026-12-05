# easyloader

Resumable direct-URL downloader for files and media you are authorized to access.

## Usage

```bash
pip install -r requirements.txt
python easyloader.py https://example.com/file.zip -o downloads
```

Supports HTTP Range resume, progress, speed, and ETA. It does not bypass DRM or access controls.
