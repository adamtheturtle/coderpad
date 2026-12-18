"""Async CoderPad Interview API client."""

import asyncio
import builtins
import json
from collections.abc import AsyncIterator, Sequence
from http import HTTPStatus
from pathlib import Path
from types import TracebackType
from typing import Literal, Self
from urllib.parse import quote

import httpx
from beartype import beartype
from pydantic import TypeAdapter

from coderpad import review
from coderpad._dict_types import (
    OrganizationDict,
    OrganizationStatsDict,
    PadDict,
    PadEnvironmentDict,
    PadHistoryEntryDict,
)
from coderpad._pad_content import (
    pad_json_attributes,
    pad_settings_fields,
    pad_update_fields,
)
from coderpad._pagination import next_page_number, next_page_position
from coderpad._question_content import (
    question_list_request,
    question_setting_fields,
    question_upload_file,
    starter_file_payload,
    validate_mutually_exclusive_question_content,
)
from coderpad._response import (
    object_list,
    object_response,
    page_response,
)
from coderpad._variant_content import (
    UNSET,
    require_async_json_transport,
    variant_attributes,
)
from coderpad.async_screen import AsyncScreenNamespace
from coderpad.exceptions import CoderPadError
from coderpad.json_types import JsonValue
from coderpad.screen import SCREEN_US_BASE_URL
from coderpad.transports import (
    AsyncHTTPX2Transport,
    AsyncHTTPXTransport,
    AsyncJSONTransport,
    AsyncTransport,
    TransportResponse,
)
from coderpad.types import (
    CandidateInstruction,
    Language,
    Organization,
    OrganizationStats,
    OrganizationUser,
    Pad,
    PadEnvironment,
    PadEvent,
    PadHistory,
    PaginatedList,
    Question,
    QuestionFileContent,
    QuestionPadType,
    QuestionSortOrder,
    QuestionVariant,
    QuestionVariantFileContent,
    QuestionVariantUnset,
    Quota,
    SortOrder,
    User,
)


@beartype
class _AsyncNamespace:
    """Base class providing shared async request logic."""

    def __init__(
        self,
        *,
        transport: AsyncTransport,
        base_url: str,
        headers: dict[str, str],
    ) -> None:
        """Create a new async namespace.

        Args:
            transport: The async HTTP transport.
            base_url: The base URL for the API.
            headers: Headers to send with every request.
        """
        self.transport = transport
        self.base_url = base_url
        self.headers = headers

    async def _request(
        self,
        *,
        method: str,
        url: str,
        params: dict[str, str | int] | None,
        data: dict[str, str] | None,
        files: (dict[str, tuple[str, bytes, str]] | None),
    ) -> TransportResponse:
        """Make an async HTTP request.

        Args:
            method: The HTTP method.
            url: The URL path.
            params: Query parameters.
            data: Form data.
            files: Files to upload as multipart form data.

        Returns:
            The transport response.

        Raises:
            CoderPadError: If the response has an error
                status code.
        """
        response = await self.transport(
            method=method,
            url=self.base_url + url,
            headers=self.headers,
            params=params,
            data=data,
            files=files,
        )
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise CoderPadError.from_response(response=response)
        return response


@beartype
class AsyncLanguagesNamespace(_AsyncNamespace):
    """Discover available environments and their starter code.

    Return catalog JSON unchanged, retaining new environment metadata.
    """

    async def list(
        self,
        *,
        environment_type: Literal["single_file", "project_template"]
        | None = None,
    ) -> JsonValue:
        """Retrieve the available language and project environments."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/languages",
            params=None
            if environment_type is None
            else {"type": environment_type},
            data=None,
            files=None,
        )
        return TypeAdapter(type=JsonValue).validate_python(response.json())

    async def get(self, *, language: str) -> JsonValue:
        """Retrieve starter code and environment context for an identifier."""
        if language == "" or language in {".", ".."}:
            message = "language must be a nonempty environment identifier."
            raise ValueError(message)
        identifier = quote(string=language, safe="")
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/languages/{identifier}",
            params=None,
            data=None,
            files=None,
        )
        return TypeAdapter(type=JsonValue).validate_python(response.json())


@beartype
class AsyncUserNamespace(_AsyncNamespace):
    """Information about the Interview API key owner."""

    async def get(self) -> User:
        """Retrieve the key owner's display name and capabilities."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET", url="/api/user", params=None, data=None, files=None
        )
        return User.model_validate(obj=response.json())


