"""HTTP contracts for draft and cursor filters."""

import pytest
import respx

from coderpad import AsyncCoderPad, CoderPad
from coderpad._question_content import question_setting_fields
from coderpad.screen_question_types import ScreenQuestionFilters

INTERVIEW = "https://app.coderpad.io/api"
SCREEN = "https://screen.coderpad.io/assessment/api/v1.1"


def test_draft_write() -> None:
    """False explicitly publishes a draft."""
    fields = question_setting_fields(
        shared=None, custom_database_id=None, is_draft=False
    )
    assert fields == {"question[is_draft]": "false"}


def test_filters() -> None:
    """Preserve explicit false filters and opaque cursors."""
    with (
        respx.mock() as router,
        CoderPad(api_key="demo", screen_api_key="screen") as client,
    ):
        _ = router.get(
            url=INTERVIEW + "/languages", params={"type": "project_template"}
        ).respond(status_code=200, json={})
        _ = client.languages.list(environment_type="project_template")
        _ = router.get(
            url=INTERVIEW + "/questions/", params={"is_draft": "true"}
        ).respond(status_code=200, json={"total": 0, "questions": []})
        _ = client.questions.list(is_draft=True)
        route = router.get(url=SCREEN + "/campaigns").respond(
            status_code=200,
            json={
                "campaigns": [],
                "pagination": {
                    "limit": 10,
                    "has_more_items": True,
                    "total": 15,
                    "next_cursor": "cursor+2",
                },
            },
        )
        page = client.screen.campaigns.page(
            limit=10, archived=False, team_id="demo"
        )
        assert route.calls.last.request.url.params["archived"] == "false"
        assert page.pagination.next_cursor == "cursor+2"
        _ = client.screen.campaigns.page(cursor=page.pagination.next_cursor)
        assert route.calls.last.request.url.params["cursor"] == "cursor+2"
        _ = router.get(
            url=SCREEN + "/questions",
            params={"cursor": "cursor+2", "team_id": "demo"},
        ).respond(
            status_code=200,
            json={
                "questions": [],
                "pagination": {
                    "next_cursor": "end",
                    "next_page": "?cursor=end",
                },
            },
        )
        questions = client.screen.questions.list(
            filters=ScreenQuestionFilters(cursor="cursor+2", team_id="demo")
        )
        assert questions.pagination is not None
        assert questions.pagination.next_page == "?cursor=end"


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_async_filters() -> None:
    """Preserve explicit false filters and opaque cursors."""
    async with (
        respx.mock() as router,
        AsyncCoderPad(api_key="demo", screen_api_key="screen") as client,
    ):
        _ = router.get(
            url=INTERVIEW + "/languages", params={"type": "project_template"}
        ).respond(status_code=200, json={})
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await client.languages.list(environment_type="project_template")
        _ = router.get(
            url=INTERVIEW + "/questions/", params={"is_draft": "true"}
        ).respond(status_code=200, json={"total": 0, "questions": []})
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await client.questions.list(is_draft=True)
        route = router.get(url=SCREEN + "/campaigns").respond(
            status_code=200,
            json={
                "campaigns": [],
                "pagination": {
                    "limit": 10,
                    "has_more_items": True,
                    "total": 15,
                    "next_cursor": "cursor+2",
                },
            },
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        page = await client.screen.campaigns.page(
            limit=10, archived=False, team_id="demo"
        )
        assert route.calls.last.request.url.params["archived"] == "false"
        assert page.pagination.next_cursor == "cursor+2"
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await client.screen.campaigns.page(
            cursor=page.pagination.next_cursor
        )
        assert route.calls.last.request.url.params["cursor"] == "cursor+2"
        _ = router.get(
            url=SCREEN + "/questions",
            params={"cursor": "cursor+2", "team_id": "demo"},
        ).respond(
            status_code=200,
            json={
                "questions": [],
                "pagination": {
                    "next_cursor": "end",
                    "next_page": "?cursor=end",
                },
            },
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        questions = await client.screen.questions.list(
            filters=ScreenQuestionFilters(cursor="cursor+2", team_id="demo")
        )
        assert questions.pagination is not None
        assert questions.pagination.next_page == "?cursor=end"
