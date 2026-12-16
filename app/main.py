"""FastAPI endpoints for arithmetic on finite real numbers."""

import math
import os
from pathlib import Path
from typing import Annotated, Callable, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

VERSION_FILE = Path(__file__).resolve().parent.parent / "VERSION"


def load_version(version_file: Path = VERSION_FILE) -> str:
    """Prefer APP_VERSION when set; the packaged VERSION is the fallback."""
    version = os.getenv("APP_VERSION", "").strip() or version_file.read_text(
        encoding="utf-8"
    ).strip()
    if not version:
        raise RuntimeError("VERSION must not be empty")
    return version


app = FastAPI(title="Calculator API", version=load_version())


class Operands(BaseModel):
    model_config = ConfigDict(extra="forbid")

    a: Annotated[FiniteFloat, Field(strict=True)]
    b: Annotated[FiniteFloat, Field(strict=True)]


class EvaluationRequest(Operands):
    operation: Literal["add", "subtract", "multiply", "divide", "power"]


class CalculationResult(BaseModel):
    result: FiniteFloat


class ErrorMessage(BaseModel):
    detail: str


ARITHMETIC_ERROR = {400: {"model": ErrorMessage, "description": "Invalid arithmetic"}}


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Omit raw input: it can contain non-finite values that JSON cannot encode.
    detail = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


def finite_result(value: float) -> CalculationResult:
    if not math.isfinite(value):
        raise HTTPException(status_code=400, detail="Result must be finite")
    return CalculationResult(result=value)


@app.post("/add", responses=ARITHMETIC_ERROR)
def add(operands: Operands) -> CalculationResult:
    return finite_result(operands.a + operands.b)


@app.post("/subtract", responses=ARITHMETIC_ERROR)
def subtract(operands: Operands) -> CalculationResult:
    return finite_result(operands.a - operands.b)


@app.post("/multiply", responses=ARITHMETIC_ERROR)
def multiply(operands: Operands) -> CalculationResult:
    return finite_result(operands.a * operands.b)


@app.post("/divide", responses=ARITHMETIC_ERROR)
def divide(operands: Operands) -> CalculationResult:
    if operands.b == 0:
        raise HTTPException(status_code=400, detail="Division by zero")
    return finite_result(operands.a / operands.b)


@app.post("/power", responses=ARITHMETIC_ERROR)
def power(operands: Operands) -> CalculationResult:
    # math.pow works with real floats and rejects results outside that domain.
    try:
        value = math.pow(operands.a, operands.b)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid real power") from None
    except OverflowError:
        raise HTTPException(status_code=400, detail="Result must be finite") from None
    return finite_result(value)


OPERATIONS: dict[str, Callable[[Operands], CalculationResult]] = {
    "add": add,
    "subtract": subtract,
    "multiply": multiply,
    "divide": divide,
    "power": power,
}


@app.post("/evaluate", responses=ARITHMETIC_ERROR)
def evaluate(request: EvaluationRequest) -> CalculationResult:
    """Dispatch to a known operation without interpreting client input as code.

    Never implement this endpoint by dynamically evaluating an expression
    received from a client. The Literal field and OPERATIONS mapping below
    are the safe alternative: unknown operations are rejected with HTTP 422.
    """
    return OPERATIONS[request.operation](request)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/version")
def version() -> dict[str, str]:
    return {"version": app.version}
