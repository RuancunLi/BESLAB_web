from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .defaults import (
    DEFAULT_GRAVITY_LINEWAVE,
    DEFAULT_GRAVITY_NWAVE,
    DEFAULT_GRAVITY_OVERSAMPLE,
    DEFAULT_GRAVITY_VINST_KMS,
    DEFAULT_GRAVITY_WAVE_MAX,
    DEFAULT_GRAVITY_WAVE_MIN,
)

_BESLAB_CACHE: dict[str, Any] = {}
_ENGINE_CACHE: dict[str, Any] = {}
_FIXED_LOG_LINE_FLUX = 0.1


def _beslab_src_candidates() -> list[Path]:
    cands: list[Path] = []
    if os.environ.get("BESLAB_SRC"):
        cands.append(Path(os.environ["BESLAB_SRC"]).expanduser())
    cands.append((Path(__file__).resolve().parents[2] / "BESLAB" / "src").resolve())
    cands.append(Path("/Users/liruancun/Works/GitHub/BESLAB/src"))
    return cands


def _import_beslab() -> dict[str, Any]:
    if _BESLAB_CACHE:
        return _BESLAB_CACHE

    for p in _beslab_src_candidates():
        if p.exists() and str(p) not in sys.path:
            sys.path.insert(0, str(p))

    from beslab import BLRmodels
    from beslab import BesData, SpectrumData, DifferentialPhaseData, VisibilityAmplitudeData
    from beslab.fitter import beslabfitter
    from beslab.besutils import AllBESmodels, BESmodelParameter, group_config_entries, parse_config_file

    _BESLAB_CACHE.update(
        {
            "BLRmodels": BLRmodels,
            "BesData": BesData,
            "SpectrumData": SpectrumData,
            "DifferentialPhaseData": DifferentialPhaseData,
            "VisibilityAmplitudeData": VisibilityAmplitudeData,
            "beslabfitter": beslabfitter,
            "AllBESmodels": list(AllBESmodels),
            "BESmodelParameter": dict(BESmodelParameter),
            "group_config_entries": group_config_entries,
            "parse_config_file": parse_config_file,
        }
    )
    return _BESLAB_CACHE


def _normalize_model_name(v: Any) -> str:
    return str(v).strip().strip('"\'').lower()


def _infer_param_row(name: str) -> list[float | int]:
    n = str(name)
    if n in {"Y0", "Z0"}:
        return [0.0, -5.0, 5.0, 0.02, 1]
    if n in {"theta_i", "theta_o", "theta_min", "theta_max"}:
        return [45.0, 0.0, 90.0, 0.5, 1]
    if n == "PA":
        return [90.0, 0.0, 360.0, 1.0, 1]
    if n.startswith("logR"):
        return [0.5, -2.0, 5.0, 0.05, 1]
    if n == "logMBH":
        return [8.0, 6.0, 11.0, 0.05, 1]
    if n == "logA":
        return [8.0, 3.0, 14.0, 0.1, 1]
    if n.startswith("log"):
        return [0.0, -8.0, 4.0, 0.05, 1]
    if n in {"beta", "gamma", "gamma_rot", "alpha"}:
        return [0.0, -2.0, 2.0, 0.05, 1]
    if n in {"kappa"}:
        return [0.1, -0.5, 2.0, 0.02, 1]
    if n in {"xi", "F", "fellip", "fflow"}:
        return [0.5, 0.0, 1.0, 0.02, 1]
    if n in {"n"}:
        return [1.5, 0.3, 6.0, 0.05, 1]
    if n in {"h", "arin", "arout", "r0", "rt"}:
        return [0.2, 0.0, 3.0, 0.02, 1]
    if n in {"v0", "v_in", "v_rotin", "vc", "V_turb", "vgamma"}:
        return [300.0, -500.0, 8000.0, 10.0, 1]
    if n in {"phi_1", "theta_e"}:
        return [0.0, -180.0, 180.0, 1.0, 1]
    if n in {"a_1", "emisivity2mass"}:
        return [1.0, 0.0, 3.0, 0.05, 1]
    return [0.0, -5.0, 5.0, 0.05, 1]


