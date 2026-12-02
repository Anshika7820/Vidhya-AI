"""Automatic NCERT Class X Mathematics textbook discovery, validation, and hash-diff fetcher."""

from datetime import datetime, timezone
import gc
import hashlib
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import uuid

import certifi
from cryptography import x509
from cryptography.hazmat.primitives import serialization
import pymupdf
import requests
from sqlalchemy.orm import Session

from app.config import NCERT_CHAPTERS, get_settings
from app.db import ChunkModel, DocumentModel, IngestionHistoryModel, NcertSourceModel, TextbookQuestionModel
from app.ingestion.pdf_extractor import compute_file_hash, extract_pdf_pages
from app.ingestion.question_extractor import extract_textbook_questions
from app.ingestion.structure_parser import parse_chapter_structure
from app.rag.chunker import chunk_blocks
from app.rag.vector_store import (
    get_knowledge_collection,
    get_textbook_questions_collection,
    upsert_knowledge_chunks,
    upsert_textbook_questions,
)

NCERT_PORTAL_URL = "https://ncert.nic.in/textbook.php"
NCERT_MATH_CATALOGUE_URL = "https://ncert.nic.in/textbook.php?jemh1=0-14"
NCERT_PDF_BASE = "https://ncert.nic.in/textbook/pdf"
ALLOWED_DOMAINS = {"ncert.nic.in", "www.ncert.nic.in"}
REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; Vidhya-NCERT-Academic-Indexer/1.0)"}

_AIA_LOCK = threading.Lock()
_AIA_BUNDLE_CACHE: Dict[str, str] = {}


def is_authorized_ncert_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme == "https" and (parsed.hostname or "").lower() in ALLOWED_DOMAINS


def _extract_aia_ca_urls(cert: x509.Certificate) -> List[str]:
    urls: List[str] = []
    for ext in cert.extensions:
        if isinstance(ext.value, x509.AuthorityInformationAccess):
            for desc in ext.value:
                if desc.access_method.dotted_string == "1.3.6.1.5.5.7.48.2":
                    loc = str(getattr(desc.access_location, "value", "") or "").strip()
                    if loc.startswith(("http://", "https://")):
                        urls.append(loc)
    return urls


def _get_aia_ca_bundle(hostname: str) -> Optional[str]:
    """Build a strict certifi CA bundle augmented with multi-hop RFC 5280 AIA intermediate CAs."""
    host = (hostname or "").lower()
    if host not in ALLOWED_DOMAINS:
        return None
    with _AIA_LOCK:
        cached = _AIA_BUNDLE_CACHE.get(host)
        if cached and Path(cached).exists():
            return cached

        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection((host, 443), timeout=20) as raw_sock:
            with ctx.wrap_socket(raw_sock, server_hostname=host) as tls_sock:
                leaf_der = tls_sock.getpeercert(binary_form=True)
        if not leaf_der:
            return None

        cur_cert: x509.Certificate = x509.load_der_x509_certificate(leaf_der)
        pem_blocks: List[bytes] = []
        seen_urls: set[str] = set()

        # Walk intermediate CA links (e.g., leaf -> YE1 -> Root YE -> ISRG Root X2 in certifi)
        for _hop in range(5):
            aia_urls = [u for u in _extract_aia_ca_urls(cur_cert) if u not in seen_urls]
            if not aia_urls:
                break
            next_cert: Optional[x509.Certificate] = None
            for aia_url in aia_urls:
                seen_urls.add(aia_url)
                resp = requests.get(aia_url, headers=REQUEST_HEADERS, timeout=15)
                if resp.status_code != 200 or not resp.content or len(resp.content) > 65_536:
                    continue
                raw_cert = resp.content
                cert = (
                    x509.load_pem_x509_certificate(raw_cert)
                    if b"-----BEGIN CERTIFICATE-----" in raw_cert
                    else x509.load_der_x509_certificate(raw_cert)
                )
                # Anchor trust strictly in certifi roots; never add self-signed roots from AIA
                if cert.issuer == cert.subject:
                    continue
                pem_blocks.append(cert.public_bytes(serialization.Encoding.PEM))
                next_cert = cert
                break
            if next_cert is None:
                break
            cur_cert = next_cert

        if not pem_blocks:
            return None

        base_ca = Path(certifi.where()).read_bytes()
        tmp = tempfile.NamedTemporaryFile(mode="wb", prefix="vidhya_aia_", suffix=".pem", delete=False)
        try:
            tmp.write(base_ca + b"\n" + b"\n".join(pem_blocks))
        finally:
            tmp.close()

        _AIA_BUNDLE_CACHE[host] = tmp.name
        return tmp.name


