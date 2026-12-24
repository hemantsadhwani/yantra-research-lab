"""Who is asking: a person and their team, read only from a token that Cognito signed.

The service checks each token itself. API Gateway could do it, but it would hold back the live steps.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

TEAM_GROUP = "team-"                                 # the Cognito group of team "north" is "team-north"
TEAM_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")   # no "#": it separates the parts of a row's key
SIGNED_CLAIMS = ["exp", "iat", "iss", "sub", "client_id", "token_use"]
CLOCK_SECONDS = 30                                   # how far two clocks may differ


class NotAllowed(Exception):
    """The service refuses this caller. It holds what the page is told."""

    def __init__(self, status: int, error: str, message: str) -> None:
        super().__init__(message)
        self.status, self.error, self.message = status, error, message


@dataclass(frozen=True)
class Person:
    id: str                 # Cognito's own id for the person; never typed by anyone
    name: str
    team: str | None        # None: the person works alone

    @property
    def space(self) -> str:
        """The one private space this person may read and write. A person can never be named like a team."""
        return f"team#{self.team}" if self.team else f"person#{self.id}"


def signed_out(reason: str) -> NotAllowed:
    return NotAllowed(401, "signed_out", f"{reason} Sign in again.")


def person_of(claims: dict[str, Any]) -> Person:
    """The person a checked token names. Two teams, or a team name we cannot read, is refused."""
    groups = claims.get("cognito:groups") or []
    if not isinstance(groups, list) or not all(isinstance(group, str) for group in groups):
        raise NotAllowed(403, "no_team", "Your teams could not be read. Ask your admin.")
    teams = [group.removeprefix(TEAM_GROUP) for group in groups if group.startswith(TEAM_GROUP)]
    if len(teams) > 1:
        raise NotAllowed(403, "no_team", "You are in two teams. Ask your admin to keep you in one.")
    if teams and not TEAM_NAME.fullmatch(teams[0]):
        raise NotAllowed(403, "no_team", "Your team's name is not usable. Ask your admin to fix it.")
    return Person(id=claims["sub"], name=str(claims.get("username", "")), team=teams[0] if teams else None)


class TokenCheck:
    """Checks an access token of one user pool and one app. ``key_for`` finds the public key of a token."""

    def __init__(self, issuer: str, client: str, key_for: Callable[[str], Any] | None = None) -> None:
        self._issuer, self._client = issuer, client
        self._key_for = key_for or self._published_key
        self._keys: Any = None

    def _published_key(self, token: str) -> Any:
        """The key from Cognito's public list, which is fetched once an hour."""
        from jwt import PyJWKClient  # here, so the public demo does not wait for it
        if self._keys is None:
            self._keys = PyJWKClient(f"{self._issuer}/.well-known/jwks.json", lifespan=3600, timeout=5)
        return self._keys.get_signing_key_from_jwt(token).key

    def _key(self, token: str) -> Any:
        """The public key for this token. When Cognito's list cannot be read, that is our problem, not the person's."""
        from jwt import PyJWKClientConnectionError
        try:
            return self._key_for(token)
        except (PyJWKClientConnectionError, ValueError) as error:
            raise NotAllowed(503, "try_later", "Sign-ins cannot be checked right now. Try again in a moment.") from error

    def person(self, header: str) -> Person:
        """The person behind an ``Authorization`` header, or ``NotAllowed``."""
        import jwt
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise signed_out("You are not signed in.")
        try:
            claims = jwt.decode(token, self._key(token), algorithms=["RS256"], issuer=self._issuer,
                                leeway=CLOCK_SECONDS, options={"require": SIGNED_CLAIMS})
        except jwt.ExpiredSignatureError as error:
            raise signed_out("Your sign-in has ended.") from error
        except jwt.PyJWTError as error:
            raise signed_out("Your sign-in could not be checked.") from error
        # Cognito puts the app in client_id, not in the usual aud claim. An ID token has the same signature.
        if claims["token_use"] != "access" or claims["client_id"] != self._client:
            raise signed_out("This sign-in is not for the console.")
        return person_of(claims)
