"""
backend/api/deps.py

Shared, expensive singletons (Pipeline, Generator) built once during the app
lifespan and stored on app.state. Routes access them via FastAPI dependencies,
so handlers stay testable (a test can override these) and nothing is built at
import time.
"""

from __future__ import annotations

from fastapi import Request

from api.limits import ChatGate
from core.generate import Generator
from core.pipeline import Pipeline


def get_pipeline(request: Request) -> Pipeline:
    return request.app.state.pipeline


def get_generator(request: Request) -> Generator:
    return request.app.state.generator


def get_gate(request: Request) -> ChatGate:
    """Kill switch + rate limits + daily budget (api/limits.py). Built in
    create_app (not the lifespan) so the gate exists even when tests skip it."""
    return request.app.state.gate