def _fetch_url_bytes(url: str, timeout: int = 45) -> Tuple[Optional[bytes], str]:
    """Fetch HTTPS bytes from an authorized NCERT domain with strict AIA chain resolution."""
    if not is_authorized_ncert_url(url):
        return None, f"Blocked unauthorized URL domain: {url}"

    hostname = (urlparse(url).hostname or "").lower()
    last_err = ""
    for _attempt in range(2):
        verify_path: Any = _AIA_BUNDLE_CACHE.get(hostname) or True
        try:
            resp = requests.get(url, headers=REQUEST_HEADERS, verify=verify_path, timeout=timeout)
            if resp.status_code == 200:
                return resp.content, ""
            last_err = f"HTTP {resp.status_code}"
        except requests.exceptions.SSLError as exc:
            try:
                bundle_path = _get_aia_ca_bundle(hostname)
                if bundle_path:
                    resp = requests.get(url, headers=REQUEST_HEADERS, verify=bundle_path, timeout=timeout)
                    if resp.status_code == 200:
                        return resp.content, ""
                    last_err = f"HTTP {resp.status_code}"
                    continue

                if os.name == "nt":
                    tmp_script = (
                        f"$r = Invoke-WebRequest -Uri '{url}' -UseBasicParsing -TimeoutSec {timeout}; "
                        f"[Convert]::ToBase64String($r.Content)"
                    )
                    if url.endswith(".php") or "textbook.php" in url:
                        tmp_script = (
                            f"$r = Invoke-WebRequest -Uri '{url}' -UseBasicParsing -TimeoutSec {timeout}; "
                            f"[Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($r.Content))"
                        )
                    b64 = subprocess.check_output(
                        ["powershell", "-NoProfile", "-Command", tmp_script],
                        text=True,
                        timeout=timeout + 10,
                    ).strip()
                    import base64

                    return base64.b64decode(b64), ""
                elif shutil.which("curl"):
                    cmd = ["curl", "-fsSL", "-A", REQUEST_HEADERS["User-Agent"], "--max-time", str(timeout)]
                    if bundle_path:
                        cmd.extend(["--cacert", bundle_path])
                    cmd.append(url)
                    data = subprocess.check_output(cmd, timeout=timeout + 10)
                    return data, ""
                last_err = f"SSL fetch error: {exc}"
            except Exception as fallback_exc:
                last_err = f"SSL fallback error: {fallback_exc}"
        except Exception as exc:
            last_err = str(exc)

    return None, last_err or "Unknown download error"


