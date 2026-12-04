from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import re
from typing import Literal
from unicodedata import normalize

from starlette.datastructures import Headers, UploadFile
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errors import ApiError, error_response


MAX_PDF_PAGES = 40
MAX_IMAGE_SIDE = 4000
MAX_FORM_OVERHEAD = 256 * 1024
CLAIM_UPLOAD_PATH = "/api/v1/claims/analyze"


@dataclass(frozen=True)
class ValidatedUpload:
    kind: Literal["pdf", "screenshot"]
    mime_type: str
    original_filename: str | None
    content: bytes
    sha256: str
    page_count: int | None = None


def _file_type(content: bytes) -> str | None:
    for signature, mime_type in (
        (b"%PDF-", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"\xff\xd8\xff", "image/jpeg"),
    ):
        if content.startswith(signature):
            return mime_type
    return None


def _safe_filename(filename: str | None) -> str | None:
    if filename is None:
        return None
    basename = normalize("NFC", filename).replace("\\", "/").rsplit("/", 1)[-1]
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", basename)[:255].strip("._-") or None


def _pdf_page_count(content: bytes) -> int:
    import pymupdf

    try:
        with pymupdf.open(stream=content, filetype="pdf") as document:
            if document.needs_pass or document.page_count < 1:
                raise ApiError(400, "VALIDATION_ERROR", "Upload a readable PDF with at least one page.")
            if document.page_count > MAX_PDF_PAGES:
                raise ApiError(400, "VALIDATION_ERROR", "The PDF may contain at most 40 pages.")
            return document.page_count
    except (pymupdf.FileDataError, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "The PDF could not be read.") from None


def _check_image(content: bytes, mime_type: str) -> None:
    from PIL import Image

    image_format = "PNG" if mime_type == "image/png" else "JPEG"
    try:
        with Image.open(BytesIO(content), formats=[image_format]) as image:
            if max(image.size) > MAX_IMAGE_SIDE:
                raise ApiError(400, "VALIDATION_ERROR", "The image may be at most 4000 pixels per side.")
            image.load()
    except Image.DecompressionBombError:
        raise ApiError(400, "VALIDATION_ERROR", "The image may be at most 4000 pixels per side.") from None
    except (OSError, SyntaxError, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "The image could not be read.") from None


async def validate_upload(upload: UploadFile, max_bytes: int) -> ValidatedUpload:
    try:
        content = await upload.read(max_bytes + 1)
    finally:
        await upload.close()
    if len(content) > max_bytes:
        raise ApiError(413, "FILE_TOO_LARGE", "The upload exceeds the file size limit.")
    detected = _file_type(content)
    declared = (upload.content_type or "").partition(";")[0].strip().lower()
    if detected is None or declared != detected:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Upload a PDF, PNG or JPEG with a matching content type.")

    filename = _safe_filename(upload.filename)
    digest = sha256(content).hexdigest()
    if detected == "application/pdf":
        return ValidatedUpload("pdf", detected, filename, content, digest, _pdf_page_count(content))
    _check_image(content, detected)
    return ValidatedUpload("screenshot", detected, filename, content, digest)


class UploadBodyLimit:
    """Bound the claim request body before JSON or multipart parsing."""

    def __init__(self, app: ASGIApp, max_file_bytes: int):
        self.app = app
        self.max_body_bytes = max_file_bytes + MAX_FORM_OVERHEAD

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] != CLAIM_UPLOAD_PATH
        ):
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        length = Headers(scope=scope).get("content-length")
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 20:
                response = error_response(request, 400, "VALIDATION_ERROR", "Invalid Content-Length.")
                await response(scope, receive, send)
                return
            if int(length) > self.max_body_bytes:
                await self._reject(request, receive, send)
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_body_bytes:
                await self._reject(request, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break

        async def replay() -> Message:
            if body is None:
                return await receive()
            return take_body()

        def take_body() -> Message:
            nonlocal body
            message = {"type": "http.request", "body": bytes(body), "more_body": False}
            body = None
            return message

        await self.app(scope, replay, send)

    @staticmethod
    async def _reject(request: Request, receive: Receive, send: Send) -> None:
        response = error_response(request, 413, "FILE_TOO_LARGE", "The upload request exceeds the size limit.")
        await response(request.scope, receive, send)