def _read_ranges_from_allmodels(lyric_file: Path) -> dict[str, dict[str, list[float | int]]]:
    m = _import_beslab()
    parse_config_file = m["parse_config_file"]
    group_config_entries = m["group_config_entries"]

    if not lyric_file.exists():
        return {}

    cfg = parse_config_file(lyric_file)
    grouped = group_config_entries(cfg)
    out: dict[str, dict[str, list[float | int]]] = {}

    for _label, entries in (grouped.get("M", {}) or {}).items():
        model_name = _normalize_model_name(entries.get(1, ""))
        table = entries.get(2, None)
        if not model_name or not isinstance(table, (list, tuple)):
            continue

        param_names = m["BESmodelParameter"].get(model_name, [])
        if len(param_names) != len(table):
            continue

        row_map: dict[str, list[float | int]] = {}
        for pname, row in zip(param_names, table):
            if isinstance(row, (list, tuple)) and len(row) == 5:
                try:
                    row_map[pname] = [float(row[0]), float(row[1]), float(row[2]), float(row[3]), int(row[4])]
                except Exception:
                    row_map[pname] = _infer_param_row(pname)
            else:
                row_map[pname] = _infer_param_row(pname)
        out[model_name] = row_map

    return out


def load_gravity_model_registry() -> dict[str, Any]:
    m = _import_beslab()
    all_models: list[str] = list(m["AllBESmodels"])
    schema_map: dict[str, list[str]] = dict(m["BESmodelParameter"])

    lyric = (Path(__file__).resolve().parents[2] / "BESLAB" / "example" / "allmodels.lyric").resolve()
    from_lyric = _read_ranges_from_allmodels(lyric)

    model_ranges: dict[str, dict[str, list[float | int]]] = {}

    caramel_rows = from_lyric.get("caramel", {})
    for model in all_models:
        names = list(schema_map.get(model, []))
        rows = dict(from_lyric.get(model, {}))

        if model == "gammadisk" and not rows:
            rows = dict(caramel_rows)

        for pname in names:
            if pname not in rows:
                rows[pname] = _infer_param_row(pname)

        model_ranges[model] = rows

    return {
        "models": all_models,
        "default_model": "caramel" if "caramel" in all_models else all_models[0],
        "param_order": schema_map,
        "model_ranges": model_ranges,
        "allmodels_path": str(lyric),
        "loaded_from_lyric": lyric.exists(),
    }


def _mock_uv(*, bu0: float = -107.0, bv0: float = 66.0) -> tuple[np.ndarray, np.ndarray]:
    # 6 baselines in meters for a GRAVITY-like layout.
    bu = np.array([float(bu0), 95.0, 75.0, -110.0, -80.0, 60.0], dtype=float)
    bv = np.array([float(bv0), -70.0, 90.0, 40.0, -95.0, 115.0], dtype=float)
    return bu, bv


