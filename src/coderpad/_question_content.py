"""Question request fields, content validation, and ZIP packaging."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from zipfile import ZIP_DEFLATED, ZipFile

from beartype import beartype

from coderpad.json_types import JsonValue
from coderpad.types import (
    QuestionFileContent,
    QuestionPadType,
    QuestionVariantFileContent,
)


@beartype
def starter_file_payload(
    *, file: QuestionFileContent | QuestionVariantFileContent
) -> dict[str, JsonValue]:
    """Keep response-only binary markers out of text file writes."""
    if file.binary is True:
        if file.deleted is not True:
            message = "Cannot upload a binary file as text. Use a ZIP archive."
            raise ValueError(message)
        return {"path": file.path, "deleted": True}
    fields: dict[str, JsonValue] = {"path": file.path}
    if file.contents is not None:
        fields["contents"] = file.contents
    if file.hidden is not None:
        fields["hidden"] = file.hidden
    if file.deleted is not None:
        fields["deleted"] = file.deleted
    return fields


@beartype
def validate_mutually_exclusive_question_content(
    *,
    contents: str | None,
    file_contents: Sequence[QuestionFileContent] | None,
    zip_file: Path | None,
    directory: Path | None,
) -> None:
    """Raise if more than one question content source is set.

    Args:
        contents: Legacy single-file contents.
        file_contents: Multi-file contents.
        zip_file: Zip archive of multi-file contents.
        directory: Directory to upload as a ZIP archive.

    Raises:
        ValueError: If more than one content source is provided.
    """
    provided = [
        name
        for name, value in (
            ("contents", contents),
            ("file_contents", file_contents),
            ("zip_file", zip_file),
            ("directory", directory),
        )
        if value is not None
    ]
    if len(provided) > 1:
        msg = (
            "Provide at most one of contents, file_contents, "
            f"zip_file, or directory; got {', '.join(provided)}."
        )
        raise ValueError(msg)


@dataclass(frozen=True, slots=True, kw_only=True)
class _ArchiveEntry:
    """A source file and where it belongs in the archive."""

    path: Path
    relative: Path


@beartype
def _directory_files(
    *, directory: Path, prefix: Path
) -> Iterator[_ArchiveEntry]:
    """Yield sorted file paths, rejecting symbolic links."""
    for path in sorted(directory.iterdir()):
        relative = prefix / path.name
        if path.is_symlink():
            msg = f"Directory uploads do not support symbolic links: {path}"
            raise ValueError(msg)
        if path.is_dir():
            yield from _directory_files(directory=path, prefix=relative)
        else:
            yield _ArchiveEntry(path=path, relative=relative)


@dataclass(frozen=True, slots=True, kw_only=True)
class _QuestionArchive:
    """The filename and contents of an upload archive."""

    filename: str
    contents: bytes


@beartype
def question_upload_file(
    *, zip_file: Path | None, directory: Path | None
) -> _QuestionArchive | None:
    """Build the multipart ZIP field without creating temporary files."""
    if directory is not None:
        if not directory.is_dir():
            msg = f"Not a directory: {directory}"
            raise NotADirectoryError(msg)
        with BytesIO() as buffer:
            with ZipFile(
                file=buffer, mode="w", compression=ZIP_DEFLATED
            ) as archive:
                for entry in _directory_files(
                    directory=directory, prefix=Path()
                ):
                    archive.write(
                        filename=entry.path,
                        arcname=entry.relative.as_posix(),
                    )
            contents = buffer.getvalue()
        filename = "project.zip"
    elif zip_file is not None:
        filename = zip_file.name
        contents = zip_file.read_bytes()
    else:
        return None
    return _QuestionArchive(filename=filename, contents=contents)


@beartype
def question_setting_fields(
    *,
    shared: bool | None,
    custom_database_id: int | None,
    is_draft: bool | None,
) -> dict[str, str]:
    """Encode supplied question sharing and custom database settings."""
    fields: dict[str, str] = {}
    if is_draft is not None:
        fields["question[is_draft]"] = str(object=is_draft).lower()
    if shared is not None:
        fields["question[shared]"] = str(object=shared).lower()
    if custom_database_id is not None:
        fields["question[custom_database_id]"] = str(object=custom_database_id)
    return fields


@dataclass(frozen=True, slots=True, kw_only=True)
class _QuestionListRequest:
    """An endpoint and the query parameters sent alongside it."""

    path: str
    params: dict[str, str | int] | None


@beartype
def question_list_request(
    *,
    path: str,
    params: dict[str, str | int],
    pad_types: Sequence[QuestionPadType] | None,
) -> _QuestionListRequest:
    """Encode repeatable filters without changing scalar transport
    params.
    """
    if pad_types is None:
        return _QuestionListRequest(path=path, params=params)
    query = [(key, str(object=value)) for key, value in params.items()]
    query.extend(("pad_types[]", value) for value in pad_types)
    return _QuestionListRequest(
        path=path + "?" + urlencode(query=query), params=None
    )
