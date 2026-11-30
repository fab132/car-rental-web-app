"""Pocket ID as the passkey sign-in provider (OpenID Connect).

Authorization Code flow with PKCE (S256), through Authlib:
1. /login/passkey redirects to Pocket ID with state, nonce and a code challenge.
2. The person signs in with a passkey at Pocket ID.
3. /auth/callback exchanges the code (with the PKCE verifier) for tokens.
   Authlib validates the ID token: signature, issuer, audience, expiry, nonce.
4. The app maps the verified email to a local account (app/accounts.py) and
   issues its own token (app/security.py). Pocket ID's tokens are not kept.

Passkey sign-in is switched on by POCKETID_ISSUER, POCKETID_CLIENT_ID and
POCKETID_CLIENT_SECRET. Without them, password sign-in still works.
"""

from authlib.integrations.starlette_client import OAuth, StarletteOAuth2App

from app.settings import get_auth_settings

CLIENT_NAME = "pocketid"
SCOPES = "openid email profile"

_oauth = OAuth()


def get_client() -> StarletteOAuth2App | None:
    settings = get_auth_settings()
    if not settings.pocketid_enabled:
        return None
    client = _oauth.create_client(CLIENT_NAME)
    if client is None:
        client = _oauth.register(
            name=CLIENT_NAME,
            client_id=settings.pocketid_client_id,
            client_secret=settings.pocketid_client_secret,
            server_metadata_url=f"{settings.pocketid_issuer}/.well-known/openid-configuration",
            client_kwargs={"scope": SCOPES, "code_challenge_method": "S256"},
        )
    return client
