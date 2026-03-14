#!/usr/bin/env python3

from __future__ import annotations

try:
    from dash import Dash
except Exception as e:  # pragma: no cover
    raise SystemExit(
        "Missing dependency 'dash'. Install with: pip install dash plotly\n"
        f"Original error: {e}"
    )

from src.callbacks import register_callbacks
from src.layout import build_app_layout


app = Dash(__name__, suppress_callback_exceptions=True)
app.title = "BESLAB clouds viewer"
app.layout = build_app_layout()


# Server-side cache for cloud arrays (avoid sending big arrays to browser).
_SERVER_CACHE: dict[str, object] = {}
register_callbacks(app, _SERVER_CACHE)


def main():
    # Dash>=3 uses app.run(); older versions used app.run_server().
    run = getattr(app, "run", None)
    if callable(run):
        run(host="127.0.0.1", port=8050, debug=True)
    else:  # pragma: no cover
        app.run_server(host="127.0.0.1", port=8050, debug=True)


if __name__ == "__main__":
    main()
