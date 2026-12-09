"""Sign in with Google, the current account, and signing out."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from scrollspot.adapters.identity import InvalidToken
from scrollspot.api.deps import ContainerDep, Owner
from scrollspot.domain.base import Schema
from scrollspot.domain.users import User, is_guest

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Me(Schema):
    user: User | None = None
    sign_in_enabled: bool
    google_client_id: str | None = None
    guest: bool


class GoogleSignIn(Schema):
    credential: str


class SignedIn(Schema):
    user: User
    created: bool
    moved_jobs: int
    moved_places: int
    moved_trips: int


@router.get("/me", summary="Who is signed in, and whether sign-in is available")
def me(request: Request, c: ContainerDep, owner: Owner) -> Me:
    user = c.users.get(owner) if c.accounts and not is_guest(owner) else None
    if c.accounts and user is None and request.session.get("user"):
        request.session.pop("user")  # the account no longer exists
    return Me(
        user=user,
        sign_in_enabled=c.accounts is not None,
        google_client_id=c.settings.google_client_id,
        guest=c.accounts is not None and user is None,
    )


@router.post("/google", summary="Sign in with a Google ID token")
def google(body: GoogleSignIn, request: Request, c: ContainerDep, owner: Owner) -> SignedIn:
    if c.accounts is None:
        raise HTTPException(404, "sign-in is not configured")
    try:
        result = c.accounts.sign_in(body.credential, previous_owner=owner)
    except InvalidToken as exc:
        raise HTTPException(401, f"sign-in failed: {exc}") from exc
    request.session.clear()  # a fresh session, so nothing from before carries over
    request.session["user"] = result.user.id
    return SignedIn(
        user=result.user,
        created=result.created,
        moved_jobs=result.moved_jobs,
        moved_places=result.moved_places,
        moved_trips=result.moved_trips,
    )


@router.post("/logout", status_code=204, summary="Sign out of this browser")
def logout(request: Request) -> None:
    request.session.clear()
