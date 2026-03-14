from __future__ import annotations

from pathlib import Path

from dash import ALL, Input, Output, State, dcc, html, no_update
import plotly.graph_objects as go

from clouds_backend import CloudsData, load_components_clouds_from_bestfit

from .defaults import DEFAULT_CONFIG, DEFAULT_CWD, DEFAULT_GRAVITY_DA_MPC, DEFAULT_NCLOUD, DEFAULT_SIZE_FLOOR, DEFAULT_WORKPLACE
from .gravity_backend import gravity_default_axislim, load_gravity_model_registry, make_error_figure, render_gravity_outputs
from .layout import build_gravity_page, build_home_page, build_model_viewer_page
from .plotting import make_figure


def register_callbacks(app, server_cache: dict[str, object]) -> None:
    @app.callback(Output("page-content", "children"), Input("url", "pathname"))
    def _route(pathname):
        p = str(pathname or "/")
        if p == "/model-viewer":
            return build_model_viewer_page()
        if p == "/gravity":
            return build_gravity_page()
        return build_home_page()

    @app.callback(
        Output("clouds-cache", "data"),
        Output("components", "options"),
        Output("components", "value"),
        Output("status", "children"),
        Input("load", "n_clicks"),
        State("config", "value"),
        State("workplace", "value"),
        State("cwd", "value"),
        State("n", "value"),
    )
    def _load_fitter_and_clouds(_n_clicks, config, workplace, cwd, n):
        if config is None:
            config = str(DEFAULT_CONFIG)
        if workplace is None:
            workplace = str(DEFAULT_WORKPLACE)
        if cwd is None:
            cwd = str(DEFAULT_CWD)

        try:
            targ, unit, clouds_by_name = load_components_clouds_from_bestfit(
                config_file=Path(str(config)),
                workplace=Path(str(workplace)),
                cwd=Path(str(cwd)),
                ncloud_plot=int(n) if n is not None else DEFAULT_NCLOUD,
            )

            names = list(clouds_by_name.keys())
            options = [{"label": nm, "value": nm} for nm in names]

            default_sel = [nm for nm in names if "nlr" in nm.lower()]
            if not default_sel:
                default_sel = names

            server_cache.clear()
            server_cache.update(
                {
                    "targ": targ,
                    "unit": unit,
                    "config": str(config),
                    "workplace": str(workplace),
                    "cwd": str(cwd),
                    "clouds_by_name": clouds_by_name,
                }
            )

            status = (
                f"Loaded target: {targ}\n"
                f"components with clouds: {len(names)}\n"
                f"unit: {unit}\n"
                f"config: {config}\n"
                f"workplace: {workplace}\n"
                f"cwd: {cwd}"
            )

            return {"loaded": True, "n_components": len(names)}, options, default_sel, status
        except Exception as e:
            server_cache.clear()
            return {"loaded": False}, [], [], f"ERROR: {e}"

    @app.callback(
        Output("graph", "figure"),
        Input("clouds-cache", "data"),
        Input("components", "value"),
        Input("vmin", "value"),
        Input("vmax", "value"),
        Input("box", "value"),
        Input("size-floor", "value"),
    )
    def _update_plot(_cache, components, vmin, vmax, box, size_floor):
        if not server_cache.get("clouds_by_name"):
            fig = go.Figure()
            fig.update_layout(title="No data loaded yet")
            return fig

        clouds_by_name: dict[str, CloudsData] = server_cache["clouds_by_name"]
        selected = list(components or [])

        return make_figure(
            clouds_by_name,
            selected,
            vmin=float(vmin) if vmin is not None else None,
            vmax=float(vmax) if vmax is not None else None,
            box_half_size=float(box) if box is not None else None,
            size_floor=(float(size_floor) if size_floor is not None else DEFAULT_SIZE_FLOOR),
        )

    @app.callback(
        Output("gravity-registry", "data"),
        Output("gravity-model", "options"),
        Output("gravity-model", "value"),
        Input("url", "pathname"),
    )
    def _init_gravity(pathname):
        if str(pathname or "") != "/gravity":
            return no_update, no_update, no_update

        try:
            reg = load_gravity_model_registry()
            options = [{"label": m, "value": m} for m in reg["models"]]
            return reg, options, reg["default_model"]
        except Exception as e:
            return None, [], None

    @app.callback(
        Output("gravity-params", "children"),
        Input("gravity-model", "value"),
        State("gravity-registry", "data"),
    )
    def _gravity_param_controls(model_name, reg):
        if not model_name or not reg:
            return html.Div("No model selected.")

        order = list((reg.get("param_order", {}) or {}).get(model_name, []))
        ranges = (reg.get("model_ranges", {}) or {}).get(model_name, {})
        blocks = []
        for pname in order:
            row = ranges.get(pname, [0.0, -1.0, 1.0, 0.05, 1])
            init, vmin, vmax, step = float(row[0]), float(row[1]), float(row[2]), float(row[3])
            blocks.append(
                html.Div(
                    style={"marginBottom": "10px", "padding": "8px", "border": "1px solid #eee", "borderRadius": "8px"},
                    children=[
                        html.Div(
                            style={"display": "flex", "justifyContent": "space-between", "fontSize": "13px"},
                            children=[
                                html.B(pname),
                                html.Span(f"{init:.4g}  [{vmin:.3g}, {vmax:.3g}]"),
                            ],
                        ),
                        dcc.Slider(
                            id={"type": "gravity-param-slider", "name": pname},
                            min=vmin,
                            max=vmax,
                            step=max(step, 1e-6),
                            value=init,
                            tooltip={"placement": "bottom", "always_visible": False},
                        ),
                    ],
                )
            )
        return html.Div(style={"display": "grid", "gridTemplateColumns": "repeat(auto-fit, minmax(260px, 1fr))", "gap": "8px"}, children=blocks)

    @app.callback(
        Output("gravity-axislim", "value"),
        Input("gravity-model", "value"),
        Input("gravity-bu", "value"),
        Input("gravity-bv", "value"),
        Input("gravity-da", "value"),
        State("gravity-registry", "data"),
    )
    def _gravity_init_axislim(model_name, bu, bv, da_mpc, reg):
        if not model_name or not reg:
            return no_update

        try:
            order = list((reg.get("param_order", {}) or {}).get(model_name, []))
            ranges = (reg.get("model_ranges", {}) or {}).get(model_name, {})
            pardict = {}
            for pname in order:
                row = ranges.get(pname, [0.0, -1.0, 1.0, 0.05, 1])
                pardict[pname] = float(row[0])
            return float(
                gravity_default_axislim(
                    model_name,
                    pardict,
                    bu=float(bu) if bu is not None else -107.0,
                    bv=float(bv) if bv is not None else 66.0,
                    da_mpc=float(da_mpc) if da_mpc is not None else DEFAULT_GRAVITY_DA_MPC,
                )
            )
        except Exception:
            return 2.0

    @app.callback(
        Output("gravity-cloud-graph", "figure"),
        Output("gravity-specdfva-graph", "figure"),
        Input("gravity-model", "value"),
        Input({"type": "gravity-param-slider", "name": ALL}, "value"),
        Input("gravity-axislim", "value"),
        Input("gravity-vmax", "value"),
        Input("gravity-bu", "value"),
        Input("gravity-bv", "value"),
        Input("gravity-da", "value"),
        State({"type": "gravity-param-slider", "name": ALL}, "id"),
        State("gravity-registry", "data"),
    )
    def _gravity_render(model_name, slider_values, axislim, vmax, bu, bv, da_mpc, slider_ids, reg):
        if not model_name or not reg:
            fig = make_error_figure("Select a model to start.")
            return fig, fig

        try:
            order = list((reg.get("param_order", {}) or {}).get(model_name, []))
            ranges = (reg.get("model_ranges", {}) or {}).get(model_name, {})

            values_by_name: dict[str, float] = {}
            for sid, sval in zip(slider_ids or [], slider_values or []):
                if isinstance(sid, dict) and "name" in sid and sval is not None:
                    values_by_name[str(sid["name"])] = float(sval)

            pardict: dict[str, float] = {}
            for pname in order:
                if pname in values_by_name:
                    pardict[pname] = float(values_by_name[pname])
                else:
                    row = ranges.get(pname, [0.0, -1.0, 1.0, 0.05, 1])
                    pardict[pname] = float(row[0])

            return render_gravity_outputs(
                model_name,
                pardict,
                axislim=float(axislim) if axislim is not None else None,
                vlos_vmax=float(vmax) if vmax is not None else None,
                bu=float(bu) if bu is not None else -107.0,
                bv=float(bv) if bv is not None else 66.0,
                da_mpc=float(da_mpc) if da_mpc is not None else DEFAULT_GRAVITY_DA_MPC,
            )
        except Exception as e:
            fig = make_error_figure(f"GRAVITY render failed: {e}")
            return fig, fig
