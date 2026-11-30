"""Unified entry point: launch the web server (`python run.py`) or CLI (`python run.py verify ...`)."""

from __future__ import annotations

import sys

import uvicorn

from config.settings import load_settings


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "verify":
        from app.cli import run_cli

        return run_cli(sys.argv[2:])

    settings = load_settings()
    print(f"Starting VeritasGuard AI Fake News Detector on http://{settings.app_host}:{settings.app_port}")
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
        log_level=settings.log_level.lower(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
