from __future__ import annotations

from dash import dcc, html

from .defaults import (
    DEFAULT_CONFIG,
    DEFAULT_CWD,
    DEFAULT_GRAVITY_DA_MPC,
    DEFAULT_NCLOUD,
    DEFAULT_SIZE_FLOOR,
    DEFAULT_WORKPLACE,
)


def _nav_link(text: str, href: str, *, bg: str) -> dcc.Link:
    return dcc.Link(
        text,
        href=href,
        style={
            "display": "inline-block",
            "padding": "14px 22px",
            "borderRadius": "10px",
            "background": bg,
            "color": "white",
            "textDecoration": "none",
            "fontWeight": "600",
            "fontSize": "18px",
            "minWidth": "220px",
            "textAlign": "center",
        },
    )


def build_home_page() -> html.Div:
    return html.Div(
        style={"maxWidth": "900px", "margin": "40px auto", "fontFamily": "sans-serif"},
        children=[
            html.H1("BESLAB Tool Set"),
            html.P("Choose a tool:"),
            html.Div(
                style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginTop": "14px"},
                children=[
                    _nav_link("Model viewer", "/model-viewer", bg="#0f766e"),
                    _nav_link("GRAVITY", "/gravity", bg="#1d4ed8"),
                ],
            ),
        ],
    )


def build_model_viewer_page() -> html.Div:
    return html.Div(
        style={"maxWidth": "1100px", "margin": "24px auto", "fontFamily": "sans-serif"},
        children=[
            dcc.Link("<- Back", href="/", style={"textDecoration": "none", "fontWeight": "600"}),
            html.H2("BESLAB clouds (interactive 3D)"),
            html.Div(
                style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "12px"},
                children=[
                    html.Div(
                        children=[
                            html.Label(".lyric config file"),
                            dcc.Input(
                                id="config",
                                type="text",
                                value=str(DEFAULT_CONFIG),
                                style={"width": "100%"},
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("workplace directory"),
                            dcc.Input(
                                id="workplace",
                                type="text",
                                value=str(DEFAULT_WORKPLACE),
                                style={"width": "100%"},
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("working directory (os.chdir)"),
                            dcc.Input(
                                id="cwd",
                                type="text",
                                value=str(DEFAULT_CWD),
                                style={"width": "100%"},
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("n clouds (subsample)"),
                            dcc.Input(
                                id="n",
                                type="number",
                                value=DEFAULT_NCLOUD,
                                style={"width": "100%"},
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("components (multi-select)"),
                            dcc.Checklist(
                                id="components",
                                options=[],
                                value=[],
                                inline=True,
                                inputStyle={"marginRight": "6px", "marginLeft": "12px"},
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("vmin (km/s)"),
                            dcc.Input(id="vmin", type="number", value=None, style={"width": "100%"}),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("vmax (km/s)"),
                            dcc.Input(id="vmax", type="number", value=None, style={"width": "100%"}),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("cube half-size L (same unit as axes): limits = [-L, L]"),
                            dcc.Input(id="box", type="number", value=None, style={"width": "100%"}),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("cloud-size floor [0,1] (minimum marker fraction)"),
                            dcc.Input(
                                id="size-floor",
                                type="number",
                                value=DEFAULT_SIZE_FLOOR,
                                min=0,
                                max=1,
                                step=0.05,
                                style={"width": "100%"},
                            ),
                        ]
                    ),
                    html.Div(
                        style={"display": "flex", "alignItems": "end", "gap": "12px"},
                        children=[
                            html.Button("Load / Refresh", id="load", n_clicks=0),
                            html.Div(id="status", style={"whiteSpace": "pre-wrap"}),
                        ],
                    ),
                ],
            ),
            dcc.Store(id="clouds-cache"),
            dcc.Loading(
                children=[dcc.Graph(id="graph", style={"height": "78vh"})],
                type="default",
            ),
            html.Div(
                style={"fontSize": "13px", "color": "#555"},
                children=["Tip: drag to rotate, scroll to zoom, double-click to reset view."],
            ),
        ],
    )


def build_gravity_page() -> html.Div:
    return html.Div(
        style={"maxWidth": "1200px", "margin": "24px auto", "fontFamily": "sans-serif"},
        children=[
            dcc.Link("<- Back", href="/", style={"textDecoration": "none", "fontWeight": "600"}),
            html.H2("GRAVITY Interactive Model Explorer"),
            html.Div(
                style={"border": "1px solid #ddd", "borderRadius": "10px", "padding": "12px", "marginBottom": "12px"},
                children=[
                    html.Div(
                        style={"display": "grid", "gridTemplateColumns": "220px 130px 130px 130px 130px 130px", "gap": "12px", "alignItems": "end"},
                        children=[
                            html.Div(children=[html.Label("Model"), dcc.Dropdown(id="gravity-model", options=[], value=None, clearable=False)]),
                            html.Div(children=[html.Label("Cloud axislim"), dcc.Input(id="gravity-axislim", type="number", value=2.0, min=0.01, step=0.05, style={"width": "100%"})]),
                            html.Div(children=[html.Label("Cloud |v_los| vmax"), dcc.Input(id="gravity-vmax", type="number", value=3000.0, min=1.0, step=10.0, style={"width": "100%"})]),
                            html.Div(children=[html.Label("Bu [m]"), dcc.Input(id="gravity-bu", type="number", value=-107.0, step=1.0, style={"width": "100%"})]),
                            html.Div(children=[html.Label("Bv [m]"), dcc.Input(id="gravity-bv", type="number", value=66.0, step=1.0, style={"width": "100%"})]),
                            html.Div(children=[html.Label("DA [Mpc]"), dcc.Input(id="gravity-da", type="number", value=DEFAULT_GRAVITY_DA_MPC, min=1.0, step=10.0, style={"width": "100%"})]),
                        ]
                    )
                ],
            ),
            html.Div(id="gravity-params", style={"border": "1px solid #ddd", "borderRadius": "10px", "padding": "12px", "marginBottom": "12px"}),
            html.Div(
                style={"display": "flex", "gap": "14px", "alignItems": "stretch"},
                children=[
                    html.Div(
                        style={"flex": "0 0 40%"},
                        children=[
                            dcc.Loading(children=[dcc.Graph(id="gravity-cloud-graph", style={"height": "74vh"})], type="default")
                        ],
                    ),
                    html.Div(
                        style={"flex": "0 0 60%"},
                        children=[
                            dcc.Loading(children=[dcc.Graph(id="gravity-specdfva-graph", style={"height": "74vh"})], type="default")
                        ],
                    ),
                ],
            ),
            dcc.Store(id="gravity-registry"),
        ],
    )


def build_app_layout() -> html.Div:
    return html.Div(
        children=[
            dcc.Location(id="url", refresh=False),
            html.Div(id="page-content"),
        ]
    )


def build_layout() -> html.Div:
    # Backward compatibility alias.
    return build_app_layout()
