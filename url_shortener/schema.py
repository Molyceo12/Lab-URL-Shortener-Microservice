"""Swagger: show the ``message`` the renderer adds to every success body."""

from typing import Any

MESSAGE = {"type": "string", "example": "Short URL created."}


def add_success_message(result: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    """Every 2xx JSON body becomes ``{"message": ..., **body}`` in the docs."""
    for path in result.get("paths", {}).values():
        for operation in path.values():
            for code, response in operation.get("responses", {}).items():
                media = response.get("content", {}).get("application/json")
                if media and str(code).startswith("2") and "schema" in media:
                    media["schema"] = {
                        "allOf": [
                            {"type": "object", "properties": {"message": MESSAGE}},
                            media["schema"],
                        ]
                    }
    return result
