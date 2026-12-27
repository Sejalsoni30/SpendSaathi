"""Live dual-server keyless demo verification script (FastAPI + Next.js)."""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def wait_for_http(url: str, timeout_sec: float = 30.0) -> None:
    deadline = time.time() + timeout_sec
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code < 500:
                return
        except httpx.HTTPError as exc:
            last_err = exc
        time.sleep(0.5)
    raise RuntimeError(f"Server did not become ready at {url}: {last_err}")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "smoke.db"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "backend")
        env["SPENDSAATHI_DEMO_MODE"] = "true"
        env["SPENDSAATHI_DB_PATH"] = str(db_path)
        env["LLM_API_KEY"] = ""
        env["YOUTUBE_API_KEY"] = ""

        backend_proc = subprocess.Popen(
            [
                str(ROOT / "backend" / ".venv" / "Scripts" / "python.exe"),
                "-m",
                "uvicorn",
                "app.api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8011",
            ],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        next_cmd = "npx.cmd" if os.name == "nt" else "npx"
        frontend_proc = subprocess.Popen(
            [next_cmd, "next", "start", "-H", "127.0.0.1", "-p", "3011"],
            cwd=str(ROOT / "frontend"),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        try:
            wait_for_http("http://127.0.0.1:8011/health", timeout_sec=35.0)
            wait_for_http("http://127.0.0.1:3011/", timeout_sec=35.0)

            with httpx.Client(timeout=20.0) as client:
                health = client.get("http://127.0.0.1:8011/health")
                assert health.status_code == 200
                assert health.json()["demo_mode"] is True
                assert health.json()["has_llm_key"] is False

                created = client.post(
                    "http://127.0.0.1:8011/api/plans",
                    json={
                        "goal_text": (
                            "Launch flagship 5G smartphone in Hinglish with ₹10,00,000 budget."
                        )
                    },
                )
                assert created.status_code == 200
                plan_id = created.json()["plan_id"]
                assert created.json()["plan"]["spend_plus_reserve_inr"] <= 1_000_000

                why = client.post(
                    f"http://127.0.0.1:8011/api/plans/{plan_id}/chat",
                    json={"message": "Why not Aarav Gadgets Hindi?"},
                )
                assert why.status_code == 200
                assert "Aarav Gadgets Hindi" in why.json()["reply"]

                cut = client.post(
                    f"http://127.0.0.1:8011/api/plans/{plan_id}/chat",
                    json={"message": "Cut the budget to ₹6,00,000"},
                )
                assert cut.status_code == 200
                assert cut.json()["diff"]["budget_after_inr"] == 600_000

                approve = client.post(
                    f"http://127.0.0.1:8011/api/plans/{plan_id}/approve",
                    json={"approved_by": "Smoke Tester", "asci_acknowledged": True},
                )
                assert approve.status_code == 200
                assert approve.json()["status"] == "approved"

                csv_res = client.get(f"http://127.0.0.1:8011/api/plans/{plan_id}/export.csv")
                assert csv_res.status_code == 200
                assert "Demo data" in csv_res.text

                for route in ["/", "/compare", "/accuracy", "/creators/1", f"/plans/{plan_id}"]:
                    page = client.get(f"http://127.0.0.1:3011{route}")
                    assert page.status_code == 200, f"Route {route} returned {page.status_code}"

            print("LIVE KEYLESS DEMO SMOKE CHECK PASSED (FastAPI + Next.js).")
            return 0
        finally:
            for proc in (frontend_proc, backend_proc):
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