def _build_mock_besdata(
    linewave: float = DEFAULT_GRAVITY_LINEWAVE,
    *,
    bu0: float = -107.0,
    bv0: float = 66.0,
) -> Any:
    m = _import_beslab()
    BLRmodels = m["BLRmodels"]
    BesData = m["BesData"]
    SpectrumData = m["SpectrumData"]
    DifferentialPhaseData = m["DifferentialPhaseData"]
    VisibilityAmplitudeData = m["VisibilityAmplitudeData"]

    wave = np.linspace(DEFAULT_GRAVITY_WAVE_MIN, DEFAULT_GRAVITY_WAVE_MAX, DEFAULT_GRAVITY_NWAVE)
    Bu, Bv = _mock_uv(bu0=bu0, bv0=bv0)
    nw = int(wave.size)
    nb = int(Bu.size)

    spec = SpectrumData(
        wave=BLRmodels.jnp.asarray(wave),
        flux=BLRmodels.jnp.ones((nw,), dtype=BLRmodels.jnp.float32),
        error=BLRmodels.jnp.ones((nw,), dtype=BLRmodels.jnp.float32) * 0.02,
        line_names=("Paa",),
        rest_waves=(float(linewave),),
        linewaves=(float(linewave),),
        line_name="Paa",
        rest_wave=BLRmodels.jnp.asarray(float(linewave)),
        wavecenter=BLRmodels.jnp.asarray(float(linewave)),
        sigma_v_kms=BLRmodels.jnp.asarray(float(DEFAULT_GRAVITY_VINST_KMS)),
        nbins=int(nw),
        oversample=int(DEFAULT_GRAVITY_OVERSAMPLE),
    )

    df = DifferentialPhaseData(
        vis_wave=BLRmodels.jnp.asarray(wave),
        vis_vphi=BLRmodels.jnp.zeros((nb, nw), dtype=BLRmodels.jnp.float32),
        vis_vphie=BLRmodels.jnp.ones((nb, nw), dtype=BLRmodels.jnp.float32),
        Bu=BLRmodels.jnp.asarray(Bu),
        Bv=BLRmodels.jnp.asarray(Bv),
        line_names=("Paa",),
        rest_waves=(float(linewave),),
        linewaves=(float(linewave),),
        line_name="Paa",
        rest_wave=BLRmodels.jnp.asarray(float(linewave)),
        wavecenter=BLRmodels.jnp.asarray(float(linewave)),
        v_inst_kms=float(DEFAULT_GRAVITY_VINST_KMS),
        nbins=int(nw),
        oversample=int(DEFAULT_GRAVITY_OVERSAMPLE),
    )

    va = VisibilityAmplitudeData(
        vis_wave=BLRmodels.jnp.asarray(wave),
        vis_vamp=BLRmodels.jnp.ones((nb, nw), dtype=BLRmodels.jnp.float32),
        vis_vampe=BLRmodels.jnp.ones((nb, nw), dtype=BLRmodels.jnp.float32) * 0.02,
        Bu=BLRmodels.jnp.asarray(Bu),
        Bv=BLRmodels.jnp.asarray(Bv),
        line_names=("Paa",),
        rest_waves=(float(linewave),),
        linewaves=(float(linewave),),
        line_name="Paa",
        rest_wave=BLRmodels.jnp.asarray(float(linewave)),
        wavecenter=BLRmodels.jnp.asarray(float(linewave)),
        v_inst_kms=float(DEFAULT_GRAVITY_VINST_KMS),
        nbins=int(nw),
        oversample=int(DEFAULT_GRAVITY_OVERSAMPLE),
    )

    data = BesData(
        target_name="GRAVITY_MOCK",
        redshift=0.0,
        spectra={"spec": spec},
        diffphases={"df": df},
        visamps={"va": va},
        fitMode="beslab",
    )
    return data


def _build_model_instance(model_type: str, ncloud: int = 20000) -> Any:
    m = _import_beslab()
    BLRmodels = m["BLRmodels"]
    model_type = _normalize_model_name(model_type)

    ctor_map = {
        "caramel": BLRmodels.Caramel,
        "gammadisk": BLRmodels.GammaDisk,
        "gammadiskwof": BLRmodels.GammaDiskwOF,
        "sersicdisk": BLRmodels.SersicDisk,
        "sersicoutflow": BLRmodels.SersicOutflow,
        "asymmetricoutflow": BLRmodels.AsymmetricOutflow,
        "rotatingoutflow": BLRmodels.RotatingOutflow,
        "sersicspher": BLRmodels.SersicSpher,
        "sersictorus": BLRmodels.SersicTorus,
        "physicaltorus": BLRmodels.PhysicalTorus,
    }
    if model_type not in ctor_map:
        raise ValueError(f"Unsupported model type: {model_type}")

    clouds = ctor_map[model_type](Ncloud=int(ncloud))
    blr = BLRmodels.BroadLineRegion(clouds, bins=300, name=model_type.upper())
    return blr


