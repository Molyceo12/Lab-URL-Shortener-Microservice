"""Messages of the shortener views; short URL ones by viewset action."""

ALIAS_TAKEN = "This alias is already taken. Please choose another one."

SHORT_URL_MESSAGES = {
    "list": "Short URLs loaded.",
    "create": "Short URL created.",
    "retrieve": "Short URL loaded.",
    "update": "Short URL updated.",
    "partial_update": "Short URL updated.",
    "resubmitted": "You already had this URL; its details were updated.",
}

ANALYTICS_MESSAGES = {"GET": "Analytics loaded."}
