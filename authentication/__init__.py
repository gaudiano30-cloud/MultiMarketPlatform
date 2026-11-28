"""Optional sign-in and OTP layer for the Dash app built in main.py."""

from config import HTTPS_ENABLED


def protect_dash(app):
    """Attach sign-in, OTP and session checks to an existing Dash app.

    Call it after Dash(...) and before serving requests. The imports are
    local so that importing the package does not pull in Flask.
    """
    from flask import Response, redirect, request, session

    from .settings import DB_PATH, load_secret_key, secret_cipher
    from .auth_service import AuthService
    from .storage import IdentityStore
    from .views import auth_bp

    flask_server = app.server
    if "mfe_auth_service" in flask_server.extensions:
        return app  # already attached

    key = load_secret_key()
    store = IdentityStore(DB_PATH)
    security = AuthService(store, secret_cipher(key), key)

    flask_server.secret_key = key
    flask_server.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=HTTPS_ENABLED,
        SESSION_COOKIE_NAME="mfe_session",
        MAX_CONTENT_LENGTH=32 * 1024,
    )
    flask_server.extensions["mfe_auth_service"] = security
    flask_server.register_blueprint(auth_bp)

    @flask_server.before_request
    def require_2fa_for_dashboard():
        # Sono pubbliche solo le pagine e le risorse di autenticazione.
        if request.path == "/auth":
            return redirect("/auth/")
        if request.path.startswith("/auth/"):
            return None

        # Dash routes need a session, created only after the OTP.
        if security.current_user(session.get("auth_token")) is not None:
            return None
        if request.path == "/" and request.method in ("GET", "HEAD"):
            return redirect("/auth/")
        return Response(
            "Access denied: complete username/password and OTP verification.", status=401)

    @flask_server.after_request
    def secure_headers(response):
        response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    return app