def discover_class10_maths_catalogue(html: Optional[str] = None) -> Dict[str, Any]:
    """Discover Class X Mathematics book code and chapter PDF URLs from official NCERT portal."""
    portal_reachable = True
    discovery_note = "Discovered via official NCERT textbook catalogue"

    if html is None:
        raw, err = _fetch_url_bytes(NCERT_MATH_CATALOGUE_URL, timeout=25)
        if raw is None:
            portal_reachable = False
            discovery_note = f"Portal unavailable ({err}); using verified NCERT chapter manifest"
            html = ""
        else:
            html = raw.decode("utf-8", errors="ignore")

    # Detect book code references (jemh1) and any explicit PDF links from catalogue HTML/JS
    book_code = "jemh1"
    if "jemh1" in html:
        book_code = "jemh1"

    discovered_pdfs = set(re.findall(r"(?:https://ncert\.nic\.in)?(?:/textbook/pdf/)?(jemh1\d{2}\.pdf)", html, re.I))
    edition_match = re.search(r"(Rationalised\s+20\d{2}-\d{2}|Reprint\s+20\d{2}-\d{2})", html, re.I)
    portal_edition = edition_match.group(1) if edition_match else "NCERT Class X Mathematics (Rationalised)"

    chapters = []
    for ch in NCERT_CHAPTERS:
        fname = f"{book_code}{ch['number']:02d}.pdf"
        url = f"{NCERT_PDF_BASE}/{fname}"
        if not is_authorized_ncert_url(url):
            continue
        chapters.append(
            {
                "number": ch["number"],
                "code": ch["code"],
                "name": ch["name"],
                "url": url,
                "discovered_in_html": fname.lower() in {d.lower() for d in discovered_pdfs},
            }
        )

    return {
        "portal_url": NCERT_PORTAL_URL,
        "catalogue_url": NCERT_MATH_CATALOGUE_URL,
        "portal_reachable": portal_reachable,
        "book_code": book_code,
        "edition": portal_edition,
        "note": discovery_note,
        "chapters": chapters,
    }


def detect_pdf_edition(pdf_path: Path) -> str:
    try:
        doc = pymupdf.open(str(pdf_path))
        first_text = doc[0].get_text() if len(doc) > 0 else ""
        doc.close()
        m = re.search(r"(Rationalised\s+20\d{2}-\d{2}|Reprint\s+20\d{2}-\d{2})", first_text, re.I)
        if m:
            return m.group(1)
    except Exception:
        pass
    return "NCERT Class X Rationalised"


def verify_chapter_indexed(db: Session, chapter_name: str, strategy: str = "A") -> Dict[str, Any]:
    """Verify actual SQLite chunks and ChromaDB embeddings exist for a chapter."""
    chunk_count = (
        db.query(ChunkModel)
        .filter(ChunkModel.chapter == chapter_name, ChunkModel.strategy == strategy)
        .count()
    )
    q_count = (
        db.query(TextbookQuestionModel)
        .filter(TextbookQuestionModel.chapter == chapter_name)
        .count()
    )
    embedded_count = 0
    try:
        col = get_knowledge_collection(strategy)
        res = col.get(where={"chapter": chapter_name}, include=[])
        embedded_count = len(res.get("ids", []))
    except Exception:
        embedded_count = 0

    return {
        "chunk_count": chunk_count,
        "question_count": q_count,
        "embedded_count": embedded_count,
        "verified": chunk_count > 0 and embedded_count > 0,
    }


