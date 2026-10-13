"""Module-local M03 composition; global Layer 1 activation remains disabled."""

from __future__ import annotations

from dataclasses import dataclass

from celery import Celery
from fastapi import FastAPI

from .api import router
from .workers import register_maintenance_tasks, register_run_tasks


@dataclass(frozen=True, slots=True)
class M03Composition:
    api: FastAPI
    celery: Celery


def build_module_local_app() -> FastAPI:
    app = FastAPI(title="L1-M03 module-local API", version="1.0.0")
    app.include_router(router, prefix="/api/v1")
    return app


def build_module_local_composition(celery: Celery) -> M03Composition:
    return M03Composition(build_module_local_app(), celery)


__all__ = [
    "M03Composition",
    "build_module_local_app",
    "build_module_local_composition",
    "register_maintenance_tasks",
    "register_run_tasks",
]
