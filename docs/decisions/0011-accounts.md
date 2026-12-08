# 0011. Sign in with Google for identity only, guests by cookie

**Status:** Accepted

## Context
Lists and history have to follow people across devices, and trying the app must not require an account. The obvious wish, managing the user's Google Maps lists after they connect their Google account, is not possible: Google offers no API for saved lists, and the My Maps API was deprecated.

## Decision
- **Sign in with Google, identity only.** The browser gets an ID token from Google Identity Services; the API verifies its signature, audience, issuer, expiry and that the email is verified, then keys the user as `google:<sub>`. No OAuth scopes beyond profile and email, so no Google verification process, no access tokens to store, and nothing to leak.
- **Sessions in a signed, HTTP-only, SameSite=Lax cookie.** It holds only a user id or a guest id. The secret comes from settings, or is generated once per install for local use.
- **Guests are owners too.** Without signing in, each browser gets a `guest:<uuid>` owner. Signing in moves that owner's jobs and places into the account, merging places saved in both. The first account on an install also inherits the data of the single local user it had before sign-in existed.
- **Isolation in one place.** Every route resolves the owner through one dependency (`current_owner`), and job reads check ownership as well as existence.

## Consequences
- People can use the app immediately, and nothing is lost when they sign up.
- Adding another provider (Apple, email links) is a new `IdentityVerifier`; nothing else changes.
- Google Maps lists stay out of reach: places go in through the guided flow, and reading existing lists will come from a Google Takeout import.
