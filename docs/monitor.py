"""Local operator report. Run python3 docs/monitor.py OUT.html --owner OWNER [--watch]."""

import hashlib
import argparse
import html
import os
import sqlite3
import tempfile
import time
from pathlib import Path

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


def table(headers, rows):
    def row(tag, values):
        return (
            "<tr>"
            + "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)
            + "</tr>"
        )

    return (
        "<div><table>"
        + row("th", headers)
        + "".join(row("td", r) for r in rows)
        + "</table></div>"
    )


def render(db, owner, watch=False):
    params = {"owner": owner}
    db.execute("BEGIN")
    counts = dict(
        db.execute(Path(__file__).with_name("data-quality.sql").read_text(), params)
    )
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
            SOURCE
            + "SELECT video,runs,recent,prior FROM videos ORDER BY runs DESC,video",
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
    page = f"""<!doctype html><html lang="he" dir="rtl"><meta charset="utf-8">{meta}
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>ScrollSpot · מדדי מוצר</title>
    <style>body{{background:#faf7f1;color:#382821;font:16px/1.55 system-ui;max-width:980px;margin:4% auto;padding:16px}}
    b,h2{{color:#a84529}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}}
    article,div{{background:#fffdfa;border:1px solid #eaded3;border-radius:16px;padding:14px;overflow:auto}}
    strong{{display:block;font-size:30px}}td,th{{padding:10px;text-align:start;border-bottom:1px solid #eee}}th{{font-size:14px}}table{{width:100%;border-collapse:collapse}}p{{max-width:78ch}}</style>
    <b>ScrollSpot · דוח פנימי</b><h1>מהסרטון אל הטיול</h1><p>נתוני חשבון אחד בלבד · <bdi>{stamp} UTC</bdi></p><main>"""
    for label, n in [
        ("ניתוחים שהושלמו", done),
        ("סרטונים שונים", len(videos)),
        ("סרטונים שנותחו שוב", len(repeat)),
        ("טיולים", counts["trips"]),
    ]:
        page += f"<article>{label}<strong>{n}</strong></article>"
    page += "</main><h2>מקומות שמופיעים בכמה סרטונים</h2><p>"
    page += (
        ("אות ראשוני לבדיקה · " + html.escape(" · ".join(rising)))
        if rising
        else "אין מספיק ראיות למגמה חדשה השבוע."
    )
    page += "</p><p>סף ניסיוני של 3 סרטונים חדשים משני יוצרים לפחות ועלייה לעומת השבוע הקודם. נספר מועד הניתוח הראשון אצלנו. אין כאן מדידת צפיות או שיתופים ברשת.</p>"
    page += table(
        ["מקום", "סרטונים שונים", "יוצרים מזוהים", "7 ימים", "7 קודמים"],
        [r[:5] for r in places],
    )
    page += "<p>עד 30 מקומות עם התאמה מדויקת לקישור בניתוח שהושלם. קישורים מקוצרים או נתוני עבר חסרים עלולים לגרום לספירה חלקית.</p>"
    page += "<h2>סרטונים שחזרו לניתוח</h2><p>כל שורה מייצגת סרטון. גם ניסיונות חוזרים ותוצאות מהמטמון עשויים להיספר.</p>"
    page += table(
        ["פלטפורמה וקוד פנימי", "ניתוחים", "7 ימים", "7 קודמים"],
        repeat[:20],
    )
    page += "<h2>איכות המידע</h2>" + table(
        ["מדד", "כמות"],
        [
            ("ניתוחים שנכשלו", failed),
            ("ניתוחים ללא מזהה מוכר", done - sum(v[1] for v in videos)),
            ("מקומות שמורים", counts["saved_places"]),
            (
                "ללא קישור מקור",
                counts["saved_places"] - counts["saved_places_with_source"],
            ),
            ("ללא נקודה במפה", counts["without_pin"]),
            ("טיולים ללא קוד מדינה", counts["trips_missing_country"]),
            ("תחנות ללא מקום תואם", counts["unmatched_stops"]),
        ],
    )
    return page + "</html>"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument(
        "--db", type=Path, default=Path.home() / ".local/share/scrollspot/scrollspot.db"
    )
    args = parser.parse_args()
    if args.output.suffix != ".html":
        parser.error("Select an HTML output")
    db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
    while True:
        result = render(db, args.owner, args.watch)
        with tempfile.NamedTemporaryFile(
            dir=args.output.parent, mode="w", encoding="utf8", delete=False
        ) as f:
            f.write(result)
        os.replace(f.name, args.output)
        if not args.watch:
            break
        time.sleep(60)
