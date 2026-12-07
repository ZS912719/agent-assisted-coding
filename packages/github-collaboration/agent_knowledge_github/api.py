"""Process-free GitHub REST API transport and input validation."""

import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_SECRET_RE = re.compile(
    r"(gh[pousr]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{16,}|sk-[A-Za-z0-9_-]{16,}|Bearer\s+[A-Za-z0-9._~+/-]{8,})",
    re.I,
)
_LOCAL_PATH_RE = re.compile(r"(?:[A-Za-z]:[/\\]|^/|\\\\|/Users/|/home/|\\Users\\)")

PERMISSION_GUIDANCE = (
    "Minimum GitHub permissions: Contents (Read), Issues (Read), Pull requests (Read); "
    "add Issues (Write) only when --allow-writes is enabled."
)


class GitHubError(ValueError):
    """A GitHub collaboration operation failed, or its remote write outcome is uncertain."""

    def __init__(self, message, code="github_error", status_code=None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def utf8_stdio():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def repository_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value):
        raise ValueError("Repository must be owner/name")
    if any(part in {".", ".."} for part in value.split("/")):
        raise ValueError("Invalid repository")
    return value


def issue_number(value):
    if type(value) is not int or value < 1:
        raise ValueError("Issue number must be a positive integer")
    return value


def text_field(value, name, maximum=4000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or "\x00" in value:
        raise ValueError(f"Invalid {name}")
    return value


def reject_secrets_and_paths(value, name):
    if _SECRET_RE.search(value):
        raise ValueError(f"{name} must not embed credentials or tokens")
    if _LOCAL_PATH_RE.search(value):
        raise ValueError(f"{name} must not embed machine-specific filesystem paths")
    return value


def sanitize_error_text(text, token=""):
    cleaned = str(text)
    if token and len(token) >= 4:
        cleaned = cleaned.replace(token, "[REDACTED]")
    cleaned = _SECRET_RE.sub("[REDACTED]", cleaned)
    return cleaned


class GitHubAPI:
    """Standard-library HTTPS client for GitHub REST API v2022-11-28."""

    def __init__(self, token=None, opener=None):
        self.token = (
            token
            if token is not None
            else (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", ""))
        )
        self._opener = opener

    def _open(self, request, timeout=30):
        opener = self._opener or urlopen
        return opener(request, timeout=timeout)

    def request(self, method, path, data=None, accept="application/vnd.github+json"):
        if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
            raise ValueError("Expected a GitHub API path")
        headers = {
            "Accept": accept,
            "User-Agent": "agent-knowledge-github/0.2.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        body = None if data is None else json.dumps(data).encode("utf-8")
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request("https://api.github.com" + path, data=body, headers=headers, method=method)
        try:
            with self._open(request, timeout=30) as response:
                raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise GitHubError("GitHub response exceeds limit", code="response_limit")
            return json.loads(raw) if raw else None
        except HTTPError as error:
            status = getattr(error, "code", None)
            resp_headers = getattr(error, "headers", None) or {}
            remaining = str(resp_headers.get("X-RateLimit-Remaining", "")).strip()
            retry_after = resp_headers.get("Retry-After")
            if status == 401:
                raise GitHubError(
                    f"GitHub HTTP 401 authentication failed. {PERMISSION_GUIDANCE}",
                    code="auth_or_permission_denied",
                    status_code=401,
                ) from None
            if status == 429 or (status == 403 and (remaining == "0" or retry_after is not None)):
                raise GitHubError(
                    f"GitHub HTTP {status} rate limit exceeded; retry later",
                    code="rate_limited",
                    status_code=status,
                ) from None
            if status == 403:
                raise GitHubError(
                    f"GitHub HTTP 403 permission denied. {PERMISSION_GUIDANCE}",
                    code="auth_or_permission_denied",
                    status_code=403,
                ) from None
            if status == 404:
                raise GitHubError(
                    "GitHub HTTP 404 resource or branch not found",
                    code="not_found",
                    status_code=404,
                ) from None
            if status is not None and status >= 500:
                if method != "GET":
                    raise GitHubError(
                        f"GitHub HTTP {status}; write outcome uncertain, inspect remote state before retrying",
                        code="uncertain_write",
                        status_code=status,
                    ) from None
                raise GitHubError(
                    f"GitHub HTTP {status}; service unavailable",
                    code="unavailable_offline",
                    status_code=status,
                ) from None
            raise GitHubError(
                f"GitHub HTTP {status}; inspect access, rate limits and remote state",
                code="http_error",
                status_code=status,
            ) from None
        except (URLError, TimeoutError, OSError, json.JSONDecodeError):
            if method != "GET":
                raise GitHubError(
                    "GitHub request failed; write outcome uncertain, inspect remote state before retrying",
                    code="uncertain_write",
                ) from None
            raise GitHubError(
                "GitHub request failed; remote service unavailable",
                code="unavailable_offline",
            ) from None

    def pages(self, path, query=None):
        full_path = path
        if query:
            separator = "&" if "?" in path else "?"
            full_path = f"{path}{separator}{urlencode(query)}"
        result = []
        page = 1
        while True:
            separator = "&" if "?" in full_path else "?"
            items = self.request("GET", f"{full_path}{separator}per_page=100&page={page}")
            if not isinstance(items, list):
                raise GitHubError("Expected a paginated GitHub list", code="http_error")
            result.extend(items)
            if len(items) < 100:
                return result
            page += 1
