"""Optional, operator-configured, OpenAI-compatible Host for a local install."""

import json
import os
import threading
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from .cards import Invalid, check, parse

FEE = 3


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Invalid("modelError")


class Host:
    def __init__(self):
        self.url = os.environ.get("ORDIVA_HOST_URL", "")
        self.model = os.environ.get("ORDIVA_HOST_MODEL", "")
        self.key = os.environ.get("ORDIVA_HOST_KEY", "")
        self.limit = max(0, min(int(os.environ.get("ORDIVA_HOST_QUOTA", "0")), 100000))
        self.lock = threading.Lock()
        parts = urlsplit(self.url)
        self.enabled = bool(
            self.limit
            and self.model
            and parts.hostname
            and not parts.username
            and not parts.password
            and not parts.query
            and not parts.fragment
            and (
                parts.scheme == "https"
                or parts.scheme == "http"
                and parts.hostname in ("localhost", "127.0.0.1", "::1")
            )
        )

    def info(self, spent):
        return {
            "enabled": self.enabled,
            "tokens": max(0, self.limit - spent) if self.enabled else 0,
            "fee": FEE,
        }

    def generate(self, prompt, target):
        check(self.enabled, "noHost")
        check(isinstance(prompt, str) and 1 <= len(prompt) <= 6000)
        body = json.dumps(
            {
                "model": self.model,
                "stream": False,
                "max_tokens": 480,
                "messages": [
                    {
                        "role": "system",
                        "content": "Return only a single valid Ordiva decision card as JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
            }
        ).encode()
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        req = urllib.request.Request(self.url, data=body, headers=headers)
        try:
            with urllib.request.build_opener(NoRedirect).open(req, timeout=45) as res:
                reply = json.loads(res.read(65537))
            candidate = parse(reply["choices"][0]["message"]["content"])
        except Invalid:
            raise
        except (OSError, KeyError, ValueError, IndexError, TypeError) as exc:
            raise Invalid("modelError") from exc
        check(candidate["target"] == target, "wrongKind")
        return candidate
