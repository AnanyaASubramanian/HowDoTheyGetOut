"""Download and unpack the Cricsheet IPL archive.  Run: python -m pipeline.download"""
import shutil
import ssl
import urllib.request
import zipfile
from pathlib import Path

import certifi

URL = "https://cricsheet.org/downloads/ipl_json.zip"
RAW = Path("data/raw")


def download(url, path):
    # Python on macOS often has no root certificates, so use certifi's.
    context = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(url, context=context) as response, open(path, "wb") as file:
        shutil.copyfileobj(response, file)


def main():
    folder = RAW / "ipl_json"
    folder.mkdir(parents=True, exist_ok=True)
    archive = RAW / "ipl_json.zip"
    download(URL, archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    print(f"{len(list(folder.glob('*.json')))} matches in {folder}")


if __name__ == "__main__":
    main()
