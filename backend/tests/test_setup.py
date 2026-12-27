"""Step 1 tests: repository setup, documentation, secret hygiene, and config."""

from app.config import ROOT_DIR, get_settings


def test_required_setup_files_exist() -> None:
    expected = [
        "README.md",
        "SPEC.md",
        ".gitignore",
        ".env.example",
        "docs/YOUTUBE_API_TERMS.md",
        "backend/requirements.txt",
        "backend/pyproject.toml",
        "scripts/check_secrets.py",
    ]
    for rel in expected:
        assert (ROOT_DIR / rel).is_file(), f"Missing required setup file: {rel}"


def test_spec_captures_core_rules() -> None:
    spec_text = (ROOT_DIR / "SPEC.md").read_text(encoding="utf-8")
    assert "Indian tech YouTube creators" in spec_text
    assert "Demo data" in spec_text
    assert "Do not claim sales, ROI or certain fraud detection" in spec_text


def test_env_example_keeps_llm_keys_backend_only() -> None:
    env_text = (ROOT_DIR / ".env.example").read_text(encoding="utf-8")
    assert "NEXT_PUBLIC_LLM" not in env_text
    assert "NEXT_PUBLIC_API_KEY" not in env_text
    assert "LLM_API_KEY=" in env_text
    assert "YOUTUBE_API_KEY=" in env_text


def test_default_settings_enable_demo_mode_without_keys(monkeypatch) -> None:
    monkeypatch.delenv("SPENDSAATHI_DEMO_MODE", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)

    settings = get_settings()
    assert settings.demo_mode is True
    assert settings.has_llm_key is False
    assert settings.has_youtube_key is False
    assert settings.youtube_api_terms_ack is False