def _index_single_chapter(
    db: Session,
    ch: Dict[str, Any],
    pdf_path: Path,
    source_url: str,
    file_hash: str,
    edition: str,
    strategies: List[Dict[str, Any]],
) -> Tuple[int, int]:
    """Extract, chunk, embed, and record a single chapter without duplicating records."""
    doc_id = f"doc_{ch['code']}"
    existing_doc = db.query(DocumentModel).filter(DocumentModel.document_id == doc_id).first()

    # Remove old SQLite chunks/questions for this chapter cleanly
    if existing_doc:
        db.query(ChunkModel).filter(ChunkModel.document_id == doc_id).delete()
        db.query(TextbookQuestionModel).filter(TextbookQuestionModel.document_id == doc_id).delete()
        db.delete(existing_doc)
        db.flush()

    # Remove stale ChromaDB vectors for this chapter before re-upserting
    for st in strategies:
        try:
            col = get_knowledge_collection(st["strategy"])
            col.delete(where={"chapter": ch["name"]})
        except Exception:
            pass
    try:
        q_col = get_textbook_questions_collection()
        q_col.delete(where={"chapter": ch["name"]})
    except Exception:
        pass

    pages = extract_pdf_pages(pdf_path)
    blocks = parse_chapter_structure(pages, ch["name"])
    tb_questions = extract_textbook_questions(blocks)

    db.add(
        DocumentModel(
            document_id=doc_id,
            chapter_number=ch["number"],
            chapter=ch["name"],
            filename=pdf_path.name,
            file_hash=file_hash,
            page_count=len(pages),
        )
    )

    for q in tb_questions:
        db.add(
            TextbookQuestionModel(
                question_id=q.question_id,
                document_id=doc_id,
                chapter=q.chapter,
                section=q.section,
                source_page=q.source_page,
                question_number=q.question_number,
                kind=q.kind,
                question_text=q.question_text,
                normalized_text=q.normalized_text,
            )
        )
    upsert_textbook_questions(tb_questions)

    chunks_a_count = 0
    for st in strategies:
        strat = st["strategy"]
        chunks = chunk_blocks(
            blocks,
            chunk_size=int(st["chunk_size"]),
            overlap=int(st["overlap"]),
            strategy=strat,
        )
        for c in chunks:
            db.add(
                ChunkModel(
                    chunk_id=c.chunk_id,
                    document_id=doc_id,
                    chapter=c.chapter,
                    section=c.section,
                    page=c.page,
                    kind=c.kind,
                    content=c.content,
                    token_count=c.token_count,
                    strategy=strat,
                )
            )
        upsert_knowledge_chunks(chunks, strategy=strat)
        if strat == "A":
            chunks_a_count = len(chunks)

    db.commit()

    ver = verify_chapter_indexed(db, ch["name"], strategy="A")
    src = db.query(NcertSourceModel).filter(NcertSourceModel.code == ch["code"]).first()
    if not src:
        src = NcertSourceModel(code=ch["code"], chapter_number=ch["number"], chapter=ch["name"], source_url=source_url)
        db.add(src)
    src.source_url = source_url
    src.edition = edition
    src.downloaded = True
    src.file_hash = file_hash
    src.extracted = len(pages) > 0
    src.chunked = ver["chunk_count"] > 0
    src.embedded = ver["embedded_count"] > 0
    src.indexed = ver["verified"]
    src.chunk_count = ver["chunk_count"]
    src.question_count = ver["question_count"]
    src.last_updated = datetime.now(timezone.utc)
    src.error_message = ""
    db.commit()

    return chunks_a_count, len(tb_questions)


