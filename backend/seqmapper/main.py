"""Entry point: serves the API and, once built, the React UI on 127.0.0.1."""
from __future__ import annotations

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import router

import sys

# the built page: beside the code when packaged (EasyMapper.exe), else frontend/dist in the repository
UI_DIST = (Path(sys._MEIPASS) / "frontend_dist" if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parents[2] / "frontend" / "dist")


def create_app() -> FastAPI:
    app = FastAPI(title="EasyMapper")
    app.include_router(router)

    @app.exception_handler(Exception)
    async def failed(request: Request, exc: Exception) -> JSONResponse:
        # the sequence and layout go into the log above the traceback, and to the page with the error itself
        from .api import error_context
        try:
            context = error_context(request.url.path)
        except Exception as e:                  # never let the report itself hide the real error
            context = f"(context unavailable: {e!r})"
        print(f"ERROR while working on:\n{context}\n{type(exc).__name__}: {exc}", flush=True)
        return JSONResponse({"detail": f"{type(exc).__name__}: {exc}\n\n{context}"}, status_code=500)
    if UI_DIST.is_dir():
        app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")
    return app


app = create_app()


def run() -> None:
    # Bound to loopback on purpose: the API reads and writes arbitrary local paths.
    port = int(os.environ.get("SEQMAPPER_PORT", "8765"))
    uvicorn.run("seqmapper.main:app", host="127.0.0.1", port=port)


if __name__ == "__main__":
    run()
