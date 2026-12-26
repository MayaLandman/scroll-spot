"""The project was renamed from reel2map; old settings and data must keep working."""

import sqlite3
from pathlib import Path

from scrollspot.core import config
from scrollspot.core.config import Settings, apply_legacy_env, database_path, session_secret


def test_legacy_env_vars_are_copied(monkeypatch, tmp_path):
    monkeypatch.setenv("REEL2MAP_OUTPUT_LANGUAGE", "he")
    monkeypatch.delenv("SCROLLSPOT_OUTPUT_LANGUAGE", raising=False)
    env = tmp_path / ".env"
    env.write_text("REEL2MAP_WHISPER_MODEL=tiny\nSCROLLSPOT_MAX_COMMENTS=5\n")
    monkeypatch.delenv("SCROLLSPOT_WHISPER_MODEL", raising=False)

    copied = apply_legacy_env(env)

    assert set(copied) == {"SCROLLSPOT_OUTPUT_LANGUAGE", "SCROLLSPOT_WHISPER_MODEL"}
    settings = Settings(_env_file=None)
    assert settings.output_language == "he"
    assert settings.whisper_model == "tiny"


def test_new_setting_wins_over_legacy(monkeypatch, tmp_path):
    monkeypatch.setenv("REEL2MAP_OUTPUT_LANGUAGE", "he")
    monkeypatch.setenv("SCROLLSPOT_OUTPUT_LANGUAGE", "en")
    assert apply_legacy_env(tmp_path / "missing.env") == []
    assert Settings(_env_file=None).output_language == "en"


def test_legacy_database_is_copied(monkeypatch, tmp_path):
    legacy_dir = tmp_path / "old"
    legacy_dir.mkdir()
    with sqlite3.connect(legacy_dir / "reel2map.db") as conn:
        conn.execute("CREATE TABLE t (x)")
        conn.execute("INSERT INTO t VALUES (42)")
    monkeypatch.setattr(config, "LEGACY_DATA_DIR", legacy_dir)
    settings = Settings(_env_file=None, data_dir=tmp_path / "new")

    path = database_path(settings)

    assert path == tmp_path / "new" / "scrollspot.db"
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT x FROM t").fetchone() == (42,)
    # Second call keeps the new file and does not copy again.
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO t VALUES (7)")
    assert database_path(settings) == path
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT count(*) FROM t").fetchone() == (2,)


def test_fresh_install_gets_new_name(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LEGACY_DATA_DIR", tmp_path / "nothing")
    settings = Settings(_env_file=None, data_dir=tmp_path)
    assert database_path(settings) == tmp_path / "scrollspot.db"
    assert not (tmp_path / "scrollspot.db").exists()


def test_the_session_key_is_made_once_and_is_its_owners_alone(settings, monkeypatch) -> None:
    written = []
    write = Path.write_text

    def watched(path: Path, text: str) -> int:
        written.append(path.stat().st_mode & 0o777)
        return write(path, text)

    monkeypatch.setattr(Path, "write_text", watched)
    key = session_secret(settings)
    assert len(key) > 40 and written == [0o600]
    assert session_secret(settings) == key and len(written) == 1
