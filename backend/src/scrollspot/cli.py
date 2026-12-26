"""Command-line interface.

scrollspot extract https://www.tiktok.com/@user/video/123 -o rome.csv
scrollspot extract urls.txt --format kml -o trip.kml --lang he
scrollspot serve
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.status import Status
from rich.table import Table

from scrollspot import __version__
from scrollspot.core.config import get_settings
from scrollspot.core.logs import setup_logging
from scrollspot.domain.models import ExtractionResult
from scrollspot.services.export import FORMATS, export
from scrollspot.services.pipeline import Options

app = typer.Typer(add_completion=False, help="Turn recommendation videos into a map of places.")
console = Console(stderr=True)


def _read_urls(sources: list[str]) -> list[str]:
    urls: list[str] = []
    for src in sources:
        path = Path(src)
        # A .txt (or extension-less) file is a list of links; videos and images are posts.
        if "://" not in src and path.is_file() and path.suffix.lower() in {"", ".txt", ".list"}:
            urls += [
                ln.strip()
                for ln in path.read_text().splitlines()
                if ln.strip() and not ln.startswith("#")
            ]
        else:
            urls.append(src)
    return urls


def _print_table(result: ExtractionResult) -> None:
    table = Table(title=result.summary or result.post.url, show_lines=False)
    for col in ("#", "Place", "Category", "City", "Conf.", "Found on map", "Why"):
        table.add_column(col, overflow="fold")
    for i, p in enumerate(result.places, 1):
        table.add_row(
            str(i),
            p.name,
            p.category,
            p.city or "",
            f"{p.confidence:.2f}",
            _map_cell(p),
            p.why[:80],
        )
    console.print(table)
    for w in result.warnings:
        console.print(f"[yellow]warning:[/] {w}")
    footer = "  ".join(f"{t.stage}: {t.seconds:.1f}s" for t in result.timings)
    if result.cached:
        footer = "from cache (use --no-cache to run again)"
    if result.usage:
        u = result.usage
        footer += f"  ·  {u.backend}: {u.input_tokens:,} in / {u.output_tokens:,} out tokens"
        if u.cost_usd:
            footer += f", ${u.cost_usd:.3f}"
    console.print(f"[dim]{footer}[/]")


REVIEW_TEXT = {
    "name_mismatch": "different name on the map",
    "far_away": "far from the other places",
    "not_found": "not found on the map",
    "low_confidence": "model unsure",
}


def _map_cell(p) -> str:
    text = (p.geo.address or "yes")[:40] if p.geo else ""
    if p.needs_review:
        note = REVIEW_TEXT.get(p.review_reason or "", "check")
        return f"{text} [yellow]check: {note}[/]".strip()
    return text


@app.command()
def extract(
    sources: Annotated[
        list[str], typer.Argument(help="Post URLs, or text files with one URL per line.")
    ],
    output: Annotated[
        Path | None, typer.Option("-o", "--output", help="Write results here.")
    ] = None,
    fmt: Annotated[str, typer.Option("-f", "--format", help=f"One of: {', '.join(FORMATS)}")] = "",
    lang: Annotated[str, typer.Option(help="Language for the 'why' text (en, he, ...).")] = "en",
    backend: Annotated[
        str,
        typer.Option(
            help="LLM backend: api, claude-code (your Claude plan), ollama (free, local), or auto."
        ),
    ] = "auto",
    transcribe: Annotated[bool, typer.Option(help="Transcribe speech with Whisper.")] = True,
    ocr: Annotated[bool, typer.Option(help="Read on-screen text.")] = True,
    geocode: Annotated[bool, typer.Option(help="Look each place up on the map.")] = True,
    comments: Annotated[bool, typer.Option(help="Also scrape top comments.")] = False,
    cookies_from_browser: Annotated[
        str | None, typer.Option(help="Browser to take cookies from (needed for Instagram).")
    ] = None,
    keep_media: Annotated[
        Path | None, typer.Option(help="Keep downloaded video and frames in this folder.")
    ] = None,
    cache: Annotated[
        bool, typer.Option(help="Reuse earlier results for the same link (stored in SQLite).")
    ] = True,
    verbose: Annotated[bool, typer.Option("-v", "--verbose")] = False,
) -> None:
    """Extract the places recommended in one or more posts."""
    setup_logging("INFO" if verbose else "WARNING")
    overrides: dict = {"output_language": lang, "backend": backend}
    if cookies_from_browser:
        overrides["cookies_from_browser"] = cookies_from_browser
    settings = get_settings(**overrides)
    from scrollspot.bootstrap import build_container, make_pipeline

    pipeline = make_pipeline(settings, cache=build_container(settings, queue=False).cache)
    options = Options(
        transcribe=transcribe, ocr=ocr, geocode=geocode, comments=comments, use_cache=cache
    )

    results: list[ExtractionResult] = []
    for url in _read_urls(sources):
        workdir = keep_media / url.rstrip("/").split("/")[-1] if keep_media else None
        with console.status(f"[bold]{url}") as status:

            def report(stage: str, u: str = url, st: Status = status) -> None:
                st.update(f"[bold]{u}[/] · {stage}")

            try:
                result = pipeline.run(url, options, workdir=workdir, progress=report)
            except Exception as exc:
                console.print(f"[red]failed:[/] {url}: {exc}")
                continue
        _print_table(result)
        results.append(result)

    if not results:
        raise typer.Exit(1)
    fmt = fmt or (output.suffix.lstrip(".") if output else "json")
    text = export(results, fmt)
    if output:
        output.write_text(text, encoding="utf-8")
        total = sum(len(r.places) for r in results)
        console.print(f"[green]saved {total} places to {output}[/]")
    else:
        typer.echo(text)


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: Annotated[bool, typer.Option(help="Auto-reload on code changes.")] = False,
    json_logs: Annotated[bool, typer.Option(help="One JSON object per log line.")] = False,
    demo: Annotated[
        bool, typer.Option(help="Return a sample result for any link. No keys needed.")
    ] = False,
) -> None:
    """Run the web app, the REST API and the /metrics endpoint."""
    import os

    import uvicorn

    setup_logging(fmt="json" if json_logs else None)
    if demo:
        os.environ["SCROLLSPOT_DEMO"] = "1"
    uvicorn.run("scrollspot.api.app:app", host=host, port=port, reload=reload, log_config=None)


@app.command()
def worker(
    burst: Annotated[bool, typer.Option(help="Exit when the queue is empty.")] = False,
    json_logs: Annotated[bool, typer.Option(help="One JSON object per log line.")] = False,
) -> None:
    """Process jobs from Redis (when SCROLLSPOT_QUEUE=redis). Run as many as you need."""
    from redis import Redis
    from rq import Queue, Worker
    from rq.utils import import_attribute

    from scrollspot.adapters.queue import ABANDONED_FUNCTION, QUEUE_NAME

    setup_logging(fmt="json" if json_logs else None)
    settings = get_settings()
    connection = Redis.from_url(settings.redis_url)
    Worker(
        [Queue(QUEUE_NAME, connection=connection)],
        connection=connection,
        work_horse_killed_handler=import_attribute(ABANDONED_FUNCTION),
    ).work(burst=burst)


@app.command()
def migrate() -> None:
    """Create or upgrade the database schema (also done automatically on startup)."""
    from scrollspot.adapters.db import make_engine
    from scrollspot.adapters.db import migrate as run_migrations

    settings = get_settings()
    run_migrations(make_engine(settings.resolved_database_url))
    backend = settings.resolved_database_url.split(":")[0]
    console.print(f"[green]database is up to date[/] ({backend})")


@app.command("reset-account")
def reset_account(
    email: Annotated[str, typer.Argument(help="The Google email the account signed in with.")],
) -> None:
    """Give an account a fresh start: its history and lists go back to the no-account
    history on this server, so the next visit shows only what it runs from now on."""
    from scrollspot.bootstrap import build_container
    from scrollspot.services.accounts import AccountService

    container = build_container(queue=False)
    try:
        service = container.accounts or AccountService(
            container.users,
            container.jobs,
            container.places,
            container.trips,
            container.google_lists,
            container.preferences,
            verifier=None,  # type: ignore[arg-type]
        )
        done = service.reset(email)
    finally:
        container.close()
    if done is None:
        console.print(f"[red]no account signed in as {email}[/]")
        raise typer.Exit(1)
    user, jobs, places = done
    console.print(
        f"[green]{user.email}[/] starts fresh: {jobs} searches and {places} saved places moved out"
    )


@app.command("google-check")
def google_check(
    names: Annotated[
        list[str] | None,
        typer.Argument(help='Places to look up, e.g. "Roscioli, Rome". Default: three in Rome.'),
    ] = None,
) -> None:
    """Check this server's GOOGLE_MAPS_API_KEY: the Maps Tools API (saving places to Google
    Maps as a list) and the Places API (New) (each place's card: photo, rating, opening
    hours, open now, phone, description). Prints what works and Google's own reason for
    what doesn't."""
    import httpx

    from scrollspot.adapters.maps.google_places import GooglePlacesGeocoder
    from scrollspot.adapters.maps.maps_tools import MapsTools
    from scrollspot.core.config import get_settings
    from scrollspot.domain.google import NameQuery
    from scrollspot.domain.urls import shortlist_url

    key = get_settings().google_maps_api_key
    if not key:
        console.print("[red]GOOGLE_MAPS_API_KEY is not set in backend/.env[/]")
        raise typer.Exit(1)
    queries = names or [
        "Roscioli, Rome",
        "Gelateria Giolitti, Via degli Uffici del Vicario, Rome",
        "Pantheon, Rome",
    ]

    console.print("[bold]Maps Tools API[/] (saving lists to Google Maps)")
    try:
        answer = MapsTools(key).resolve([NameQuery(q) for q in queries])
    except httpx.HTTPStatusError as e:
        console.print(f"[red]refused ({e.response.status_code}):[/] {e.response.text[:400]}")
    else:
        unsure = answer.unsure or [None] * len(queries)
        for query, place_id, guess in zip(queries, answer.place_ids, unsure, strict=True):
            if place_id:
                console.print(f"  [green]found[/]  {query}  {place_id}")
            elif guess:
                console.print(f"  [yellow]unsure[/]  {query}  (Google guessed {guess})")
            else:
                console.print(f"  [red]not found[/]  {query}")
        found = [p for p in answer.place_ids if p]
        if found:
            console.print("  Open this on your phone to save them as a list in Google Maps:")
            print("  " + shortlist_url(found))

    console.print("\n[bold]Places API (New)[/] (place cards: hours, open now, photos)")
    places = GooglePlacesGeocoder(key, "he")
    try:
        hits = places.search(queries[0], language="he", limit=1)
        details = places.details(hits[0].ref, "he") if hits else None
    except httpx.HTTPStatusError as e:
        console.print(f"[red]refused ({e.response.status_code}):[/] {e.response.text[:400]}")
        console.print(
            "  Enable it at https://console.cloud.google.com/apis/library/"
            "places.googleapis.com for the project of this key."
        )
        return
    if details is None:
        console.print(f"[red]nothing found for[/] {queries[0]}")
        return
    hours = details.hours
    rows = {
        "name": details.name,
        "rating": f"{details.rating} ({details.rating_count})" if details.rating else None,
        "open now": None if not hours or hours.open_now is None else str(hours.open_now),
        "hours": hours.week[0] if hours and hours.week else None,
        "description": details.summary,
        "photo": details.photo.url[:60] if details.photo else None,
        "phone": details.phone_display,
    }
    for label, value in rows.items():
        mark = "[green]ok[/]  " if value else "[yellow]none[/]"
        console.print(f"  {mark} {label}: {value or ''}")


