"""Generate static offline fallback snapshot JSON from real SQLite + LightGBM + PuLP outputs."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.api.service import (
    STANDARD_DISCLAIMERS,
    get_accuracy_report,
    get_creator_detail,
    list_creators,
)
from app.config import Settings
from app.data.youtube_collector import inspect_terms_conflicts
from app.llm.chat import ASCI_DISCLOSURE_REMINDER


def main() -> int:
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "snapshot.db"
        _ = Settings(
            demo_mode=True,
            db_path=db_path,
            llm_provider="openai_compatible",
            llm_api_key=None,
            llm_base_url="https://api.openai.com/v1",
            llm_model="gpt-4o-mini",
            youtube_api_key=None,
            youtube_api_terms_ack=False,
        )
        accuracy = get_accuracy_report(db_path)
        creators = list_creators(db_path)
        creator_details = {}
        for c in creators:
            detail = get_creator_detail(db_path, int(c["id"]))
            assert detail is not None
            creator_details[str(c["id"])] = detail

        snapshot = {
            "generated_from": "SQLite + LightGBM + PuLP (Demo data)",
            "creators": creators,
            "creator_details": creator_details,
            "accuracy": accuracy,
            "youtube_terms": inspect_terms_conflicts().to_dict(),
            "asci_reminder": ASCI_DISCLOSURE_REMINDER,
            "disclaimers": list(STANDARD_DISCLAIMERS),
        }

        out_path = ROOT / "frontend" / "src" / "data" / "offlineDemoSnapshot.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        print(f"Exported offline demo snapshot to {out_path} ({len(creators)} creators)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