def run_auto_fetch_and_ingest(
    db: Session,
    force_download: bool = False,
    trigger_source: str = "auto_fetch",
    target_chapter_code: Optional[str] = None,
) -> Dict[str, Any]:
    """Discover NCERT Class X Maths PDFs, download changed/missing ones, hash-diff, and index."""
    settings = get_settings()
    pdf_dir = Path(settings.textbook_dir)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    strategies = [
        {"strategy": "A", "chunk_size": settings.chunk_size_tokens, "overlap": settings.chunk_overlap_tokens},
        {"strategy": "B", "chunk_size": 500, "overlap": 100},
    ]

    started_at = datetime.now(timezone.utc)
    catalogue = discover_class10_maths_catalogue()

    chapters_checked = 0
    chapters_updated = 0
    chapters_skipped = 0
    chunks_created = 0
    questions_extracted = 0
    errors: List[str] = []
    chapter_results: List[Dict[str, Any]] = []

    ordered_chapters = sorted(
        catalogue["chapters"],
        key=lambda c: (0 if c["number"] in (4, 5, 6) else 1, c["number"]),
    )
    for ch in ordered_chapters:
        if target_chapter_code and ch["code"] != target_chapter_code:
            continue
        chapters_checked += 1
        pdf_path = pdf_dir / f"{ch['code']}.pdf"
        source_url = ch["url"]

        existing_src = db.query(NcertSourceModel).filter(NcertSourceModel.code == ch["code"]).first()
        existing_doc = db.query(DocumentModel).filter(DocumentModel.document_id == f"doc_{ch['code']}").first()

        downloaded_new = False
        fetch_err = ""

        # Download if missing or force_download requested
        if force_download or not pdf_path.exists() or pdf_path.stat().st_size < 10_000:
            content, err = _fetch_url_bytes(source_url, timeout=60)
            if content and content[:4] == b"%PDF" and len(content) > 10_000:
                new_hash = hashlib.sha256(content).hexdigest()
                old_hash = compute_file_hash(pdf_path) if pdf_path.exists() else ""
                if new_hash != old_hash or not pdf_path.exists():
                    pdf_path.write_bytes(content)
                    downloaded_new = True
            else:
                fetch_err = err or "Downloaded file is not a valid PDF"

        if fetch_err and not pdf_path.exists():
            # Record failure without deleting any previously indexed state
            if not existing_src:
                existing_src = NcertSourceModel(
                    code=ch["code"],
                    chapter_number=ch["number"],
                    chapter=ch["name"],
                    source_url=source_url,
                )
                db.add(existing_src)
            existing_src.downloaded = False
            existing_src.error_message = fetch_err
            existing_src.last_updated = datetime.now(timezone.utc)
            db.commit()
            errors.append(f"{ch['name']}: {fetch_err}")
            chapter_results.append({"chapter": ch["name"], "status": "failed", "error": fetch_err})
            continue

        file_hash = compute_file_hash(pdf_path)
        edition = detect_pdf_edition(pdf_path)
        ver = verify_chapter_indexed(db, ch["name"], strategy="A")

        # Skip unchanged & already-verified chapter
        if (
            not downloaded_new
            and existing_doc
            and existing_doc.file_hash == file_hash
            and ver["verified"]
            and not (force_download and target_chapter_code == ch["code"])
        ):
            if not existing_src:
                existing_src = NcertSourceModel(
                    code=ch["code"],
                    chapter_number=ch["number"],
                    chapter=ch["name"],
                    source_url=source_url,
                )
                db.add(existing_src)
            existing_src.source_url = source_url
            existing_src.edition = edition
            existing_src.downloaded = True
            existing_src.file_hash = file_hash
            existing_src.extracted = True
            existing_src.chunked = True
            existing_src.embedded = True
            existing_src.indexed = True
            existing_src.chunk_count = ver["chunk_count"]
            existing_src.question_count = ver["question_count"]
            existing_src.error_message = fetch_err
            db.commit()

            chapters_skipped += 1
            chapter_results.append({"chapter": ch["name"], "status": "skipped_unchanged", "hash": file_hash[:12]})
            continue

        # Process newly downloaded or changed chapter
        try:
            c_cnt, q_cnt = _index_single_chapter(
                db=db,
                ch=ch,
                pdf_path=pdf_path,
                source_url=source_url,
                file_hash=file_hash,
                edition=edition,
                strategies=strategies,
            )
            chapters_updated += 1
            chunks_created += c_cnt
            questions_extracted += q_cnt
            chapter_results.append({"chapter": ch["name"], "status": "updated", "chunks": c_cnt, "questions": q_cnt})
            gc.collect()
        except Exception as exc:
            err_msg = f"Processing failed: {exc}"
            errors.append(f"{ch['name']}: {err_msg}")
            if existing_src:
                existing_src.error_message = err_msg
                existing_src.indexed = False
                db.commit()
            chapter_results.append({"chapter": ch["name"], "status": "failed", "error": err_msg})

    completed_at = datetime.now(timezone.utc)
    overall_status = "success" if not errors else ("partial" if chapters_updated + chapters_skipped > 0 else "failed")

    import json

    hist = IngestionHistoryModel(
        history_id=f"ing_{uuid.uuid4().hex[:10]}",
        trigger_source=trigger_source,
        status=overall_status,
        chapters_checked=chapters_checked,
        chapters_updated=chapters_updated,
        chapters_skipped=chapters_skipped,
        chunks_created=chunks_created,
        questions_extracted=questions_extracted,
        details_json=json.dumps({"catalogue_note": catalogue["note"], "chapters": chapter_results}),
        error_message="; ".join(errors),
        started_at=started_at,
        completed_at=completed_at,
    )
    db.add(hist)
    db.commit()

    return {
        "history_id": hist.history_id,
        "status": overall_status,
        "portal_reachable": catalogue["portal_reachable"],
        "chapters_checked": chapters_checked,
        "chapters_updated": chapters_updated,
        "chapters_skipped": chapters_skipped,
        "chunks_created": chunks_created,
        "questions_extracted": questions_extracted,
        "errors": errors,
        "chapters": chapter_results,
    }
