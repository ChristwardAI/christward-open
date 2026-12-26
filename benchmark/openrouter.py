"""A small OpenRouter client: normal calls, half-price batches and free lookups.

Set OPENROUTER_API_KEY, or let a proxy that holds the key add it to each request.
The key is never written anywhere.
"""

import json
import os
import time
import urllib.error
import urllib.request

URL = "https://openrouter.ai/api/v1"
ENDPOINT = "/v1/chat/completions"
FINAL = {"completed", "failed", "expired", "cancelled"}
RETRY_WAITS = (5, 20, 60)
DIRECT_TIMEOUT = 1800  # Seconds. A flex call can wait 15 minutes or more.


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def send(method: str, path: str, body: dict | None = None, timeout: int = 600) -> dict:
    # A proxy that holds the key replaces this placeholder.
    key = os.environ.get("OPENROUTER_API_KEY") or "added-by-proxy"
    request = urllib.request.Request(
        URL + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read()
    except urllib.error.HTTPError as error:
        text = error.read().decode(errors="replace")
        try:
            message = str(json.loads(text)["error"]["message"])
        except (ValueError, KeyError, TypeError):
            message = text
        raise ApiError(error.code, message[:500]) from None
    return json.loads(text) if text.strip() else {}


def send_patiently(
    method: str,
    path: str,
    body: dict | None = None,
    paid: bool = False,
    timeout: int = 600,
) -> dict:
    """Send, and try again when the service is busy or the connection drops.

    A paid call is only sent again if it was turned away, since any other failure
    may have been charged.
    """
    for wait in (*RETRY_WAITS, None):
        try:
            return send(method, path, body, timeout)
        except ApiError as error:
            busy = error.status == 429 or (error.status >= 500 and not paid)
            if wait is None or not busy:
                raise
        except (OSError, ValueError):
            if wait is None or paid:
                raise
        time.sleep(wait)
    raise AssertionError("unreachable")


def call(model: dict, body: dict) -> dict:
    """Make one direct call, pinned to one host and precision.

    A host such as "google-ai-studio/flex" pins its flex endpoint too: half price for the
    same model, but slower and sometimes full.
    """
    provider = {
        "only": [model["host"]],
        "allow_fallbacks": False,
        "quantizations": [model["precision"]],
        "data_collection": "deny",
        "require_parameters": True,
    }
    return send_patiently(
        "POST",
        "/chat/completions",
        body | {"provider": provider},
        paid=True,
        timeout=DIRECT_TIMEOUT,
    )


def submit(model: dict, requests: list[dict]) -> str:
    """Submit a batch once and return its id. Sending it twice could charge twice."""
    # OpenRouter requires `requests` to come last.
    batch = {
        "endpoint": ENDPOINT,
        "model": model["slug"],
        "provider": {"only": [model["host"]], "allow_fallbacks": False},
        "completion_window": "24h",
        "requests": requests,
    }
    return send("POST", "/batches", batch)["id"]


def fetch(batch_id: str) -> dict | None:
    """Return a finished batch, or None while it is still running."""
    batch = send_patiently("GET", f"/batches/{batch_id}")
    if batch["status"] not in FINAL:
        return None
    # A completed batch can be reported just before its results are ready.
    if batch["status"] == "completed" and batch.get("results") is None:
        return None
    return batch


def delete(batch_id: str) -> None:
    try:
        send_patiently("DELETE", f"/batches/{batch_id}")
    except ApiError as error:
        if error.status not in {404, 410}:  # Already gone.
            raise


def problems(models: list[dict], needs_schema: set[str]) -> list[str]:
    """Compare the settings with what OpenRouter offers now. This costs nothing."""
    listed = {entry["id"]: entry for entry in send_patiently("GET", "/models")["data"]}
    found = []
    for model in models:
        slug = model["slug"]
        name = f"{slug}:batch" if model["batch"] else slug
        if name not in listed:
            found.append(f"{name}: not offered by OpenRouter")
            continue
        entry = listed[name]
        if not model["batch"]:
            hosts = send_patiently("GET", f"/models/{slug}/endpoints")["data"][
                "endpoints"
            ]
            pinned = "/" in model["host"]
            hosts = [
                host
                for host in hosts
                if (host["tag"] if pinned else host["tag"].split("/")[0])
                == model["host"]
            ]
            offered = sorted({str(host["quantization"]) for host in hosts})
            hosts = [
                host for host in hosts if host["quantization"] == model["precision"]
            ]
            if not hosts:
                found.append(
                    f"{slug}: set 'precision' to what {model['host']} states: {offered}"
                )
                continue
            entry = hosts[0]
        price = [
            float(entry["pricing"][part]) * 1e6 for part in ("prompt", "completion")
        ]
        if any(
            now > set_ * 1.001 for now, set_ in zip(price, model["price"], strict=True)
        ):
            found.append(
                f"{name}: costs {price} per million tokens, not {model['price']}"
            )
        if (
            slug in needs_schema
            and "structured_outputs" not in entry["supported_parameters"]
        ):
            found.append(f"{name}: does not support structured outputs")
    return found
