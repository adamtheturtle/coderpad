"""Fixtures for CoderPad API tests."""

import json as json_module
from collections.abc import Callable, Generator
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
import respx
from pyprojroot import find_root, has_file

from coderpad.async_client import AsyncCoderPad
from coderpad.client import CoderPad
from coderpad.transports import TransportResponse
from tests.openapi_mock import (
    JSONMapping,
    add_openapi_to_respx,
    parse_json_mapping,
)

if TYPE_CHECKING:
    from coderpad.json_types import JsonValue

_BASE_URL = "https://app.coderpad.io"
_LIVE_VARIANT_ORGANIZATION_ID = 42
_AI_ASSIST_CUSTOM_SYSTEM_PROMPT = "Only provide hints."


@pytest.fixture(name="coderpad_api_keys_in_env")
def fixture_coderpad_api_keys_in_env(
    *, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Set both API keys for one test of process-environment configuration."""
    # The process environment is the input to from_env().
    monkeypatch.setenv(  # noqa: PATCH001
        name="CODERPAD_API_KEY", value="env-interview"
    )
    monkeypatch.setenv(  # noqa: PATCH001
        name="CODERPAD_SCREEN_API_KEY", value="env-screen"
    )


@pytest.fixture(name="missing_coderpad_api_key")
def fixture_missing_coderpad_api_key(
    *, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Remove the required API key for one test."""
    # The process environment is the input to from_env().
    monkeypatch.delenv(  # noqa: PATCH001
        name="CODERPAD_API_KEY", raising=False
    )


@pytest.fixture(name="live_variant_organization_id")
def fixture_live_variant_organization_id() -> int:
    """Organization id used by synthetic live-variant fixtures."""
    return _LIVE_VARIANT_ORGANIZATION_ID


@pytest.fixture(name="live_variant_response")
def fixture_live_variant_response() -> Callable[
    ...,
    TransportResponse,
]:
    """Return synthetic examples of empirically observed API variants."""

    def live_variant_response(*, method: str, url: str) -> TransportResponse:
        """Build a synthetic live-variant response for ``url``."""
        if url.endswith("/api/pad_environments/binary"):
            payload: dict[str, object] = {
                "status": "OK",
                "id": 1,
                "pad_id": 2,
                "question_id": None,
                "example_question_id": None,
                "language": "python",
                "file_contents": [
                    {
                        "path": "image.png",
                        "contents": None,
                        "history": "https://example.com/history.json",
                        "binary": True,
                    },
                ],
                "created_at": "2026-07-16T00:00:00Z",
                "updated_at": "2026-07-16T00:00:00Z",
            }
        elif url.endswith("/api/organization"):
            payload = {
                "status": "OK",
                "id": _LIVE_VARIANT_ORGANIZATION_ID,
                "organization_name": "Example Organization",
                "user_count": 0,
                "users": [],
                "organization_default_language": "python",
                "single_sign_on_supported": False,
                "teams": [],
                "child_organizations": [],
            }
        elif url.endswith("/api/questions/custom") or (
            method == "POST" and url.endswith("/api/questions/")
        ):
            payload = _question_payload()
        elif method == "GET" and url.endswith("/api/questions/"):
            payload = {
                "status": "OK",
                "questions": [_question_payload()],
                "next_page": None,
                "total": 1,
            }
        else:
            msg = f"Unexpected test URL: {url}"
            raise AssertionError(msg)
        return TransportResponse(
            status_code=HTTPStatus.OK,
            headers={},
            content=json_module.dumps(obj=payload).encode(),
        )

    return live_variant_response


def _question_payload() -> dict[str, object]:
    """Return a question with an empirically observed AI Assist prompt."""
    return {
        "id": 42,
        "title": "FizzBuzz",
        "owner_email": "owner@example.com",
        "language": "python",
        "description": "Write FizzBuzz",
        "candidate_instructions": [],
        "contents": "def fizzbuzz(): ...",
        "shared": False,
        "used": 3,
        "take_home": False,
        "test_cases_enabled": False,
        "solution": None,
        "pad_type": "standard",
        "is_draft": False,
        "author_name": "Author",
        "organization_name": "Org",
        "custom_files": [],
        "created_at": "2026-07-16T00:00:00Z",
        "updated_at": "2026-07-16T00:00:00Z",
        "ai_assist_custom_system_prompt": _AI_ASSIST_CUSTOM_SYSTEM_PROMPT,
    }


@pytest.fixture(name="openapi_spec")
def fixture_openapi_spec() -> JSONMapping:
    """Load the pinned shared OpenAPI spec without network access."""
    openapi_spec_path = (
        find_root(
            criterion=has_file(file="pyproject.toml"),
            start=Path(__file__).resolve(),
        )
        / "spec"
        / "openapi.json"
    )
    spec_text = openapi_spec_path.read_text(encoding="utf-8")
    return parse_json_mapping(text=spec_text)


@pytest.fixture(name="mock_coderpad_api")
def fixture_mock_coderpad_api(
    *,
    openapi_spec: JSONMapping,
) -> Generator[respx.MockRouter]:
    """Provide a respx mock router backed by the OpenAPI spec."""
    with respx.mock(
        base_url=_BASE_URL,
        assert_all_called=False,
    ) as mock_router:
        add_openapi_to_respx(
            mock_obj=mock_router,
            spec=openapi_spec,
            base_url=_BASE_URL,
        )
        yield mock_router


@pytest.fixture(name="coderpad_client")
def fixture_coderpad_client(
    *,
    mock_coderpad_api: respx.MockRouter,
) -> CoderPad:
    """Provide a CoderPad client configured against the mock API."""
    # We reference mock_coderpad_api to ensure the mock
    # is active.
    del mock_coderpad_api
    return CoderPad(
        api_key="test-key",
        base_url=_BASE_URL,
    )


@pytest.fixture(name="async_coderpad_client")
def fixture_async_coderpad_client(
    *,
    mock_coderpad_api: respx.MockRouter,
) -> AsyncCoderPad:
    """Provide an async CoderPad client against the mock API."""
    del mock_coderpad_api
    return AsyncCoderPad(
        api_key="test-key",
        base_url=_BASE_URL,
    )


_TEST: JSONMapping = {
    "id": 11,
    "status": "completed",
    "campaign_id": 7,
    "candidate_name": "Ada",
    "candidate_email": "ada@example.com",
    "tags": ["python"],
    "send_time": 1000,
    "questions": [{"id": 3, "last_activity_time": 1100}],
    "report": {
        "score": 90,
        "technologies": {
            "Python": {
                "score": 95,
                "skills": {
                    "Language": {
                        "points": 9,
                        "score": 90,
                        "total_points": 10,
                    },
                },
            },
        },
        "community_stats": [1, 2, 3],
    },
}


class ScreenTransportStub:
    """Record requests and return representative Screen responses."""

    def __init__(self, *, error: bool, non_object_response: bool) -> None:
        """Create a recording transport."""
        self.calls: list[dict[str, object]] = []
        self.error: bool = error
        self.non_object_response: bool = non_object_response

    def __call__(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        params: dict[str, str | int] | None,
        data: dict[str, str] | None,
        files: dict[str, tuple[str, bytes, str]] | None,
        json: object | None,
    ) -> TransportResponse:
        """Return a response selected by the request path."""
        del data, files
        self.calls.append(
            {
                "method": method,
                "url": url,
                "headers": headers,
                "params": params if params is not None else {},
                "json": json,
            },
        )
        if self.error:
            return _response(
                {"code": "Unauthorized", "message": "Invalid API key"},
                status=HTTPStatus.UNAUTHORIZED,
            )
        if self.non_object_response:
            return _response([], status=HTTPStatus.OK)
        if url.endswith("/tests"):
            assert params is not None
            start = int(params.get("start", 0))
            first_page = start == 0
            test = (
                _TEST
                if first_page
                else {**_TEST, "id": 12, "candidate_name": "Grace"}
            )
            return _response(
                {
                    "tests": [test],
                    "pagination": {
                        "start": 0 if first_page else 1,
                        "limit": 1,
                        "total": 2,
                        "has_more_items": first_page,
                        "next_start": 1 if first_page else None,
                    },
                },
                status=HTTPStatus.OK,
            )
        if url.endswith("/tests/11/report"):
            return TransportResponse(
                status_code=HTTPStatus.OK,
                headers={"content-type": "application/pdf"},
                content=b"%PDF report",
            )
        payloads: dict[str, JsonValue] = {
            "/assessment/api/v1.1/campaigns": [
                {"id": 7, "name": "Backend", "languages": ["python"]},
            ],
            "/assessment/api/v1.1/campaigns/7/actions/send": {
                "id": 11,
                "test_url": "https://test.example",
            },
            "/assessment/api/v1.1/tests/99": {
                **_TEST,
                "id": 99,
                "report": None,
            },
            "/assessment/api/v1.1/tests/11": _TEST,
        }
        if method == "GET":
            payloads["/assessment/api/v1.1/webhook"] = {
                "url": "https://example.com/hook",
            }
        path = urlsplit(url=url).path
        if path in payloads:
            return _response(payloads[path], status=HTTPStatus.OK)
        return TransportResponse(
            status_code=HTTPStatus.NO_CONTENT,
            headers={},
            content=b"",
        )


def _response(
    value: object,
    /,
    *,
    status: HTTPStatus,
) -> TransportResponse:
    """Create a JSON transport response."""
    return TransportResponse(
        status_code=status,
        headers={"content-type": "application/json"},
        content=json_module.dumps(obj=value).encode(),
    )


@pytest.fixture(name="screen_transport_stub")
def fixture_screen_transport_stub() -> ScreenTransportStub:
    """Provide a Screen transport stub that records requests."""
    return ScreenTransportStub(error=False, non_object_response=False)
