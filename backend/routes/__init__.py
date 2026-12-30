"""Shared OpenAPI declarations for the versioned routers."""
from http import HTTPStatus
from ..schemas.common import ErrorResponse


def errors(*codes):
    return {code: {"model": ErrorResponse, "description": HTTPStatus(code).phrase}
            for code in (*codes, 401, 429, 500)}


BINARY = {"schema": {"type": "string", "format": "binary"}}
PREVIEW = {200: {"description": "Original file for its owning session", "content": {
    "application/pdf": BINARY,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": BINARY
}}, **errors(403, 404, 422)}