@beartype
class AsyncPadsNamespace(_AsyncNamespace):
    """Namespace for async pad operations."""

    async def _pad_request(
        self,
        *,
        method: str,
        url: str,
        data: dict[str, str],
        allowed_interviewer_emails: Sequence[str] | None,
    ) -> TransportResponse:
        """Use JSON for replacement lists, including an explicit empty
        list.
        """
        if allowed_interviewer_emails is None:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            return await self._request(
                method=method, url=url, data=data, params=None, files=None
            )
        transport = require_async_json_transport(transport=self.transport)
        response = await transport(
            method=method,
            url=self.base_url + url,
            headers=self.headers,
            params=None,
            data=None,
            files=None,
            json=pad_json_attributes(
                data=data, emails=allowed_interviewer_emails
            ),
        )
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise CoderPadError.from_response(response=response)
        return response

    async def list(
        self,
        *,
        sort: SortOrder | None = None,
        page: int | None = None,
        cursor: str | None = None,
    ) -> PaginatedList[Pad]:
        """Retrieve a list of pads.

        Args:
            sort: Sort order.
            page: Page number for pagination.
            cursor: Opaque cursor; overrides page and sort.

        Returns:
            The list of pads with pagination metadata.
        """
        params: dict[str, str | int] = {}
        if cursor is not None:
            params["cursor"] = cursor
        if cursor is None and sort is not None:
            params["sort"] = sort
        if cursor is None and page is not None:
            params["page"] = page
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/pads/",
            params=params,
            data=None,
            files=None,
        )
        page_data = page_response(value=response.json(), item_key="pads")
        return PaginatedList(
            [Pad.model_validate(obj=item) for item in page_data.items],
            total=page_data.total,
            next_page=page_data.next_page,
            prev_page=page_data.prev_page,
        )

    async def all(
        self,
        *,
        sort: SortOrder | None = None,
    ) -> AsyncIterator[Pad]:
        """Yield all pads across paginated responses.

        Args:
            sort: Sort order.

        Yields:
            Each pad from successive pages until ``next_page`` is absent.

        Raises:
            ValueError: If the API repeats a pagination position.
        """
        page_number: int | None = 1
        cursor: str | None = None
        seen: set[tuple[str | None, int | None]] = {(None, 1)}
        while True:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            page = await self.list(sort=sort, page=page_number, cursor=cursor)
            for pad in page:
                yield pad
            if page.next_page is None:
                break
            position = next_page_position(
                next_page=page.next_page,
                base_url=self.base_url,
                path="/api/pads/",
            )
            cursor = position.cursor
            page_number = position.page
            request_position = (cursor, page_number)
            if request_position in seen:
                message = (
                    "Pagination link repeats a previously requested position."
                )
                raise ValueError(message)
            seen.add(request_position)

    async def create(
        self,
        *,
        title: str | None = None,
        language: Language | str | None = None,
        contents: str | None = None,
        file_contents: Sequence[QuestionFileContent] | None = None,
        zip_file: Path | None = None,
        directory: Path | None = None,
        notes: str | None = None,
        question_id: str | int | None = None,
        private: bool | None = None,
        execution_enabled: bool | None = None,
        user_email: str | None = None,
        restrict_interviewer_access: bool | None = None,
        allowed_interviewer_emails: Sequence[str] | None = None,
        disable_coaching_tips: bool | None = None,
        team_id: str | None = None,
        take_home: bool | None = None,
        take_home_time_limit: int | None = None,
        ai_assist_enabled: bool | None = None,
    ) -> Pad:
        """Create a new pad.

        Args:
            title: Title for the pad.
            language: Programming language for the pad.
            contents: Initial contents of a single-file pad.
            file_contents: Project starter files layered over the template.
            zip_file: Project ZIP archive replacing the template files.
            directory: Project directory uploaded as a ZIP archive.
                Content sources and question_id are mutually exclusive.
                ZIP and directory uploads cannot set an interviewer access
                list; use file_contents when setting that list.
            notes: Private notes for the interviewer.
            question_id: Id of an existing question to seed
                the pad from.
            private: Enable the waiting room.
            execution_enabled: Allow code execution; sent as a string.
            user_email: Organization user to make the owner.
            restrict_interviewer_access: Restrict joining as an interviewer.
            allowed_interviewer_emails: Replace the allowed list;
                an empty list clears it.
            disable_coaching_tips: Disable coaching tips.
            team_id: Team for the new pad.
            take_home: Create a take-home pad.
            take_home_time_limit: Time limit in minutes.
            ai_assist_enabled: Enable AI Assist.

        Returns:
            The created pad.

        Raises:
            ValueError: If question_id is combined with starter content.
        """
        validate_mutually_exclusive_question_content(
            contents=contents,
            file_contents=file_contents,
            zip_file=zip_file,
            directory=directory,
        )
        if question_id is not None and any(
            value is not None
            for value in (contents, file_contents, zip_file, directory)
        ):
            message = "question_id cannot be combined with starter content."
            raise ValueError(message)
        data: dict[str, str] = {}
        if title is not None:
            data["title"] = title
        if language is not None:
            lang = language
            data["language"] = lang
        if contents is not None:
            data["contents"] = contents
        if notes is not None:
            data["notes"] = notes
        if question_id is not None:
            data["question_id"] = str(object=question_id)
        data.update(
            pad_settings_fields(
                settings={
                    "private": private,
                    "execution_enabled": execution_enabled,
                    "user_email": user_email,
                    "restrict_interviewer_access": restrict_interviewer_access,
                    "disable_coaching_tips": disable_coaching_tips,
                    "team_id": team_id,
                    "take_home": take_home,
                    "take_home_time_limit": take_home_time_limit,
                    "ai_assist_enabled": ai_assist_enabled,
                }
            )
        )
        if file_contents is not None:
            data["file_contents"] = json.dumps(
                obj=[starter_file_payload(file=file) for file in file_contents]
            )
        if allowed_interviewer_emails is not None and (
            zip_file is not None or directory is not None
        ):
            message = (
                "Use file_contents to combine project creation with "
                "allowed_interviewer_emails; ZIP uploads do not support "
                "replacement access lists."
            )
            raise ValueError(message)
        archive = question_upload_file(zip_file=zip_file, directory=directory)
        if archive is not None:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            response = await self._request(
                method="POST",
                url="/api/pads/",
                params=None,
                data={f"pad[{name}]": value for name, value in data.items()},
                files={
                    "pad[zip_file]": (
                        archive.filename,
                        archive.contents,
                        "application/zip",
                    )
                },
            )
        else:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            response = await self._pad_request(
                method="POST",
                url="/api/pads/",
                data=data,
                allowed_interviewer_emails=allowed_interviewer_emails,
            )
        return Pad.from_dict(
            data=TypeAdapter(type=PadDict).validate_python(response.json()),
        )

    async def get(self, *, pad_id: str) -> Pad:
        """Retrieve a pad by id.

        Args:
            pad_id: The id of the pad.

        Returns:
            The pad.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/pads/{pad_id}",
            params=None,
            data=None,
            files=None,
        )
        return Pad.from_dict(
            data=TypeAdapter(type=PadDict).validate_python(response.json()),
        )

    async def update(
        self,
        *,
        pad_id: str,
        question_id: int | None = None,
        title: str | None = None,
        language: Language | str | None = None,
        contents: str | None = None,
        notes: str | None = None,
        ended: bool | None = None,
        deleted: bool | None = None,
        private: bool | None = None,
        execution_enabled: bool | None = None,
        user_email: str | None = None,
        restrict_interviewer_access: bool | None = None,
        allowed_interviewer_emails: Sequence[str] | None = None,
        disable_coaching_tips: bool | None = None,
    ) -> None:
        """Modify an existing pad.

        Args:
            pad_id: The id of the pad.
            question_id: Attach or switch to a bank question for everyone
                in the pad. Requires environments and excludes language
                and contents.
            title: New title for the pad.
            language: New programming language.
            contents: New contents of the pad editor.
            notes: New private notes.
            ended: Set to ``True`` to end the interview.
            deleted: Set to ``True`` to delete the pad.
            private: Enable the waiting room.
            execution_enabled: Allow code execution; sent as a string.
            user_email: Organization user to make the owner.
            restrict_interviewer_access: Restrict joining as an interviewer.
            allowed_interviewer_emails: Replace the allowed list;
                an empty list clears it.
            disable_coaching_tips: Disable coaching tips.
        """
        data = pad_update_fields(
            question_id=question_id, language=language, contents=contents
        )
        if title is not None:
            data["title"] = title
        if notes is not None:
            data["notes"] = notes
        if ended is not None:
            data["ended"] = "true" if ended else "false"
        if deleted is not None:
            data["deleted"] = "true" if deleted else "false"
        data.update(
            pad_settings_fields(
                settings={
                    "private": private,
                    "execution_enabled": execution_enabled,
                    "user_email": user_email,
                    "restrict_interviewer_access": restrict_interviewer_access,
                    "disable_coaching_tips": disable_coaching_tips,
                }
            )
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await self._pad_request(
            method="PUT",
            url=f"/api/pads/{pad_id}",
            data=data,
            allowed_interviewer_emails=allowed_interviewer_emails,
        )

    async def get_events(
        self,
        *,
        pad_id: str,
        sort: SortOrder | None = None,
        page: int | None = None,
    ) -> PaginatedList[PadEvent]:
        """Retrieve a list of pad events.

        Args:
            pad_id: The id of the pad.
            sort: Sort order.
            page: Page number for pagination.

        Returns:
            The list of pad events with pagination
            metadata.
        """
        params: dict[str, str | int] = {}
        if sort is not None:
            params["sort"] = sort
        if page is not None:
            params["page"] = page
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/pads/{pad_id}/events",
            params=params,
            data=None,
            files=None,
        )
        page_data = page_response(value=response.json(), item_key="events")
        return PaginatedList(
            [PadEvent.model_validate(obj=item) for item in page_data.items],
            total=page_data.total,
            next_page=page_data.next_page,
            prev_page=page_data.prev_page,
        )

    async def artifacts(self, *, pad_id: str) -> review.ArtifactIndex | None:
        """List private artifacts. A pending index returns None."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/pads/{quote(string=pad_id, safe='')}/artifacts",
            params=None,
            data=None,
            files=None,
        )
        if response.status_code == HTTPStatus.ACCEPTED:
            return None
        return review.ArtifactIndex.model_validate_json(
            json_data=response.content
        )

    async def get_environment_file(
        self, *, environment_id: int, file_id: str
    ) -> str | None:
        """Return final text, including empty text, or None while
        preparing.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/pad_environments/{environment_id}/file",
            params={"file_id": file_id},
            data=None,
            files=None,
        )
        if response.status_code == HTTPStatus.ACCEPTED:
            return None
        return response.content.decode(encoding="utf-8")

    async def add_external_question(
        self, *, pad_id: str, question: review.ExternalQuestion
    ) -> None:
        """Create and activate a new environment once."""
        transport = require_async_json_transport(transport=self.transport)
        response = await transport(
            method="POST",
            url=self.base_url
            + f"/api/pads/{quote(string=pad_id, safe='')}/add_question",
            headers=self.headers,
            params=None,
            data=None,
            files=None,
            json=question.model_dump(mode="json", exclude_none=True),
        )
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise CoderPadError.from_response(response=response)

    async def get_environment(
        self,
        *,
        environment_id: str,
    ) -> PadEnvironment:
        """Retrieve pad environment information.

        Args:
            environment_id: The id of the pad environment.

        Returns:
            The pad environment.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/pad_environments/{environment_id}",
            params=None,
            data=None,
            files=None,
        )
        return PadEnvironment.from_dict(
            data=TypeAdapter(type=PadEnvironmentDict).validate_python(
                response.json(),
            ),
        )

    async def get_history(self, *, history_url: str) -> PadHistory:
        """Retrieve editor history from a Firebase history URL.

        The URL is available as ``FileContent.history``. The CoderPad
        API key is deliberately not sent to the Firebase host.

        Args:
            history_url: The history URL returned for a file in a pad
                environment.

        Returns:
            The chronologically ordered editor history. An empty
            history is returned when Firebase responds with ``null``.

        Raises:
            CoderPadError: If the history request fails.
        """
        response = await self.transport(
            method="GET",
            url=history_url,
            headers={"Accept": "application/json"},
            params=None,
            data=None,
            files=None,
        )
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise CoderPadError.from_response(response=response)
        data = response.json()
        if data is None:
            return PadHistory()
        return PadHistory.from_dict(
            data=TypeAdapter(
                type=dict[str, PadHistoryEntryDict]
            ).validate_python(
                data,
            ),
        )


