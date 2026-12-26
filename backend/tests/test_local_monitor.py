"""Exercise the standalone SQLite diagnostics against two synthetic owners."""

import json
import sqlite3

import pytest

from scrollspot.monitor import main, render


def test_local_report_is_scoped_and_counts_distinct_videos(tmp_path, monkeypatch) -> None:
    dbpath = tmp_path / "sample.db"
    db = sqlite3.connect(dbpath)
    db.executescript("""
        CREATE TABLE saved_places(owner_id,id,city,country_code,lat,lon);
        CREATE TABLE saved_place_sources(owner_id,place_id);
        CREATE TABLE trips(id,owner_id,destination_country_code);
        CREATE TABLE trip_stops(place_id,trip_id);
        CREATE TABLE extraction_jobs(owner,status,result,created_at);
        CREATE TABLE catalog(id,data);
        INSERT INTO trips VALUES (1,'alice','IT');
    """)
    for i in (1, 1, 2, 3, 4):
        post = {"platform": "tiktok", "id": str(i), "url": f"private-{i}"}
        db.execute(
            "INSERT INTO extraction_jobs VALUES (?, 'done', ?, datetime('now'))",
            ("alice" if i < 4 else "bob", json.dumps({"post": post})),
        )
    for n, ids in enumerate(((1, 1, 2, 3), (4,))):
        mentions = [{"video": f"private-{i}", "author": str(i)} for i in ids]
        db.execute(
            "INSERT INTO catalog VALUES (?,?)",
            (n, json.dumps({"name": "<Cafe>" if n == 0 else "Other", "mentions": mentions})),
        )
    db.commit()
    a, b = render(db, "alice"), render(db, "bob")
    assert "&lt;Cafe&gt;" in a and "Other" not in a
    assert "Other" in b and "Cafe" not in b
    assert "private-" not in a + b
    assert "<td>3</td><td>3</td><td>3</td>" in a
    assert "<strong>4</strong>" in a and "<strong>4</strong>" not in b
    db.close()

    output = tmp_path / "test.html"
    options = ["--owner", "alice", "--db", str(dbpath)]
    main([str(output), *options])
    assert "&lt;Cafe&gt;" in output.read_text() and "Other" not in output.read_text()
    with pytest.raises(SystemExit):
        main([str(tmp_path / "bad.csv"), *options])

    before = set(tmp_path.iterdir())

    def fail_replace(*args):
        raise PermissionError

    monkeypatch.setattr("scrollspot.monitor.os.replace", fail_replace)
    with pytest.raises(PermissionError):
        main([str(output), *options])
    assert set(tmp_path.iterdir()) == before
    assert output.stat().st_mode & 0o777 == 0o600