def _ensure_engine(model_type: str, param_names: list[str], *, bu: float, bv: float, da_mpc: float) -> dict[str, Any]:
    model_type = _normalize_model_name(model_type)
    da_mpc = float(da_mpc)
    if not np.isfinite(da_mpc) or da_mpc <= 0:
        da_mpc = 1600.0
    key = (model_type, float(bu), float(bv), da_mpc)
    cached = _ENGINE_CACHE.get(key)
    if cached is not None:
        return cached

    m = _import_beslab()
    beslabfitter = m["beslabfitter"]

    blr = _build_model_instance(model_type)
    blr._beslab_param_names = list(param_names)
    blr._beslab_suffix = ""

    data = _build_mock_besdata(linewave=DEFAULT_GRAVITY_LINEWAVE, bu0=float(bu), bv0=float(bv))
    data.model_initialization([blr])

    fitter = beslabfitter(
        data=data,
        model_list=[blr],
        fitMode="beslab",
        cmodel=None,
        distance_pc=da_mpc * 1e6,
    )

    state = {"fitter": fitter, "blr": blr}
    _ENGINE_CACHE[key] = state
    return state


def _robust_vmax(v: np.ndarray) -> float:
    vv = np.asarray(v, dtype=float)
    vv = vv[np.isfinite(vv)]
    if vv.size == 0:
        return 1.0
    vmax = float(np.nanpercentile(np.abs(vv), 99.0))
    if not np.isfinite(vmax) or vmax <= 0:
        vmax = float(np.nanmax(np.abs(vv)))
    if not np.isfinite(vmax) or vmax <= 0:
        vmax = 1.0
    return vmax


def _extract_clouds_yz_vlos(blr: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    clouds = getattr(blr, "clouds", None)
    if clouds is None:
        return np.array([0.0]), np.array([0.0]), np.array([0.0])

    dyn6d = np.asarray(getattr(clouds, "dyn6d", np.zeros((6, 1))), dtype=float)
    if dyn6d.ndim != 2 or dyn6d.shape[0] < 4:
        return np.array([0.0]), np.array([0.0]), np.array([0.0])

    y = np.asarray(dyn6d[1], dtype=float)
    z = np.asarray(dyn6d[2], dtype=float)
    vlos = np.asarray(dyn6d[3], dtype=float)

    good = np.isfinite(y) & np.isfinite(z) & np.isfinite(vlos)
    if hasattr(clouds, "bad_clouds"):
        try:
            good &= ~np.asarray(clouds.bad_clouds)
        except Exception:
            pass

    y = y[good]
    z = z[good]
    vlos = vlos[good]
    if y.size == 0:
        return np.array([0.0]), np.array([0.0]), np.array([0.0])
    return y, z, vlos


def _default_axislim_from_clouds_rs(blr: Any) -> float:
    clouds = getattr(blr, "clouds", None)
    if clouds is None:
        return 1.0

    rs = np.asarray(getattr(clouds, "clouds_rs", np.array([])), dtype=float).ravel()
    rs = rs[np.isfinite(rs)]
    if rs.size == 0:
        return 1.0

    med = float(np.nanmedian(rs))
    if not np.isfinite(med) or med <= 0:
        return 1.0

    return 2.0 * med


def gravity_default_axislim(
    model_type: str,
    pardict: dict[str, float],
    *,
    bu: float = -107.0,
    bv: float = 66.0,
    da_mpc: float = 1600.0,
) -> float:
    reg = load_gravity_model_registry()
    model_type = _normalize_model_name(model_type)
    param_names = reg["param_order"][model_type]

    st = _ensure_engine(model_type, param_names, bu=bu, bv=bv, da_mpc=da_mpc)
    blr = st["blr"]

    local_pars = {k: float(pardict[k]) for k in param_names if k in pardict}
    blr.updates(local_pars)
    return _default_axislim_from_clouds_rs(blr)


def _make_cloud_figure(y: np.ndarray, z: np.ndarray, vlos: np.ndarray, *, axislim: float, vlos_vmax: float | None) -> go.Figure:
    if not np.isfinite(axislim) or axislim <= 0:
        axislim = max(float(np.nanmax(np.abs(np.r_[y, z]))) if y.size > 0 else 1.0, 1e-3)
    vmax = float(vlos_vmax) if vlos_vmax is not None and np.isfinite(vlos_vmax) and vlos_vmax > 0 else _robust_vmax(vlos)

    fig = go.Figure()
    fig.add_trace(
        go.Scattergl(
            x=y,
            y=z,
            mode="markers",
            name="clouds",
            marker=dict(
                size=4,
                color=vlos,
                colorscale="RdBu",
                cmin=-vmax,
                cmax=vmax,
                opacity=0.85,
                colorbar=dict(title="v_los (km/s)"),
            ),
        )
    )

    fig.update_layout(
        margin=dict(l=40, r=15, t=10, b=40),
        xaxis=dict(title="y", range=[-axislim, axislim]),
        yaxis=dict(title="z", range=[axislim, -axislim], scaleanchor="x", scaleratio=1.0),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0.0),
    )
    return fig