@beartype
class AsyncQuestionVariantsNamespace:
    """JSON operations on variants nested under a question.

    The Interview transport must support JSON request bodies.
    """

    def __init__(
        self,
        *,
        transport: AsyncJSONTransport,
        base_url: str,
        headers: dict[str, str],
    ) -> None:
        """Use the Interview client's transport, origin, and
        credentials.
        """
        self.transport: AsyncJSONTransport = transport
        self.base_url: str = base_url
        self.headers: dict[str, str] = headers

    async def _variant_request(
        self,
        *,
        method: str,
        question_id: str | int,
        variant_id: str | int | None,
        attributes: dict[str, JsonValue] | None,
    ) -> TransportResponse:
        """Send a nested request using the Interview credentials."""
        path = f"/api/questions/{question_id}/variants"
        if variant_id is not None:
            path += f"/{variant_id}"
        response = await self.transport(
            method=method,
            url=self.base_url + path,
            headers=self.headers,
            params=None,
            data=None,
            files=None,
            json=attributes,
        )
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            raise CoderPadError.from_response(response=response)
        return response

    async def list(
        self, *, question_id: str | int
    ) -> builtins.list[QuestionVariant]:
        """List the question's language and project-template variants."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._variant_request(
            method="GET",
            question_id=question_id,
            variant_id=None,
            attributes=None,
        )
        value = response.json()
        if isinstance(value, dict):
            value = object_response(value=value)["variants"]
        return [
            QuestionVariant.model_validate(obj=item)
            for item in object_list(value=value)
        ]

    async def get(
        self, *, question_id: str | int, variant_id: str | int
    ) -> QuestionVariant:
        """Fetch a variant belonging to the question."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._variant_request(
            method="GET",
            question_id=question_id,
            variant_id=variant_id,
            attributes=None,
        )
        return QuestionVariant.model_validate(obj=response.json())

    async def create(
        self,
        *,
        question_id: str | int,
        language: Language | str,
        contents: str | QuestionVariantUnset | None = UNSET,
        file_contents: Sequence[QuestionVariantFileContent]
        | str
        | None = None,
        solution: str | None = None,
    ) -> QuestionVariant:
        """Create a variant, layering project files over the template.

        Omit contents to use the default, pass an empty string for blank
        code, or None to drop the variant's own code. File contents may
        be a sequence or a JSON string and cannot accompany contents.
        """
        attributes = variant_attributes(
            language=language,
            contents=contents,
            file_contents=file_contents,
            solution=solution,
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._variant_request(
            method="POST",
            question_id=question_id,
            variant_id=None,
            attributes=attributes,
        )
        return QuestionVariant.model_validate(obj=response.json())

    async def update(
        self,
        *,
        question_id: str | int,
        variant_id: str | int,
        language: Language | str | None = None,
        contents: str | QuestionVariantUnset | None = UNSET,
        file_contents: Sequence[QuestionVariantFileContent]
        | str
        | None = None,
        solution: str | None = None,
    ) -> QuestionVariant:
        """Update supplied fields and return the updated variant.

        Omitted code is preserved; None restores the language default.
        Changing environment clears code unless replacement code is sent.
        Files replace the variant's files; [] restores template files.
        """
        attributes = variant_attributes(
            language=language,
            contents=contents,
            file_contents=file_contents,
            solution=solution,
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._variant_request(
            method="PUT",
            question_id=question_id,
            variant_id=variant_id,
            attributes=attributes,
        )
        return QuestionVariant.model_validate(obj=response.json())

    async def delete(
        self, *, question_id: str | int, variant_id: str | int
    ) -> None:
        """Delete a variant without requiring a JSON response body."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        _ = await self._variant_request(
            method="DELETE",
            question_id=question_id,
            variant_id=variant_id,
            attributes=None,
        )


@beartype
class AsyncQuestionsNamespace(_AsyncNamespace):
    """Namespace for async question operations."""

    @property
    def variants(self) -> AsyncQuestionVariantsNamespace:
        """Access JSON operations on this question library's variants."""
        return AsyncQuestionVariantsNamespace(
            transport=require_async_json_transport(transport=self.transport),
            base_url=self.base_url,
            headers=self.headers,
        )

    async def list(
        self,
        *,
        sort: QuestionSortOrder | SortOrder | None = None,
        page: int | None = None,
        text: str | None = None,
        is_draft: bool | None = None,
        pad_types: Sequence[QuestionPadType] | None = None,
    ) -> PaginatedList[Question]:
        """Retrieve a list of questions.

        Args:
            sort: Sort order.
            page: Page number for pagination.
            text: Search question text.
            is_draft: Filter by draft status.
            pad_types: Repeatable usage filters.

        Returns:
            The list of questions with pagination
            metadata.
        """
        params: dict[str, str | int] = {}
        if sort is not None:
            params["sort"] = sort
        if page is not None:
            params["page"] = page
        if is_draft is not None:
            params["is_draft"] = str(object=is_draft).lower()
        if text is not None:
            params["text"] = text
        request = question_list_request(
            path="/api/questions/",
            params=params,
            pad_types=pad_types,
        )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=request.path,
            params=request.params,
            data=None,
            files=None,
        )
        page_data = page_response(value=response.json(), item_key="questions")
        return PaginatedList(
            [Question.model_validate(obj=item) for item in page_data.items],
            total=page_data.total,
            next_page=page_data.next_page,
            prev_page=page_data.prev_page,
        )

    async def all(
        self,
        *,
        sort: QuestionSortOrder | SortOrder | None = None,
        text: str | None = None,
        is_draft: bool | None = None,
        pad_types: Sequence[QuestionPadType] | None = None,
    ) -> AsyncIterator[Question]:
        """Yield questions incrementally with filters on every page."""
        page_number = 1
        while True:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            page = await self.list(
                sort=sort,
                page=page_number,
                text=text,
                is_draft=is_draft,
                pad_types=pad_types,
            )
            for question in page:
                yield question
            if page.next_page is None:
                break
            page_number = next_page_number(
                next_page=page.next_page,
                base_url=self.base_url,
                path="/api/questions/",
                after_page=page_number,
            )

    async def create(
        self,
        *,
        title: str,
        language: Language | str,
        description: str | None = None,
        contents: str | None = None,
        solution: str | None = None,
        ai_assist_custom_system_prompt: str | None = None,
        shared: bool | None = None,
        is_draft: bool | None = None,
        custom_database_id: int | None = None,
        candidate_instructions: (Sequence[CandidateInstruction] | None) = None,
        file_contents: (Sequence[QuestionFileContent] | None) = None,
        zip_file: Path | None = None,
        directory: Path | None = None,
    ) -> Question:
        """Create a new question.

        Args:
            title: Title for the question.
            language: Programming language for the
                question.
            description: Notes about the question.
            contents: Text inserted into the interview
                session. Cannot be combined with
                ``file_contents``.
            solution: The solution to the question.
            ai_assist_custom_system_prompt: Custom system prompt for AI Assist.
            shared: Whether to share the question with your organization.
            is_draft: Save a draft or publish.
            custom_database_id: The custom database to attach.
            candidate_instructions: Progressively-revealed
                instruction blocks shown to the candidate.
            file_contents: Files for a multi-file question.
                Cannot be combined with ``contents`` or
                ``zip_file``.
            zip_file: Path to a zip archive containing
                files for a multi-file question. Cannot be
                combined with ``file_contents``.
            directory: Directory to upload using the ZIP importer.
                Cannot be combined with other content sources.
                Includes hidden files and rejects symbolic links within
                the directory. Uploads all files in the directory.

        Returns:
            The created question.
        """
        validate_mutually_exclusive_question_content(
            contents=contents,
            file_contents=file_contents,
            zip_file=zip_file,
            directory=directory,
        )
        lang = language
        data: dict[str, str] = {
            "question[title]": title,
            "question[language]": lang,
        }
        if description is not None:
            data["question[description]"] = description
        if contents is not None:
            data["question[contents]"] = contents
        if solution is not None:
            data["question[solution]"] = solution
        if ai_assist_custom_system_prompt is not None:
            data["question[ai_assist_custom_system_prompt]"] = (
                ai_assist_custom_system_prompt
            )
        data.update(
            question_setting_fields(
                shared=shared,
                is_draft=is_draft,
                custom_database_id=custom_database_id,
            )
        )
        if candidate_instructions is not None:
            data["question[candidate_instructions]"] = json.dumps(
                obj=[
                    ci.model_dump(exclude_none=True)
                    for ci in candidate_instructions
                ],
            )
        if file_contents is not None:
            data["question[file_contents]"] = json.dumps(
                obj=[starter_file_payload(file=fc) for fc in file_contents],
            )
        archive = None
        if directory is not None or zip_file is not None:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            archive = await asyncio.to_thread(
                question_upload_file,
                zip_file=zip_file,
                directory=directory,
            )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="POST",
            url="/api/questions/",
            data=data,
            files=(
                None
                if archive is None
                else {
                    "question[zip_file]": (
                        archive.filename,
                        archive.contents,
                        "application/zip",
                    )
                }
            ),
            params=None,
        )
        return Question.model_validate(obj=response.json())

    async def get(
        self,
        *,
        question_id: str,
    ) -> Question:
        """Retrieve a question by id.

        Args:
            question_id: The id of the question.

        Returns:
            The question.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url=f"/api/questions/{question_id}",
            params=None,
            data=None,
            files=None,
        )
        return Question.model_validate(obj=response.json())

    async def update(
        self,
        *,
        question_id: str,
        title: str | None = None,
        language: Language | str | None = None,
        description: str | None = None,
        contents: str | None = None,
        solution: str | None = None,
        ai_assist_custom_system_prompt: str | None = None,
        shared: bool | None = None,
        is_draft: bool | None = None,
        custom_database_id: int | None = None,
        candidate_instructions: (Sequence[CandidateInstruction] | None) = None,
        file_contents: (Sequence[QuestionFileContent] | None) = None,
        zip_file: Path | None = None,
        directory: Path | None = None,
    ) -> None:
        """Modify an existing question.

        Args:
            question_id: The id of the question.
            title: New title for the question.
            language: New programming language.
            description: New description.
            contents: New contents. Cannot be combined with
                ``file_contents``.
            solution: New solution.
            ai_assist_custom_system_prompt: Custom system prompt for AI Assist.
            shared: Whether to share the question with your organization.
            is_draft: Save a draft or publish.
            custom_database_id: The custom database to attach.
            candidate_instructions: Progressively-revealed
                instruction blocks shown to the candidate.
            file_contents: Files for a multi-file question.
                Cannot be combined with ``contents`` or
                ``zip_file``.
            zip_file: Path to a zip archive containing
                files for a multi-file question. Cannot be
                combined with ``file_contents``.
            directory: Directory to upload using the ZIP importer.
                Cannot be combined with other content sources.
                Includes hidden files and rejects symbolic links within
                the directory. Uploads all files in the directory.
        """
        validate_mutually_exclusive_question_content(
            contents=contents,
            file_contents=file_contents,
            zip_file=zip_file,
            directory=directory,
        )
        data: dict[str, str] = {}
        if title is not None:
            data["question[title]"] = title
        if language is not None:
            lang = language
            data["question[language]"] = lang
        if description is not None:
            data["question[description]"] = description
        if contents is not None:
            data["question[contents]"] = contents
        if solution is not None:
            data["question[solution]"] = solution
        if ai_assist_custom_system_prompt is not None:
            data["question[ai_assist_custom_system_prompt]"] = (
                ai_assist_custom_system_prompt
            )
        data.update(
            question_setting_fields(
                shared=shared,
                is_draft=is_draft,
                custom_database_id=custom_database_id,
            )
        )
        if candidate_instructions is not None:
            data["question[candidate_instructions]"] = json.dumps(
                obj=[
                    ci.model_dump(exclude_none=True)
                    for ci in candidate_instructions
                ],
            )
        if file_contents is not None:
            data["question[file_contents]"] = json.dumps(
                obj=[starter_file_payload(file=fc) for fc in file_contents],
            )
        archive = None
        if directory is not None or zip_file is not None:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            archive = await asyncio.to_thread(
                question_upload_file,
                zip_file=zip_file,
                directory=directory,
            )
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await self._request(
            method="PUT",
            url=f"/api/questions/{question_id}",
            data=data,
            files=(
                None
                if archive is None
                else {
                    "question[zip_file]": (
                        archive.filename,
                        archive.contents,
                        "application/zip",
                    )
                }
            ),
            params=None,
        )

    async def delete(
        self,
        *,
        question_id: str,
    ) -> None:
        """Delete a question.

        Args:
            question_id: The id of the question.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await self._request(
            method="DELETE",
            url=f"/api/questions/{question_id}",
            params=None,
            data=None,
            files=None,
        )


