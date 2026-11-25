"""Names and scopes of the HttpOnly token cookies."""

REFRESH_COOKIE = {"key": "refresh", "path": "/api/v1/auth/", "samesite": "Strict"}
# Sent with every request (Swagger too); Strict keeps other sites from using it.
ACCESS_COOKIE = {"key": "access", "path": "/", "samesite": "Strict"}
