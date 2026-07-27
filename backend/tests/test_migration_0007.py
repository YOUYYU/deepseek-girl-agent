from pathlib import Path
from runpy import run_path


def test_conversation_snapshot_uses_preset_name_fingerprint() -> None:
    migration = run_path(
        Path(__file__).parents[1] / "alembic" / "versions" / "20260727_0007_ds_chan_rag.py"
    )
    digest = migration["_digest"]
    matches_snapshot = migration["_matches_previous_conversation_snapshot"]
    hashes = {
        "name": digest("old preset"),
        "character_name": digest("old character"),
        "greeting": digest("old greeting"),
    }
    matches_snapshot.__globals__["PREVIOUS_DEFAULT_HASHES"] = hashes

    assert matches_snapshot(
        {
            "preset_name": "old preset",
            "character_name": "old character",
            "greeting": "old greeting",
        }
    )