@beartype
class AsyncOrganizationPadsNamespace(_AsyncNamespace):
    """Namespace for async organization pad operations."""

    async def list(
        self,
        *,
        sort: SortOrder | None = None,
        page: int | None = None,
    ) -> PaginatedList[Pad]:
        """Retrieve pads for the entire organization.

        Args:
            sort: Sort order.
            page: Page number for pagination.

        Returns:
            The list of pads with pagination metadata.
        """
        params: dict[str, str | int] = {}
        if sort is not None:
            params["sort"] = sort
        if page is not None:
            params["page"] = page
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/organization/pads",
            params=params,
            data=None,
            files=None,
        )
        page_data = page_response(value=response.json(), item_key="pads")
        return PaginatedList(
            [Pad.model_validate(obj=item) for item in page_data.items],
            total=page_data.total,
            next_page=page_data.next_page,
            prev_page=page_data.prev_page,
        )


@beartype
class AsyncOrganizationQuestionsNamespace(
    _AsyncNamespace,
):
    """Namespace for async organization question
    operations.
    """

    async def list(
        self,
        *,
        sort: QuestionSortOrder | SortOrder | None = None,
        page: int | None = None,
        pad_type: Literal["live", "take_home"] | None = None,
        language: Language | str | None = None,
    ) -> PaginatedList[Question]:
        """Retrieve questions for the entire organization.

        Args:
            sort: Sort order.
            page: Page number for pagination.
            pad_type: Filter live or take-home questions.
            language: Filter question language.

        Returns:
            The list of questions with pagination
            metadata.
        """
        params: dict[str, str | int] = {}
        if sort is not None:
            params["sort"] = sort
        if page is not None:
            params["page"] = page
        if pad_type is not None:
            params["pad_type"] = pad_type
        if language is not None:
            params["language"] = str(object=language)
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/organization/questions",
            params=params,
            data=None,
            files=None,
        )
        page_data = page_response(value=response.json(), item_key="questions")
        return PaginatedList(
            [Question.model_validate(obj=item) for item in page_data.items],
            total=page_data.total,
            next_page=page_data.next_page,
            prev_page=page_data.prev_page,
        )

    async def all(
        self,
        *,
        sort: QuestionSortOrder | SortOrder | None = None,
        pad_type: Literal["live", "take_home"] | None = None,
        language: Language | str | None = None,
    ) -> AsyncIterator[Question]:
        """Yield questions incrementally with filters on every page."""
        page_number = 1
        while True:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            page = await self.list(
                sort=sort,
                page=page_number,
                pad_type=pad_type,
                language=language,
            )
            for question in page:
                yield question
            if page.next_page is None:
                break
            page_number = next_page_number(
                next_page=page.next_page,
                base_url=self.base_url,
                path="/api/organization/questions",
                after_page=page_number,
            )


