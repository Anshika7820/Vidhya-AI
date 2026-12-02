"""End-to-end Playwright browser test verifying UI navigation, generation, lock/refine/regenerate, PDF export, and Admin monitoring."""

import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_ready(url: str, timeout: float = 40.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"Server did not become ready at {url}")


def _kill_proc_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()
        proc.wait(timeout=5)


def test_full_browser_e2e(tmp_path):
    # Note: vite.config.js proxies /api -> http://127.0.0.1:8000
    use_backend_port = 8000
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", 8000)) == 0:
            use_backend_port = _free_port()

    frontend_port = _free_port()
    env = os.environ.copy()
    env["AI_MOCK_MODE"] = "true"
    env["PYTHONPATH"] = str(REPO_ROOT / "backend")

    e2e_db = tmp_path / "e2e.db"
    src_db = REPO_ROOT / "backend" / "data" / "vidhya_papers.db"
    if src_db.exists():
        import shutil
        shutil.copy2(src_db, e2e_db)
    env["DATABASE_URL"] = f"sqlite:///{e2e_db.as_posix()}"

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(use_backend_port)],
        cwd=str(REPO_ROOT / "backend"),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    frontend_proc = subprocess.Popen(
        [
            "npm.cmd" if os.name == "nt" else "npm",
            "run",
            "dev",
            "--",
            "--host",
            "127.0.0.1",
            "--port",
            str(frontend_port),
        ],
        cwd=str(REPO_ROOT / "frontend"),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        _wait_ready(f"http://127.0.0.1:{use_backend_port}/api/health", timeout=90)
        _wait_ready(f"http://127.0.0.1:{frontend_port}/", timeout=60)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(accept_downloads=True)
            page = context.new_page()

            # 1. Dashboard loads
            page.goto(f"http://127.0.0.1:{frontend_port}/", wait_until="networkidle")
            assert "NCERT Class 10 Mathematics Question Paper Generator" in page.content()

            # 2. Create Paper -> Practice Sheet (2 MCQ + 1 Assertion-Reason)
            page.get_by_role("button", name="+ Create New Question Paper").click()
            page.get_by_role("button", name="Practice Sheet").click()
            page.locator("input[type='number']").nth(0).fill("2")
            page.locator("input[type='number']").nth(1).fill("1")
            page.get_by_role("button", name="Generate Validated Question Paper").click()

            # 3. Review Workspace renders 3 questions (allow time for cold embedding model load on Windows)
            try:
                page.get_by_text("Regenerate All Unlocked").wait_for(timeout=150000)
            except Exception as exc:
                raise AssertionError(f"Review workspace did not load; page text: {page.locator('main').inner_text()[:1200]}") from exc
            assert page.get_by_role("button", name="Like & Lock").count() == 3

            # 4. Lock Q1, Refine Q2, Regenerate Unlocked
            first_card = page.locator("div.rounded-xl.border.p-5").nth(1)
            q1_text_before = first_card.locator("p").first.inner_text()
            page.get_by_role("button", name="Like & Lock").first.click()
            page.get_by_role("button", name="Locked").wait_for(timeout=10000)

            second_form = page.locator("form").nth(1)
            second_form.locator("input").fill("Use a sports scoreboard framing")
            second_form.get_by_role("button", name="Refine", exact=True).click()
            page.wait_for_timeout(3000)

            page.get_by_role("button", name="Regenerate All Unlocked").click()
            page.wait_for_timeout(4000)
            q1_text_after = first_card.locator("p").first.inner_text()
            assert q1_text_before == q1_text_after

            # 5. Export Question Paper PDF & Answer Key PDF
            with page.expect_download() as dl1:
                page.get_by_role("link", name="Download Question Paper PDF").click()
            assert dl1.value.suggested_filename.endswith("question_paper.pdf")

            with page.expect_download() as dl2:
                page.get_by_role("link", name="Download Answer Key PDF").click()
            assert dl2.value.suggested_filename.endswith("answer_key.pdf")

            # 6. Admin -> AI & RAG Monitoring tabs
            page.get_by_role("button", name="AI & RAG Monitoring").click()
            try:
                page.get_by_text("Indexed Chapters").wait_for(timeout=30000)
            except Exception as exc:
                raise AssertionError(f"Admin overview missing; main text: {page.locator('main').inner_text()[:1200]}") from exc
            page.get_by_role("button", name="RAG Retrieval Traces").click()
            page.get_by_text("Trace Provenance Inspector").wait_for(timeout=10000)
            page.get_by_role("button", name="AI Connectivity").click()
            page.get_by_text("Server-Side AI Connectivity").wait_for(timeout=10000)

            body_lower = page.content().lower()
            for forbidden in ("gemini", "openai", "gpt-4", "claude", "anthropic", "groq"):
                assert forbidden not in body_lower

            browser.close()
    finally:
        _kill_proc_tree(frontend_proc)
        _kill_proc_tree(backend_proc)