def _make_observable_figure(wave: np.ndarray, spec: np.ndarray, df_line: np.ndarray, va_line: np.ndarray) -> go.Figure:
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06)

    fig.add_trace(go.Scatter(x=wave, y=spec, mode="lines", name="Spectrum"), row=1, col=1)
    fig.add_trace(go.Scatter(x=wave, y=df_line, mode="lines", name="DF"), row=2, col=1)
    fig.add_trace(go.Scatter(x=wave, y=va_line, mode="lines", name="VA"), row=3, col=1)

    fig.update_yaxes(title_text="Flux", row=1, col=1)
    fig.update_yaxes(title_text="DF [deg]", row=2, col=1)
    fig.update_yaxes(title_text="VA", row=3, col=1)
    fig.update_xaxes(title_text="wave [micron]", row=3, col=1)
    fig.update_layout(
        margin=dict(l=50, r=15, t=10, b=40),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0.0),
    )
    return fig


def render_gravity_outputs(
    model_type: str,
    pardict: dict[str, float],
    *,
    line_name: str = "Paa",
    axislim: float | None = None,
    vlos_vmax: float | None = None,
    bu: float = -107.0,
    bv: float = 66.0,
    da_mpc: float = 1600.0,
) -> tuple[go.Figure, go.Figure]:
    reg = load_gravity_model_registry()
    model_type = _normalize_model_name(model_type)
    param_names = reg["param_order"][model_type]

    st = _ensure_engine(model_type, param_names, bu=bu, bv=bv, da_mpc=da_mpc)
    fitter = st["fitter"]
    blr = st["blr"]

    local_pars = {k: float(pardict[k]) for k in param_names if k in pardict}
    blr.updates(local_pars)

    call_pars = dict(local_pars)
    call_pars[f"logFlux_{line_name}"] = _FIXED_LOG_LINE_FLUX
    call_pars[f"logFlux_{line_name}_{blr.name}"] = _FIXED_LOG_LINE_FLUX

    # Use convolved/smoothed outputs produced inside beslabfitter.cal_model.
    fitter.cal_model(call_pars)

    wave = np.asarray(fitter._spec.wave, dtype=float).ravel()
    spec = np.asarray(fitter._spec.modelspec, dtype=float).ravel()

    df = np.asarray(fitter._df.model_vphi, dtype=float)
    va = np.asarray(fitter._va.model_vamp, dtype=float)

    b = 0
    if df.ndim == 2:
        df_line = df[b, :]
    else:
        df_line = df.ravel()

    if va.ndim == 2:
        va_line = va[b, :]
    else:
        va_line = va.ravel()

    y, z, vlos = _extract_clouds_yz_vlos(blr)
    if axislim is None:
        axislim_use = _default_axislim_from_clouds_rs(blr)
    else:
        axislim_use = float(axislim)
    cloud_fig = _make_cloud_figure(y, z, vlos, axislim=axislim_use, vlos_vmax=vlos_vmax)
    obs_fig = _make_observable_figure(wave, spec, df_line, va_line)
    return cloud_fig, obs_fig


def make_error_figure(message: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(title=str(message))
    return fig