@beartype
class AsyncOrganizationUsersNamespace(_AsyncNamespace):
    """Namespace for async organization user operations."""

    async def list(
        self,
        *,
        email: str | None = None,
    ) -> builtins.list[OrganizationUser]:
        """Retrieve users in the organization.

        Args:
            email: Return only the user with this email address.

        Returns:
            The organization users matching the filter.
        """
        params: dict[str, str | int] = {}
        if email is not None:
            params["email"] = email
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/organization/users",
            params=params,
            data=None,
            files=None,
        )
        data = object_response(value=response.json())
        return [
            OrganizationUser.model_validate(obj=item)
            for item in object_list(value=data["users"])
        ]


@beartype
class AsyncOrganizationNamespace(_AsyncNamespace):
    """Namespace for async organization operations."""

    def __init__(
        self,
        *,
        transport: AsyncTransport,
        base_url: str,
        headers: dict[str, str],
    ) -> None:
        """Create a new async organization namespace.

        Args:
            transport: The async HTTP transport.
            base_url: The base URL for the API.
            headers: Headers to send with every request.
        """
        super().__init__(
            transport=transport,
            base_url=base_url,
            headers=headers,
        )
        self.pads: AsyncOrganizationPadsNamespace = (
            AsyncOrganizationPadsNamespace(
                transport=transport,
                base_url=base_url,
                headers=headers,
            )
        )
        self.questions: AsyncOrganizationQuestionsNamespace = (
            AsyncOrganizationQuestionsNamespace(
                transport=transport,
                base_url=base_url,
                headers=headers,
            )
        )
        self.users: AsyncOrganizationUsersNamespace = (
            AsyncOrganizationUsersNamespace(
                transport=transport,
                base_url=base_url,
                headers=headers,
            )
        )

    async def get(self) -> Organization:
        """Retrieve organization information.

        Returns:
            The organization details.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/organization",
            params=None,
            data=None,
            files=None,
        )
        return Organization.from_dict(
            data=TypeAdapter(type=OrganizationDict).validate_python(
                response.json(),
            ),
        )

    async def feedback(
        self, *, page: int = 1, sort: str | None = None
    ) -> review.FeedbackPage:
        """Retrieve one page of pad feedback for an opted-in
        organization.
        """
        params: dict[str, str | int] = {"page": page}
        if sort is not None:
            params["sort"] = sort
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/organization/pad_feedbacks",
            params=params,
            data=None,
            files=None,
        )
        return review.FeedbackPage.model_validate_json(
            json_data=response.content
        )

    async def get_stats(
        self,
        *,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> OrganizationStats:
        """Retrieve pad usage stats for the organization.

        Args:
            start_time: ISO 8601 start of the search
                window.
            end_time: ISO 8601 end of the search window.

        Returns:
            The usage statistics.
        """
        params: dict[str, str | int] = {}
        if start_time is not None:
            params["start_time"] = start_time
        if end_time is not None:
            params["end_time"] = end_time
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/organization/stats",
            params=params,
            data=None,
            files=None,
        )
        return OrganizationStats.from_dict(
            data=TypeAdapter(type=OrganizationStatsDict).validate_python(
                response.json(),
            ),
        )

    async def content_items(
        self,
        *,
        library: Literal["org", "coderpad"] = "org",
        updated_since: str | None = None,
        cursor: str | None = None,
        per_page: int | None = None,
    ) -> review.ContentPage:
        """Read changes using the previous page cursor."""
        params: dict[str, str | int] = {"library": library}
        if cursor is not None:
            params["cursor"] = cursor
        if updated_since is not None:
            params["updated_since"] = updated_since
        if per_page is not None:
            params["per_page"] = per_page
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/content_items",
            params=params,
            data=None,
            files=None,
        )
        return review.ContentPage.model_validate_json(
            json_data=response.content
        )

    async def vocabulary(self) -> review.Vocabulary:
        """Read catalog identifiers and labels."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/content_items/vocabulary",
            params=None,
            data=None,
            files=None,
        )
        return review.Vocabulary.model_validate_json(
            json_data=response.content
        )

    async def get_quota(self) -> Quota:
        """Retrieve quota information.

        Returns:
            The quota details.
        """
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        response = await self._request(
            method="GET",
            url="/api/quota",
            params=None,
            data=None,
            files=None,
        )
        return Quota.model_validate(obj=response.json())


