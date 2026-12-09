"""Question variant JSON contract tests."""

import json

import pytest
import respx

from coderpad import Language, QuestionVariantFileContent
from coderpad.async_client import AsyncCoderPad
from coderpad.exceptions import NotFoundError
from coderpad.json_types import JsonValue
from coderpad.transports import TransportResponse

_BASE = "https://app.coderpad.io/api/questions/42/variants"
_VARIANT: dict[str, JsonValue] = {
    "id": 7,
    "question_id": 42,
    "language": "ruby",
    "project_template_id": None,
    "project_template_slug": None,
    "display": "Ruby",
    "contents": "puts 1",
    "file_contents": None,
    "solution": "puts 2",
    "created_at": "2026-09-30T10:00:00Z",
    "updated_at": "2026-09-30T10:00:00Z",
}


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_variant_crud(*, respx_mock: respx.MockRouter) -> None:
    """All five operations use nested routes and JSON mutations."""
    listing = respx_mock.get(url=_BASE).respond(json={"variants": [_VARIANT]})
    showing = respx_mock.get(url=_BASE + "/7").respond(json=_VARIANT)
    creating = respx_mock.post(url=_BASE).respond(json=_VARIANT)
    updating = respx_mock.put(url=_BASE + "/7").respond(json=_VARIANT)
    deleting = respx_mock.delete(url=_BASE + "/7").respond(status_code=204)
    async with AsyncCoderPad(api_key="variant-key") as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        variants = await client.questions.variants.list(question_id=42)
        assert [variant.id for variant in variants] == [7]
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        variant = await client.questions.variants.get(
            question_id=42, variant_id=7
        )
        assert variant.contents == "puts 1"
        assert variant.project_template_id is None
        assert variant.project_template_slug is None
        assert variant.display == "Ruby"
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        created = await client.questions.variants.create(
            question_id=42,
            language="ruby",
            contents="",
            solution="puts 2",
        )
        assert created == variant
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        updated = await client.questions.variants.update(
            question_id=42,
            variant_id=7,
            language="python3",
        )
        assert updated.id == variant.id
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await client.questions.variants.delete(question_id=42, variant_id=7)
    assert listing.call_count == 1
    assert showing.call_count == 1
    assert deleting.call_count == 1
    assert json.loads(s=creating.calls.last.request.content) == {
        "language": "ruby",
        "contents": "",
        "solution": "puts 2",
    }
    assert json.loads(s=updating.calls.last.request.content) == {
        "language": "python3"
    }
    assert (
        creating.calls.last.request.headers["content-type"]
        == "application/json"
    )
    assert (
        creating.calls.last.request.headers["authorization"]
        == 'Token token="variant-key"'
    )


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.parametrize(
    argnames="project_template_slug",
    argvalues=["multifile_python", "multifile_typescript"],
)
# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_project_variant_crud(
    *, respx_mock: respx.MockRouter, project_template_slug: str
) -> None:
    """Project variants preserve null languages and template files."""
    payload: dict[str, JsonValue] = {
        **_VARIANT,
        "language": None,
        "project_template_id": 12,
        "project_template_slug": project_template_slug,
        "display": "Project",
        "contents": None,
        "file_contents": [
            {"path": "README.md", "contents": "Starter project"},
        ],
    }
    _ = respx_mock.get(url=_BASE).respond(json={"variants": [payload]})
    _ = respx_mock.get(url=_BASE + "/7").respond(json=payload)
    creating = respx_mock.post(url=_BASE).respond(json=payload)
    updating = respx_mock.put(url=_BASE + "/7").respond(json=payload)
    files = [
        QuestionVariantFileContent(
            path="README.md", contents="Starter project"
        ),
    ]
    async with AsyncCoderPad(api_key="variant-key") as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        variants = await client.questions.variants.list(question_id=42)
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        variant = await client.questions.variants.get(
            question_id=42, variant_id=7
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        created = await client.questions.variants.create(
            question_id=42,
            language=project_template_slug,
            file_contents=files,
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        updated = await client.questions.variants.update(
            question_id=42, variant_id=7, file_contents=files
        )
    assert variant.model_dump(exclude_unset=True) == payload
    assert variants == [variant]
    assert created == variant
    assert updated == variant
    assert creating.call_count == 1
    assert updating.call_count == 1
    assert json.loads(s=creating.calls.last.request.content) == {
        "language": project_template_slug,
        "file_contents": payload["file_contents"],
    }
    assert json.loads(s=updating.calls.last.request.content) == {
        "file_contents": payload["file_contents"],
    }


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.parametrize(argnames="contents", argvalues=["", None])
# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_explicit_code_state(
    *, respx_mock: respx.MockRouter, contents: str | None
) -> None:
    """Blank code and default-code resets retain their distinct JSON
    values.
    """
    route = respx_mock.put(url=_BASE + "/7").respond(json=_VARIANT)
    async with AsyncCoderPad(api_key="key") as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await client.questions.variants.update(
            question_id=42,
            variant_id=7,
            contents=contents,
        )
    assert json.loads(s=route.calls.last.request.content) == {
        "contents": contents
    }


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.parametrize(
    argnames="files",
    argvalues=[
        [],
        [
            QuestionVariantFileContent(
                path="hello world.jsx",
                contents="hello",
                hidden=True,
            )
        ],
        [QuestionVariantFileContent(path="old.jsx", deleted=True)],
        "[]",
    ],
)
# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_file_payload(
    *,
    respx_mock: respx.MockRouter,
    files: list[QuestionVariantFileContent] | str,
) -> None:
    """File payloads retain overlay flags and decoded paths."""
    route = respx_mock.post(url=_BASE).respond(json=_VARIANT)
    async with AsyncCoderPad(api_key="key") as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await client.questions.variants.create(
            question_id=42,
            language="react",
            file_contents=files,
        )
    expected = (
        files
        if isinstance(files, str)
        else [file.model_dump(exclude_none=True) for file in files]
    )
    assert json.loads(s=route.calls.last.request.content) == {
        "language": "react",
        "file_contents": expected,
    }


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.parametrize(argnames="contents", argvalues=["", None])
# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_conflicting_sources(*, contents: str | None) -> None:
    """Explicit contents conflict with files even when blank or null."""
    async with AsyncCoderPad(api_key="key") as client:
        with pytest.raises(
            expected_exception=ValueError, match="cannot be combined"
        ):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            _ = await client.questions.variants.create(
                question_id=42,
                language="react",
                contents=contents,
                file_contents=[],
            )


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_flat_list_and_file_response(
    *, respx_mock: respx.MockRouter
) -> None:
    """An unwrapped list decodes file metadata and literal paths."""
    payload: dict[str, JsonValue] = {
        **_VARIANT,
        "file_contents": [
            {
                "path": "src/hello world.jsx",
                "contents": "",
                "hidden": True,
            }
        ],
    }
    _ = respx_mock.get(url=_BASE).respond(json=[payload])
    async with AsyncCoderPad(api_key="key") as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        variants = await client.questions.variants.list(question_id=42)
    assert variants[0].file_contents is not None
    assert variants[0].file_contents[0].hidden is True
    assert variants[0].file_contents == [
        QuestionVariantFileContent(
            path="src/hello world.jsx",
            contents="",
            hidden=True,
        )
    ]


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_variant_error(*, respx_mock: respx.MockRouter) -> None:
    """Nested request errors use the existing exception mapping."""
    _ = respx_mock.get(url=_BASE + "/7").respond(
        status_code=404, json={"error": "missing"}
    )
    async with AsyncCoderPad(api_key="key") as client:
        with pytest.raises(expected_exception=NotFoundError):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            _ = await client.questions.variants.get(
                question_id=42, variant_id=7
            )


