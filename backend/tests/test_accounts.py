"""Sign in with Google, per-user data, and carrying a guest's history into the account."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from scrollspot.domain.models import ExtractionResult, Platform, Post, ResolvedPlace
from scrollspot.domain.users import Identity, InvalidToken

PEOPLE = {
    "maya-token": Identity(subject="111", email="maya@example.com", name="Maya"),
    "avner-token": Identity(subject="222", email="avner@example.com", name="Avner"),
}


class FakeGoogle:
    def verify(self, token: str) -> Identity:
        if token not in PEOPLE:
            raise InvalidToken("bad signature")
        return PEOPLE[token]


class Instant:
    def run(self, url, options, progress=None, on_update=None):
        return ExtractionResult(
            post=Post(url=url, platform=Platform.TIKTOK, id="1"),
            places=[ResolvedPlace(name="Giolitti", category="gelato", confidence=0.9)],
        )


def _place(name: str, **kw) -> dict:
    return {"name": name, "city": "Rome", "maps_url": "m", **kw}


@pytest.fixture
def app(make_app):
    return make_app(lambda lang: Instant(), verifier=FakeGoogle(), google_client_id="client-123")


def test_without_sign_in_configured_there_is_one_local_user(make_app) -> None:
    client = TestClient(make_app())
    me = client.get("/api/auth/me").json()
    assert me == {"user": None, "sign_in_enabled": False, "google_client_id": None, "guest": False}
    assert client.post("/api/auth/google", json={"credential": "x"}).status_code == 404


def test_guest_history_moves_into_the_account(app) -> None:
    browser = TestClient(app)
    me = browser.get("/api/auth/me").json()
    assert me["guest"] and me["sign_in_enabled"] and me["google_client_id"] == "client-123"

    job = browser.post("/api/jobs", json={"url": "https://www.tiktok.com/@a/video/1"}).json()
    browser.post("/api/places", json={"places": [_place("Roscioli", source="s1")]})

    signed = browser.post("/api/auth/google", json={"credential": "maya-token"}).json()
    assert signed["user"]["name"] == "Maya" and signed["created"]
    assert signed["moved_places"] == 1 and signed["moved_jobs"] == 1
    assert browser.get("/api/auth/me").json()["user"]["email"] == "maya@example.com"
    assert [p["name"] for p in browser.get("/api/places").json()] == ["Roscioli"]
    assert browser.get(f"/api/jobs/{job['id']}").status_code == 200

    # Same account on another device: everything is there.
    phone = TestClient(app)
    phone.post("/api/auth/google", json={"credential": "maya-token"})
    assert [p["name"] for p in phone.get("/api/places").json()] == ["Roscioli"]
    assert [j["id"] for j in phone.get("/api/jobs").json()] == [job["id"]]

    # Signing out leaves a fresh guest with nothing.
    browser.post("/api/auth/logout")
    assert browser.get("/api/auth/me").json()["guest"]
    assert browser.get("/api/places").json() == []


def test_people_cannot_see_each_others_data(app) -> None:
    maya, avner = TestClient(app), TestClient(app)
    maya.post("/api/auth/google", json={"credential": "maya-token"})
    avner.post("/api/auth/google", json={"credential": "avner-token"})

    job = maya.post("/api/jobs", json={"url": "https://www.tiktok.com/@a/video/1"}).json()
    [saved] = maya.post("/api/places", json={"places": [_place("Giolitti")]}).json()

    assert avner.get("/api/places").json() == []
    assert avner.get("/api/jobs").json() == []
    assert avner.get(f"/api/jobs/{job['id']}").status_code == 404
    assert avner.get(f"/api/jobs/{job['id']}/export").status_code == 404
    assert avner.patch(f"/api/places/{saved['id']}", json={"in_google": True}).status_code == 404
    assert avner.delete(f"/api/places/{saved['id']}").status_code == 404
    assert maya.get(f"/api/jobs/{job['id']}").status_code == 200


def test_a_place_saved_as_guest_and_in_the_account_is_merged(app) -> None:
    device = TestClient(app)
    device.post("/api/auth/google", json={"credential": "maya-token"})
    device.post("/api/places", json={"places": [_place("Giolitti", source="old")]})
    device.post("/api/auth/logout")

    device.post("/api/places", json={"places": [_place("Giolitti", source="new")]})
    [mine] = device.get("/api/places").json()
    device.patch(f"/api/places/{mine['id']}", json={"in_google": True})
    device.post("/api/auth/google", json={"credential": "maya-token"})

    [merged] = device.get("/api/places").json()
    assert merged["sources"] == ["old", "new"] and merged["in_google"]


def test_another_branch_saved_as_a_guest_stays_its_own_place(app) -> None:
    device = TestClient(app)
    device.post("/api/auth/google", json={"credential": "maya-token"})
    trastevere = _place("Zara", lat=41.889, lon=12.469, source="old")
    device.post("/api/places", json={"places": [trastevere]})
    device.post("/api/auth/logout")

    corso = _place("Zara", lat=41.903, lon=12.480, source="new", why="Bigger")
    [guest] = device.post("/api/places", json={"places": [corso]}).json()
    trip = device.post("/api/trips", json={"destination": {"label": "Oslo"}}).json()
    path = f"/api/trips/{trip['id']}"
    device.post(f"{path}/stops", json={"place_ids": [guest["id"]]})
    signed = device.post("/api/auth/google", json={"credential": "maya-token"}).json()
    assert signed["moved_places"] == 1

    places = {p["lat"]: p for p in device.get("/api/places").json()}
    assert places.keys() == {41.889, 41.903}
    assert places[41.903]["why"] == "Bigger" and places[41.903]["sources"] == ["new"]
    # The trip planned as a guest still goes to the branch it was planned with.
    [stop] = device.get(path).json()["places"]
    assert stop["lat"] == 41.903

    # Saved once more as a guest, each branch finds its own.
    device.post("/api/auth/logout")
    device.post("/api/places", json={"places": [corso, trastevere]})
    device.post("/api/auth/google", json={"credential": "maya-token"})
    assert len(device.get("/api/places").json()) == 2


def test_a_place_in_both_takes_what_the_account_did_not_know(app) -> None:
    device = TestClient(app)
    device.post("/api/auth/google", json={"credential": "maya-token"})
    device.post("/api/places", json={"places": [_place("Giolitti", why="Gelato")]})
    device.post("/api/auth/logout")
    known = {"lat": 41.901, "lon": 12.477, "address": "Via 40", "google_place_id": "ChIJ1"}
    device.post("/api/places", json={"places": [_place("Giolitti", why="Other", **known)]})
    device.post("/api/auth/google", json={"credential": "maya-token"})

    [merged] = device.get("/api/places").json()
    assert merged["why"] == "Gelato" and known.items() <= merged.items()


def test_a_new_account_starts_with_only_what_its_owner_ran(make_app) -> None:
    before = TestClient(make_app())  # no sign-in yet: the local user
    before.post("/api/places", json={"places": [_place("Pizzarium")]})
    before.app.state.container.close()

    after = TestClient(make_app(verifier=FakeGoogle(), google_client_id="c"))
    after.post("/api/places", json={"places": [_place("Giolitti")]})  # as a guest
    after.post("/api/auth/google", json={"credential": "maya-token"})
    # the guest's own save comes along, the install's earlier history does not
    assert [p["name"] for p in after.get("/api/places").json()] == ["Giolitti"]


def test_reset_account_gives_an_account_a_fresh_start(
    make_app, database_url, tmp_path, monkeypatch
) -> None:
    from typer.testing import CliRunner

    from scrollspot.cli import app as cli

    browser = TestClient(make_app(verifier=FakeGoogle(), google_client_id="c"))
    browser.post("/api/auth/google", json={"credential": "maya-token"})
    browser.post("/api/places", json={"places": [_place("Giolitti")]})
    browser.app.state.container.close()

    monkeypatch.setenv("SCROLLSPOT_DATABASE_URL", database_url)
    monkeypatch.setenv("SCROLLSPOT_DATA_DIR", str(tmp_path))
    email = FakeGoogle().verify("maya-token").email
    result = CliRunner().invoke(cli, ["reset-account", email.upper()])
    assert result.exit_code == 0, result.output
    assert "1 saved places" in result.output

    again = TestClient(make_app(verifier=FakeGoogle(), google_client_id="c"))
    again.post("/api/auth/google", json={"credential": "maya-token"})
    assert again.get("/api/places").json() == []
    assert CliRunner().invoke(cli, ["reset-account", "nobody@example.com"]).exit_code == 1


def test_a_forged_token_is_refused(app) -> None:
    browser = TestClient(app)
    response = browser.post("/api/auth/google", json={"credential": "forged"})
    assert response.status_code == 401
    assert browser.get("/api/auth/me").json()["user"] is None


def test_the_session_cookie_is_signed_and_http_only(app) -> None:
    browser = TestClient(app)
    response = browser.post("/api/auth/google", json={"credential": "maya-token"})
    cookie = response.headers["set-cookie"]
    assert "scrollspot_session=" in cookie and "httponly" in cookie.lower()
    assert "samesite=lax" in cookie.lower()
    browser.cookies.clear()
    browser.cookies.set("scrollspot_session", cookie.split(";")[0].split("=", 1)[1][:-4] + "AAAA")
    assert browser.get("/api/auth/me").json()["user"] is None


def test_google_verifier_checks_issuer_and_verified_email(monkeypatch) -> None:
    from google.oauth2 import id_token

    from scrollspot.adapters.identity import GoogleIdentityVerifier

    claims = {
        "iss": "https://accounts.google.com",
        "sub": "111",
        "email": "maya@example.com",
        "email_verified": True,
        "name": "Maya",
    }
    seen = {}

    def fake_verify(token, request, audience):
        seen["audience"] = audience
        if token == "expired":
            raise ValueError("Token expired")
        return dict(claims)

    monkeypatch.setattr(id_token, "verify_oauth2_token", fake_verify)
    verifier = GoogleIdentityVerifier("client-123")
    identity = verifier.verify("good")
    assert identity.user_id == "google:111" and identity.name == "Maya"
    assert seen["audience"] == "client-123"

    with pytest.raises(InvalidToken):
        verifier.verify("expired")
    claims["email_verified"] = False
    with pytest.raises(InvalidToken):
        verifier.verify("good")
    claims |= {"email_verified": True, "iss": "evil.example"}
    with pytest.raises(InvalidToken):
        verifier.verify("good")


def test_a_guests_trips_move_into_the_account_and_stay_private(app) -> None:
    guest = TestClient(app)
    guest.post("/api/places", json={"places": [_place("Roscioli")]})
    trip = guest.post(
        "/api/trips", json={"title": "Rome", "destination": {"label": "Rome", "city": "Rome"}}
    ).json()

    signed = guest.post("/api/auth/google", json={"credential": "maya-token"}).json()
    assert signed["moved_trips"] == 1
    assert [t["id"] for t in guest.get("/api/trips").json()] == [trip["id"]]

    avner = TestClient(app)
    avner.post("/api/auth/google", json={"credential": "avner-token"})
    assert avner.get("/api/trips").json() == []
    assert avner.get(f"/api/trips/{trip['id']}").status_code == 404
    assert avner.delete(f"/api/trips/{trip['id']}").status_code == 404


def test_preferences_come_along_unless_the_account_has_its_own(app) -> None:
    """How lists are organised, chosen as a guest, is the account's on signing in, and
    on every device; an account that chose already keeps its own choice. Kinds are divided
    generally until the user says otherwise."""
    browser = TestClient(app)
    assert browser.get("/api/preferences").json() == {"lists_by": "kind", "kinds": "general"}
    chosen = {"lists_by": "place", "kinds": "specific"}
    assert browser.put("/api/preferences", json=chosen).status_code == 200
    browser.post("/api/auth/google", json={"credential": "maya-token"})
    phone = TestClient(app)
    phone.post("/api/auth/google", json={"credential": "maya-token"})
    assert phone.get("/api/preferences").json() == chosen

    laptop = TestClient(app)
    laptop.put("/api/preferences", json={"lists_by": "both"})
    laptop.post("/api/auth/google", json={"credential": "maya-token"})
    assert laptop.get("/api/preferences").json() == chosen
    assert laptop.put("/api/preferences", json={"lists_by": "city"}).status_code == 422
