"""Signing in, and carrying a guest's history over to their account."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from scrollspot.domain.ports import IdentityVerifier, JobRepository, PlaceRepository, UserRepository
from scrollspot.domain.users import LOCAL_OWNER, User, is_guest

log = logging.getLogger(__name__)


@dataclass
class SignIn:
    user: User
    created: bool
    moved_jobs: int
    moved_places: int


class AccountService:
    def __init__(
        self,
        users: UserRepository,
        jobs: JobRepository,
        places: PlaceRepository,
        verifier: IdentityVerifier,
    ) -> None:
        self.users = users
        self.jobs = jobs
        self.places = places
        self.verifier = verifier

    def sign_in(self, token: str, previous_owner: str | None) -> SignIn:
        """Verify the token, create or refresh the user, and move what they did as a guest
        into the account. The very first account on an install also inherits the data of
        the single local user it had before sign-in existed."""
        identity = self.verifier.verify(token)
        user, created = self.users.upsert(identity)
        moved_jobs = moved_places = 0
        sources = [previous_owner] if previous_owner and is_guest(previous_owner) else []
        if created and self.users.count() == 1:
            sources.append(LOCAL_OWNER)
        for source in sources:
            moved_jobs += self.jobs.transfer(source, user.id)
            moved_places += self.places.transfer(source, user.id)
        log.info(
            "signed in",
            extra={"user": user.id, "new": created, "jobs": moved_jobs, "places": moved_places},
        )
        return SignIn(user, created, moved_jobs, moved_places)