@beartype
class AsyncCoderPad:
    """An async client for the CoderPad Interview API."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = ("https://app.coderpad.io"),
        screen_api_key: str | None = None,
        screen_base_url: str = SCREEN_US_BASE_URL,
        transport: AsyncTransport | None = None,
        screen_transport: AsyncJSONTransport | None = None,
        default_headers: dict[str, str] | None = None,
        limits: httpx.Limits | None = None,
        proxy: str | httpx.Proxy | None = None,
        timeout: httpx.Timeout | float | None = None,
    ) -> None:
        """Create a new async CoderPad client.

        Args:
            api_key: The API key for authentication.
            base_url: The base URL for the API.
            screen_api_key: The independent Screen API key.
            screen_base_url: The US, EU, or custom Screen base URL.
            transport: The async HTTP transport. Defaults
                to ``AsyncHTTPXTransport()``.
            screen_transport: The independent Screen HTTP transport.
            default_headers: Extra headers merged into every Interview
                and Screen request. Authorization and API-Key values
                from these headers are overwritten by the client keys.
            limits: Optional connection pool limits for default transports.
            proxy: Optional proxy for the default httpx transports.
            timeout: Optional timeout for the default httpx transports.
        """
        self.base_url: str = base_url
        self._limits = limits
        self._proxy = proxy
        self._timeout = timeout
        resolved_transport = (
            transport
            if transport is not None
            else AsyncHTTPXTransport(
                limits=limits,
                proxy=proxy,
                timeout=timeout,
            )
        )
        headers = {
            **(default_headers if default_headers is not None else {}),
            "Authorization": f'Token token="{api_key}"',
        }
        self.languages: AsyncLanguagesNamespace = AsyncLanguagesNamespace(
            transport=resolved_transport, base_url=base_url, headers=headers
        )
        self.user: AsyncUserNamespace = AsyncUserNamespace(
            transport=resolved_transport, base_url=base_url, headers=headers
        )
        self.pads: AsyncPadsNamespace = AsyncPadsNamespace(
            transport=resolved_transport,
            base_url=base_url,
            headers=headers,
        )
        self.questions: AsyncQuestionsNamespace = AsyncQuestionsNamespace(
            transport=resolved_transport,
            base_url=base_url,
            headers=headers,
        )
        self._screen_api_key = screen_api_key
        self._screen_base_url = screen_base_url
        self._screen_transport = screen_transport
        self._default_headers = default_headers
        self._screen: AsyncScreenNamespace | None = None

        async def _noop() -> None:
            """No-op close for transports without aclose."""

        if isinstance(
            resolved_transport,
            (AsyncHTTPXTransport, AsyncHTTPX2Transport),
        ):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            self._aclose = resolved_transport.aclose
        else:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            self._aclose = _noop
        if isinstance(
            screen_transport, (AsyncHTTPXTransport, AsyncHTTPX2Transport)
        ):
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            self._screen_aclose = screen_transport.aclose
        else:
            # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
            self._screen_aclose = _noop
        self.organization: AsyncOrganizationNamespace = (
            AsyncOrganizationNamespace(
                transport=resolved_transport,
                base_url=base_url,
                headers=headers,
            )
        )

    @property
    def screen(self) -> AsyncScreenNamespace:
        """Screen API namespace, created on first access.

        Raises:
            ValueError: If ``screen_api_key`` was not provided.
        """
        if self._screen is None:
            if self._screen_api_key is None:
                msg = "screen_api_key is required to use the Screen API"
                raise ValueError(msg)
            resolved_screen_transport = (
                self._screen_transport
                if self._screen_transport is not None
                else AsyncHTTPXTransport(
                    limits=self._limits,
                    proxy=self._proxy,
                    timeout=self._timeout,
                )
            )
            if self._screen_transport is None and isinstance(
                resolved_screen_transport,
                (AsyncHTTPXTransport, AsyncHTTPX2Transport),
            ):
                # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
                self._screen_aclose = resolved_screen_transport.aclose
            self._screen_transport = resolved_screen_transport
            self._screen = AsyncScreenNamespace(
                transport=resolved_screen_transport,
                api_key=self._screen_api_key,
                base_url=self._screen_base_url,
                default_headers=self._default_headers,
            )
        return self._screen

    async def aclose(self) -> None:
        """Close the underlying transport."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await self._aclose()
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await self._screen_aclose()

    async def __aenter__(self) -> Self:
        """Enter the async context manager.

        Returns:
            This client instance.
        """
        return self

    async def __aexit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
        /,
    ) -> None:
        """Exit the async context manager and close."""
        # pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
        await self.aclose()
