"""Verifying "Sign in with Google" tokens.

The browser gets an ID token from Google Identity Services and posts it to the API. We
check its signature, audience (our client id), issuer and expiry with Google's library,
and read who it belongs to. Sign-in asks Google for identity only (name, email,
picture): no access to the user's Maps, Drive or anything else.
"""

from __future__ import annotations

from scrollspot.domain.users import Identity


class InvalidToken(ValueError):
    pass


ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})


class GoogleIdentityVerifier:
    def __init__(self, client_id: str) -> None:
        from google.auth.transport import requests as google_requests

        self.client_id = client_id
        self._transport = google_requests.Request()  # caches Google's signing keys

    def verify(self, token: str) -> Identity:
        from google.oauth2 import id_token

        try:
            claims = id_token.verify_oauth2_token(token, self._transport, self.client_id)
        except ValueError as exc:
            raise InvalidToken(str(exc)) from exc
        if claims.get("iss") not in ISSUERS:
            raise InvalidToken("token was not issued by Google")
        if claims.get("email") and not claims.get("email_verified", False):
            raise InvalidToken("email address is not verified")
        return Identity(
            provider="google",
            subject=str(claims["sub"]),
            email=claims.get("email"),
            name=claims.get("name"),
            picture=claims.get("picture"),
        )
