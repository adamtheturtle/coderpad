"""Exercise the review endpoints against synthetic HTTP responses."""

import json

import httpx
import pytest
import respx

from coderpad import AsyncCoderPad, CoderPad, CoderPadError, review
from coderpad.review import Automation, ExternalQuestion

CAMPAIGN_ID = 9
INTERVIEW = "https://app.coderpad.io/api"
SCREEN = "https://screen.coderpad.io/assessment/api/v1.1"
QUESTION = "9afcff11-df30-4f75-95c9-d0679dddb2b3"


def test_review() -> None:
    """Exercise pending and complete reads, writes and permission
    errors.
    """
    with (
        respx.mock() as router,
        CoderPad(api_key="test", screen_api_key="other") as client,
    ):
        artifacts = router.get(url=INTERVIEW + "/pads/demo/artifacts")
        _ = artifacts.mock(
            side_effect=[
                httpx.Response(status_code=202),
                httpx.Response(
                    status_code=200,
                    json={
                        "version": 1,
                        "pad": "demo",
                        "generated_at": "today",
                        "artifacts": [],
                    },
                ),
            ]
        )
        assert client.pads.artifacts(pad_id="demo") is None
        index = client.pads.artifacts(pad_id="demo")
        assert index is not None
        assert index.pad == "demo"
        file = router.get(
            url=INTERVIEW + "/pad_environments/1/file",
            params={"file_id": "a/b"},
        )
        _ = file.mock(
            side_effect=[
                httpx.Response(status_code=202),
                httpx.Response(status_code=200, text=""),
                httpx.Response(status_code=410, json={"message": "gone"}),
            ]
        )
        assert (
            client.pads.get_environment_file(environment_id=1, file_id="a/b")
            is None
        )
        assert (
            client.pads.get_environment_file(environment_id=1, file_id="a/b")
            == ""
        )
        with pytest.raises(expected_exception=CoderPadError):
            _ = client.pads.get_environment_file(
                environment_id=1, file_id="a/b"
            )
        add = router.post(url=INTERVIEW + "/pads/demo/add_question")
        _ = add.mock(
            side_effect=[
                httpx.Response(status_code=204),
                httpx.Response(status_code=404, json={"message": "missing"}),
            ]
        )
        question = ExternalQuestion(
            question_id="example", language="python", contents=""
        )
        client.pads.add_external_question(pad_id="demo", question=question)
        assert json.loads(s=add.calls.last.request.content)["contents"] == ""
        with pytest.raises(expected_exception=CoderPadError):
            client.pads.add_external_question(pad_id="demo", question=question)
        _ = router.get(url=INTERVIEW + "/organization/pad_feedbacks").respond(
            status_code=200, json={"total": 0, "pad_feedbacks": []}
        )
        _ = client.organization.feedback()
        feedback = client.organization.feedback(sort="created_at,desc")
        assert feedback.total == 0
        _ = router.get(url=INTERVIEW + "/content_items").respond(
            status_code=200,
            json={
                "total": 0,
                "library": "org",
                "items": [],
                "next_page": "?cursor=a%2Bb",
            },
        )
        _ = client.organization.content_items()
        page = client.organization.content_items(
            cursor="x", per_page=2, updated_since="2026-01-01"
        )
        assert page.next_cursor == "a+b"
        assert page.model_copy(update={"next_page": None}).next_cursor is None
        _ = router.get(url=INTERVIEW + "/content_items/vocabulary").respond(
            status_code=200,
            json={
                "languages": ["python"],
                "tags": [],
                "modalities": [],
                "project_templates": [],
                "links": {},
                "difficulties": [],
            },
        )
        vocab = client.organization.vocabulary()
        assert vocab.languages == ["python"]
        campaign = SCREEN + "/campaigns/9"
        _ = router.get(url=campaign + "/insights").respond(
            status_code=200, json={"id": 9}
        )
        insights = client.screen.campaigns.insights(campaign_id=9)
        assert insights.id == CAMPAIGN_ID
        _ = router.get(url=campaign + "/automation").respond(
            status_code=200, json={"enabled": True, "rules": []}
        )
        automation = client.screen.campaigns.automation(campaign_id=9)
        assert automation.enabled
        put = router.put(url=campaign + "/automation").respond(
            status_code=200, json={"enabled": False}
        )
        saved = client.screen.campaigns.set_automation(
            campaign_id=9, automation=Automation(enabled=False)
        )
        assert not saved.enabled
        assert json.loads(s=put.calls.last.request.content) == {
            "enabled": False
        }
        events = router.get(
            url=SCREEN + "/tests/2/questions/" + QUESTION + "/playback-events",
            params={"include_verbose_events": "true"},
        )
        _ = events.mock(
            side_effect=[
                httpx.Response(
                    status_code=200,
                    json={"events": [{"type": "NEW", "data": {"x": 1}}]},
                ),
                httpx.Response(
                    status_code=409, json={"message": "unavailable"}
                ),
            ]
        )
        result = client.screen.tests.playback_events(
            test_id=2, question_id=QUESTION, include_verbose_events=True
        )
        assert result.events[0].data == {"x": 1}
        with pytest.raises(expected_exception=CoderPadError):
            _ = client.screen.tests.playback_events(
                test_id=2, question_id=QUESTION, include_verbose_events=True
            )


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_async_review() -> None:
    """Exercise pending and complete reads, writes and permission
    errors.
    """
    async with (
        respx.mock() as router,
        AsyncCoderPad(api_key="test", screen_api_key="other") as client,
    ):
        artifacts = router.get(url=INTERVIEW + "/pads/demo/artifacts")
        _ = artifacts.mock(
            side_effect=[
                httpx.Response(status_code=202),
                httpx.Response(
                    status_code=200,
                    json={
                        "version": 1,
                        "pad": "demo",
                        "generated_at": "today",
                        "artifacts": [],
                    },
                ),
            ]
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        assert await client.pads.artifacts(pad_id="demo") is None
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        index = await client.pads.artifacts(pad_id="demo")
        assert index is not None
        assert index.pad == "demo"
        file = router.get(
            url=INTERVIEW + "/pad_environments/1/file",
            params={"file_id": "a/b"},
        )
        _ = file.mock(
            side_effect=[
                httpx.Response(status_code=202),
                httpx.Response(status_code=200, text=""),
                httpx.Response(status_code=410, json={"message": "gone"}),
            ]
        )
        assert (
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            await client.pads.get_environment_file(
                environment_id=1, file_id="a/b"
            )
            is None
        )
        assert (
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            await client.pads.get_environment_file(
                environment_id=1, file_id="a/b"
            )
            == ""
        )
        with pytest.raises(expected_exception=CoderPadError):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            await client.pads.get_environment_file(
                environment_id=1, file_id="a/b"
            )
        add = router.post(url=INTERVIEW + "/pads/demo/add_question")
        _ = add.mock(
            side_effect=[
                httpx.Response(status_code=204),
                httpx.Response(status_code=404, json={"message": "missing"}),
            ]
        )
        question = ExternalQuestion(
            question_id="example", language="python", contents=""
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await client.pads.add_external_question(
            pad_id="demo", question=question
        )
        assert json.loads(s=add.calls.last.request.content)["contents"] == ""
        with pytest.raises(expected_exception=CoderPadError):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            await client.pads.add_external_question(
                pad_id="demo", question=question
            )
        _ = router.get(url=INTERVIEW + "/organization/pad_feedbacks").respond(
            status_code=200, json={"total": 0, "pad_feedbacks": []}
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await client.organization.feedback()
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        feedback = await client.organization.feedback(sort="created_at,desc")
        assert feedback.total == 0
        _ = router.get(url=INTERVIEW + "/content_items").respond(
            status_code=200,
            json={
                "total": 0,
                "library": "org",
                "items": [],
                "next_page": "?cursor=a%2Bb",
            },
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await client.organization.content_items()
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        page = await client.organization.content_items(
            cursor="x", per_page=2, updated_since="2026-01-01"
        )
        assert page.next_cursor == "a+b"
        assert page.model_copy(update={"next_page": None}).next_cursor is None
        _ = router.get(url=INTERVIEW + "/content_items/vocabulary").respond(
            status_code=200,
            json={
                "languages": ["python"],
                "tags": [],
                "modalities": [],
                "project_templates": [],
                "links": {},
                "difficulties": [],
            },
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        vocab = await client.organization.vocabulary()
        assert vocab.languages == ["python"]
        campaign = SCREEN + "/campaigns/9"
        _ = router.get(url=campaign + "/insights").respond(
            status_code=200, json={"id": 9}
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        insights = await client.screen.campaigns.insights(campaign_id=9)
        assert insights.id == CAMPAIGN_ID
        _ = router.get(url=campaign + "/automation").respond(
            status_code=200, json={"enabled": True, "rules": []}
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        automation = await client.screen.campaigns.automation(campaign_id=9)
        assert automation.enabled
        put = router.put(url=campaign + "/automation").respond(
            status_code=200, json={"enabled": False}
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        saved = await client.screen.campaigns.set_automation(
            campaign_id=9, automation=Automation(enabled=False)
        )
        assert not saved.enabled
        assert json.loads(s=put.calls.last.request.content) == {
            "enabled": False
        }
        events = router.get(
            url=SCREEN + "/tests/2/questions/" + QUESTION + "/playback-events",
            params={"include_verbose_events": "true"},
        )
        _ = events.mock(
            side_effect=[
                httpx.Response(
                    status_code=200,
                    json={"events": [{"type": "NEW", "data": {"x": 1}}]},
                ),
                httpx.Response(
                    status_code=409, json={"message": "unavailable"}
                ),
            ]
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        result = await client.screen.tests.playback_events(
            test_id=2, question_id=QUESTION, include_verbose_events=True
        )
        assert result.events[0].data == {"x": 1}
        with pytest.raises(expected_exception=CoderPadError):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            await client.screen.tests.playback_events(
                test_id=2, question_id=QUESTION, include_verbose_events=True
            )


def test_review_fields() -> None:
    """Preserve private metadata, rule payloads and missing statistics."""
    question = ExternalQuestion(
        question_id="external",
        language="react",
        project_template_version="demo",
    )
    assert question.project_template_version == "demo"
    index = review.ArtifactIndex(
        pad="demo",
        generated_at="now",
        version=1,
        artifacts=[
            review.Artifact(
                name="events",
                kind="events",
                signed_url="https://example.com/private",
                sha256="digest",
            )
        ],
    )
    assert index.generated_at == "now"
    assert index.artifacts[0].sha256 == "digest"
    assert index.artifacts[0].signed_url == "https://example.com/private"
    assert "private" not in repr(index)
    item = review.ContentItem(
        external_id="q",
        title="Example",
        status="draft",
        visibility="team",
        seen_at="now",
        has_private_content=True,
        tags=[],
    )
    assert item.external_id == "q"
    assert item.visibility == "team"
    assert item.seen_at == "now"
    assert item.difficulty_level is None
    assert item.has_private_content
    terms = review.Vocabulary(
        languages=[],
        tags=[],
        project_templates=[],
        difficulties=[],
        modalities=[],
        links={},
    )
    assert terms.project_templates == []
    assert terms.difficulties == []
    assert terms.modalities == []
    assert terms.links == {}
    page = review.FeedbackPage(
        pad_feedbacks=[
            review.Feedback(id=1, category="connection", created_at="now")
        ],
        total=1,
    )
    assert page.pad_feedbacks[0].category == "connection"
    rule = review.Rule(
        actions=[review.Action(type="ADD_TAGS", tags=["example"])],
        conditions=[
            review.Condition(type="POINT_SCORE", operator="GTE", value=1)
        ],
    )
    assert rule.conditions is not None
    assert rule.conditions[0].operator == "GTE"
    assert rule.actions is not None
    assert Automation(enabled=True, rules=[rule]).rules == [rule]
    metrics = review.CampaignInsights()
    assert metrics.invitations is None
    assert metrics.candidates is None
    assert metrics.scores is None
    assert metrics.candidate_feedback_ratings is None
    assert review.PlaybackEvent(type="NEW").relative_time_ms is None