class _FormOnlyTransport:
    """A legacy custom transport that still supports question
    operations.
    """

    async def __call__(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        params: dict[str, str | int] | None,
        data: dict[str, str] | None,
        files: dict[str, tuple[str, bytes, str]] | None,
    ) -> TransportResponse:
        """Return an empty library using the legacy form signature."""
        del method, url, headers, params, data, files
        return TransportResponse(
            status_code=200, headers={}, content=b'{"questions":[],"total":0}'
        )


class _KeywordJSONTransport:
    """A custom transport accepting JSON through keyword arguments."""

    async def __call__(self, **kwargs: object) -> TransportResponse:
        """Confirm that an enum environment is encoded as its language key."""
        assert kwargs["json"] == {"language": "ruby"}
        return TransportResponse(
            status_code=200,
            headers={},
            content=json.dumps(obj=_VARIANT).encode(),
        )


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_legacy_custom_transport() -> None:
    """Legacy form operations work and variants fail before a request."""
    async with AsyncCoderPad(
        api_key="key", transport=_FormOnlyTransport()
    ) as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        page = await client.questions.list()
        assert page.total == 0
        with pytest.raises(expected_exception=TypeError, match="JSON-capable"):
            _ = client.questions.variants


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_custom_keyword_json_transport() -> None:
    """Custom keyword transports can create variants with language
    values.
    """
    async with AsyncCoderPad(
        api_key="key", transport=_KeywordJSONTransport()
    ) as client:
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        variant = await client.questions.variants.create(
            question_id=42, language=Language.RUBY
        )
        assert variant.language == "ruby"
