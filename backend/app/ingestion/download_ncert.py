"""Download official NCERT Class 10 Mathematics (Rationalised) 14 chapter PDFs."""

from pathlib import Path
import io
import zipfile
import requests

from app.config import NCERT_CHAPTERS, get_settings

NCERT_BASE_URL = "https://ncert.nic.in/textbook/pdf"
NCERT_ZIP_URL = "https://ncert.nic.in/textbook/pdf/jemh1dd.zip"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def download_all_chapters(force: bool = False) -> dict:
    settings = get_settings()
    out_dir = Path(settings.textbook_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    downloaded = []
    skipped = []
    failed = []

    for ch in NCERT_CHAPTERS:
        filename = f"{ch['code']}.pdf"
        dest = out_dir / filename
        if dest.exists() and dest.stat().st_size > 10_000 and not force:
            skipped.append(filename)
            continue

        url = f"{NCERT_BASE_URL}/{filename}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=45)
            if resp.status_code == 200 and resp.content[:4] == b"%PDF":
                dest.write_bytes(resp.content)
                downloaded.append(filename)
                print(f"[OK] {filename} ({ch['name']}) - {len(resp.content):,} bytes")
            else:
                failed.append((filename, f"HTTP {resp.status_code}"))
                print(f"[FAIL] {filename}: HTTP {resp.status_code}")
        except Exception as exc:
            failed.append((filename, str(exc)))
            print(f"[ERR] {filename}: {exc}")

    # Fallback to official chapter bundle zip if individual files failed
    if failed:
        print("Attempting fallback download from jemh1dd.zip...")
        try:
            resp = requests.get(NCERT_ZIP_URL, headers=HEADERS, timeout=120)
            if resp.status_code == 200:
                with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
                    for ch in NCERT_CHAPTERS:
                        fname = f"{ch['code']}.pdf"
                        dest = out_dir / fname
                        if fname in zf.namelist():
                            dest.write_bytes(zf.read(fname))
                            if fname not in downloaded:
                                downloaded.append(fname)
                    failed = [f for f in failed if not (out_dir / f[0]).exists()]
        except Exception as exc:
            print(f"Zip fallback error: {exc}")

    return {"downloaded": downloaded, "skipped": skipped, "failed": failed}


if __name__ == "__main__":
    result = download_all_chapters()
    print("Summary:", result)
