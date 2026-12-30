# app/presentation/api/payloads.py
"""Lectura de cuerpos que pueden llegar en JSON o en multipart/form-data.
Ambos caminos pasan por el mismo esquema Pydantic, así un dato inválido
siempre responde 422 y nunca un error 500."""

from json import JSONDecodeError
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ValidationError
from starlette.datastructures import UploadFile

from app.domain.entities.uploaded_file import UploadedFile


async def read_changes(
    request: Request, schema: type[BaseModel], file_field: str
) -> tuple[dict[str, Any], UploadedFile | None]:
    """Devuelve los campos enviados (ya validados) y el archivo, si vino uno."""
    archivo: UploadedFile | None = None

    if request.headers.get("content-type", "").startswith("multipart/form-data"):
        form = await request.form()
        # En un formulario, un campo vacío significa "sin cambios".
        data: Any = {k: v for k, v in form.items() if k != file_field and v != ""}
        subido = form.get(file_field)
        if isinstance(subido, UploadFile):
            archivo = UploadedFile(
                filename=subido.filename or "",
                content_type=subido.content_type or "",
                content=await subido.read(),
            )
    else:
        try:
            data = await request.json()
        except JSONDecodeError as exc:
            raise RequestValidationError(
                [{"type": "json_invalid", "loc": ("body",), "msg": "JSON decode error"}]
            ) from exc

    try:
        validado = schema.model_validate(data)
    except ValidationError as exc:
        errores = exc.errors(include_url=False, include_context=False, include_input=False)
        raise RequestValidationError(
            [{**e, "loc": ("body", *e["loc"])} for e in errores]
        ) from exc

    return validado.model_dump(exclude_unset=True, exclude_none=True), archivo


def request_body_docs(schema: type[BaseModel], file_field: str) -> dict[str, Any]:
    """Describe en OpenAPI los dos formatos aceptados, para que Swagger UI
    muestre los campos aunque el endpoint lea el `Request` directamente."""
    json_schema = schema.model_json_schema()
    form_schema = {
        "type": "object",
        "properties": {
            **{
                nombre: {"type": next(o["type"] for o in prop["anyOf"] if o["type"] != "null")}
                for nombre, prop in json_schema["properties"].items()
            },
            file_field: {"type": "string", "format": "binary"},
        },
    }
    return {
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": json_schema},
                "multipart/form-data": {"schema": form_schema},
            },
        }
    }
