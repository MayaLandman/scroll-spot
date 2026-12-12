"""Signing in, and carrying a guest's history over to their account."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from scrollspot.domain.ports import (
    GoogleListRepository,
    IdentityVerifier,
    JobRepository,
    PlaceRepository,
    PreferenceRepository,
    TripRepository,
    UserRepository,
)
from scrollspot.domain.users import LOCAL_OWNER, User, is_guest

log = logging.getLogger(__name__)


@dataclass
class SignIn:
    user: User
    created: bool
    moved_jobs: int
    moved_places: int
    moved_trips: int


class AccountService:
    def __init__(
        self,
        users: UserRepository,
        jobs: JobRepository,
        places: PlaceRepository,
        trips: TripRepository,
        google_lists: GoogleListRepository,
        preferences: PreferenceRepository,
        verifier: IdentityVerifier,
    ) -> None:
        self.users = users
        self.jobs = jobs
        self.places = places
        self.trips = trips
        self.google_lists = google_lists
        self.preferences = preferences
        self.verifier = verifier

    def sign_in(self, token: str, previous_owner: str | None) -> SignIn:
        """Verify the token, create or refresh the user, and move what they did as a guest
        in this browser into the account. Nothing else comes with it: a new account starts
        with only the searches its owner ran, never the install's no-account history."""
        identity = self.verifier.verify(token)
        user, created = self.users.upsert(identity)
        moved_jobs = moved_places = moved_trips = 0
        if previous_owner and is_guest(previous_owner):
            moved_jobs = self.jobs.transfer(previous_owner, user.id)
            moved_places = self.places.transfer(previous_owner, user.id)
            moved_trips = self.trips.transfer(previous_owner, user.id)
            self.google_lists.transfer(previous_owner, user.id)
            self.preferences.transfer(previous_owner, user.id)
        log.info(
            "signed in",
            extra={"user": user.id, "new": created, "jobs": moved_jobs, "places": moved_places},
        )
        return SignIn(user, created, moved_jobs, moved_places, moved_trips)

    def reset(self, email: str) -> tuple[User, int, int] | None:
        """Give an account a fresh start: its searches, saved places and trips go back to
        the install's no-account history (nothing is deleted). None if no such account."""
        user = self.users.by_email(email)
        if user is None:
            return None
        jobs = self.jobs.transfer(user.id, LOCAL_OWNER)
        places = self.places.transfer(user.id, LOCAL_OWNER)
        self.trips.transfer(user.id, LOCAL_OWNER)
        self.google_lists.transfer(user.id, LOCAL_OWNER)
        self.preferences.transfer(user.id, LOCAL_OWNER)
        log.info("account reset", extra={"user": user.id, "jobs": jobs, "places": places})
        return user, jobs, places