@app.command()
def openapi(
    output: Annotated[Path | None, typer.Option("-o", help="Write to a file.")] = None,
) -> None:
    """Print the OpenAPI schema (the frontend generates its typed client from it)."""
    import json
    import tempfile

    from scrollspot.api.app import create_app

    with tempfile.TemporaryDirectory() as tmp:
        settings = get_settings(data_dir=Path(tmp))
        app = create_app(settings, database_url=f"sqlite:///{tmp}/schema.db")
        text = json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"
        app.state.container.close()
    if output:
        output.write_text(text, encoding="utf-8")
    else:
        typer.echo(text, nl=False)


@app.command("eval")
def eval_cmd(
    dataset: Annotated[Path, typer.Argument(help="JSONL file of labelled posts.")],
    report: Annotated[Path | None, typer.Option(help="Write the full report as JSON.")] = None,
    predictions: Annotated[
        Path | None, typer.Option(help="Score saved predictions instead of running.")
    ] = None,
    threshold: Annotated[float, typer.Option(help="Name similarity needed to match.")] = 0.8,
    backend: Annotated[str, typer.Option(help="LLM backend to evaluate.")] = "auto",
    transcribe: Annotated[bool, typer.Option(help="Transcribe speech with Whisper.")] = True,
    research: Annotated[
        bool, typer.Option(help="Search the web for places not on the map (costs more).")
    ] = False,
    min_f1: Annotated[
        float | None, typer.Option(help="Exit with an error if F1 is below this (for CI).")
    ] = None,
) -> None:
    """Measure how well places are identified and pinned on labelled posts."""
    import json

    from scrollspot.services.evaluate import (
        Predicted,
        evaluate,
        interval,
        load_dataset,
        predictions_from_file,
    )

    setup_logging("WARNING")
    if predictions:
        predict = predictions_from_file(predictions)
    else:
        from scrollspot.bootstrap import make_pipeline

        pipeline = make_pipeline(get_settings(backend=backend))
        pins = any(p.lat is not None for item in load_dataset(dataset) for p in item.places)
        options = Options(transcribe=transcribe, geocode=pins, research=research, use_cache=False)

        def predict(source: str) -> list[Predicted]:
            return [Predicted.of(p) for p in pipeline.run(source, options).places]

    def show(item) -> None:
        mark = "[red]error[/]" if item.error else f"P {item.precision:.2f}  R {item.recall:.2f}"
        console.print(f"{mark}  {item.source}")
        for name in item.missed:
            console.print(f"    [yellow]missed[/] {name}")
        for name in item.extra:
            console.print(f"    [magenta]extra[/]  {name}")
        for name in item.misplaced:
            console.print(f"    [red]misplaced[/] {name}")
        if item.error:
            console.print(f"    {item.error}")

    result = evaluate(dataset, predict, threshold=threshold, on_item=show)
    console.print(
        f"\n[bold]{len(result.items)} posts · precision {result.precision:.2f} · "
        f"recall {result.recall:.2f} · F1 {result.f1:.2f}[/]"
    )
    for label, part in [("all", result), *result.by_language().items()]:
        found = interval(part.tp, part.expected)
        line = f"{label}: found {part.tp}/{part.expected} (95% {found[0]:.0%}-{found[1]:.0%})"
        if part.located:
            low, high = interval(part.pinned, part.located)
            line += f" · right branch {part.pinned}/{part.located} (95% {low:.0%}-{high:.0%})"
            line += f" · wrong pins not marked for review {part.unflagged}"
        console.print(line)
    if report:
        report.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    if min_f1 is not None and result.f1 < min_f1:
        raise typer.Exit(1)


@app.command()
def version() -> None:
    """Print the version."""
    typer.echo(__version__)


if __name__ == "__main__":  # pragma: no cover
    app()
