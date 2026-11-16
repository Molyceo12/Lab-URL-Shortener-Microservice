"""Success messages of every view; the short URL ones are keyed by viewset action."""

SHORT_URL_MESSAGES = {
    "list": "Short URLs loaded.",
    "create": "Short URL created.",
    "retrieve": "Short URL loaded.",
    "update": "Short URL updated.",
    "partial_update": "Short URL updated.",
}

LOGIN_MESSAGES = {"POST": "Logged in."}

REFRESH_MESSAGES = {"POST": "Token refreshed."}

REGISTER_MESSAGES = {"POST": "Account created."}

UPGRADE_MESSAGES = {"POST": "Upgraded to Premium."}

ANALYTICS_MESSAGES = {"GET": "Analytics loaded."}
