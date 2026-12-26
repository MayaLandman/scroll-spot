"""Local operator report. Run python -m scrollspot.monitor OUT.html --owner OWNER [--watch]."""

import argparse
import hashlib
import html
import os
import sqlite3
import tempfile
import time
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from string import Template

SOURCE = """WITH jobs AS (
 SELECT json_extract(result,'$.post.platform') platform,
 json_extract(result,'$.post.id') video_id,
 json_extract(result,'$.post.url') url, owner, created_at
 FROM extraction_jobs WHERE owner=:owner AND status='done' AND json_valid(result)
), plays AS (
 SELECT *, platform||':'||video_id video FROM jobs
 WHERE platform IN ('instagram','tiktok','youtube') AND length(video_id)>0
), videos AS (
 SELECT platform,video,count(*) runs,
 min(created_at) first_seen,
 sum(created_at>=datetime('now','-7 days')) recent,
 sum(created_at>=datetime('now','-14 days') AND created_at<datetime('now','-7 days')) prior
 FROM plays GROUP BY platform,video
) """
PLACES = (
    SOURCE
    + """, refs AS (
 SELECT c.id, json_extract(c.data,'$.name') name,
 json_extract(m.value,'$.video') url, json_extract(m.value,'$.author') creator
 FROM catalog c, json_each(c.data,'$.mentions') m
), links AS (
 SELECT DISTINCT video,url FROM plays
), evidence AS (
 SELECT r.id,r.name,l.video,min(nullif(trim(r.creator),'')) creator
 FROM refs r JOIN links l ON r.url=l.url GROUP BY r.id,r.name,l.video
)
SELECT e.name,count(*),count(distinct creator),
 sum(first_seen>=datetime('now','-7 days')) recent,
 sum(first_seen>=datetime('now','-14 days') AND first_seen<datetime('now','-7 days')) prior,
 count(distinct case when first_seen>=datetime('now','-7 days') then creator end)
 FROM evidence e JOIN videos v USING(video)
 GROUP BY e.id,e.name ORDER BY recent DESC,2 DESC,e.name LIMIT 30"""
)


def rows(items: Iterable[Iterable[object]]) -> str:
    return "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in item) + "</tr>"
        for item in items
    )


def render(db: sqlite3.Connection, owner: str, watch: bool = False) -> str:
    params = {"owner": owner}
    db.execute("BEGIN")
    counts = dict(db.execute(Path(__file__).with_name("data-quality.sql").read_text(), params))
    done = db.execute(
        "SELECT count(*) FROM extraction_jobs WHERE owner=:owner AND status='done'",
        params,
    ).fetchone()[0]
    failed = db.execute(
        "SELECT count(*) FROM extraction_jobs WHERE owner=:owner AND status='failed'",
        params,
    ).fetchone()[0]
    videos = list(
        db.execute(
            SOURCE + "SELECT video,runs,recent,prior FROM videos ORDER BY runs DESC,video",
            params,
        )
    )
    places = list(db.execute(PLACES, params))
    stamp = db.execute("SELECT datetime('now')").fetchone()[0]
    db.rollback()
    repeat = [
        (
            v[0].split(":")[0] + " · " + hashlib.sha256(v[0].encode()).hexdigest()[:8],
            *v[1:],
        )
        for v in videos
        if v[1] > 1
    ]
    rising = [r[0] for r in places if r[3] >= 3 and r[5] >= 2 and r[3] > r[4]]
    meta = '<meta http-equiv="refresh" content="65">' if watch else ""
    template = Template(Path(__file__).with_name("monitor-he.html").read_text(encoding="utf8"))
    return template.substitute(
        counts,
        meta=meta,
        stamp=stamp,
        done=done,
        failed=failed,
        videos=len(videos),
        repeat=len(repeat),
        signal=html.escape(" · ".join(rising)),
        hide_signal="" if rising else "hidden",
        hide_empty="hidden" if rising else "",
        places=rows(r[:5] for r in places),
        repeats=rows(repeat[:20]),
        unknown=done - sum(v[1] for v in videos),
        unsourced=counts["saved_places"] - counts["saved_places_with_source"],
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument(
        "--db", type=Path, default=Path.home() / ".local/share/scrollspot/scrollspot.db"
    )
    args = parser.parse_args(argv)
    if args.output.suffix != ".html":
        parser.error("Select an HTML output")
    if args.output.resolve() == args.db.resolve():
        parser.error("Output must differ from the database")
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        while True:
            result = render(db, args.owner, args.watch)
            with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
                report = Path(staging) / "report.html"
                with open(
                    report,
                    "x",
                    encoding="utf8",
                    opener=lambda path, flags: os.open(path, flags, 0o600),
                ) as f:
                    f.write(result)
                os.replace(report, args.output)
            if not args.watch:
                break
            time.sleep(60)


if __name__ == "__main__":
    main()
