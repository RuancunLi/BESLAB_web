from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from clouds_backend import CloudsData


def _robust_vmax(v: np.ndarray) -> float:
    v = np.asarray(v, dtype=float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return 1.0
    vmax = float(np.nanpercentile(np.abs(v), 99.0))
    if not np.isfinite(vmax) or vmax <= 0:
        vmax = float(np.nanmax(np.abs(v)))
    if not np.isfinite(vmax) or vmax <= 0:
        vmax = 1.0
    return vmax


def _sizes_from_weight(
    w: np.ndarray,
    *,
    floor: float = 0.12,
    min_size: float = 0.5,
    max_size: float = 12.0,
) -> np.ndarray:
    w = np.asarray(w, dtype=float)
    w = np.clip(w, 0.0, None)
    if w.size == 0:
        return np.array([], dtype=float)

    floor = float(np.clip(floor, 0.0, 1.0))

    wref = float(np.nanpercentile(w, 99.0))
    if not np.isfinite(wref) or wref <= 0:
        wref = 1.0

    wnorm = np.clip(w / (wref + 1e-30), 0.0, 1.0)

    # floor=0 keeps full dynamic range; higher floor lifts faint-cloud marker sizes.
    scaled = floor + (1.0 - floor) * wnorm
    size = min_size + (max_size - min_size) * scaled
    return np.clip(size, min_size, max_size)


def _axis_cube_ranges(*cloud_sets: CloudsData) -> tuple[list[float], list[float], list[float]]:
    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    zs: list[np.ndarray] = []

    for c in cloud_sets:
        xs.append(np.asarray(c.dra, dtype=float))
        ys.append(np.asarray(c.ddec, dtype=float))
        zs.append(np.asarray(c.dlos, dtype=float))

    x = np.concatenate(xs) if xs else np.array([0.0])
    y = np.concatenate(ys) if ys else np.array([0.0])
    z = np.concatenate(zs) if zs else np.array([0.0])

    x = x[np.isfinite(x)]
    y = y[np.isfinite(y)]
    z = z[np.isfinite(z)]
    if x.size == 0 or y.size == 0 or z.size == 0:
        return [-1, 1], [-1, 1], [-1, 1]

    xmin, xmax = float(np.nanmin(x)), float(np.nanmax(x))
    ymin, ymax = float(np.nanmin(y)), float(np.nanmax(y))
    zmin, zmax = float(np.nanmin(z)), float(np.nanmax(z))

    xmid = 0.5 * (xmin + xmax)
    ymid = 0.5 * (ymin + ymax)
    zmid = 0.5 * (zmin + zmax)

    half = 0.5 * max((xmax - xmin), (ymax - ymin), (zmax - zmin), 1e-9)
    pad = 1.05
    half *= pad

    return [xmid - half, xmid + half], [ymid - half, ymid + half], [zmid - half, zmid + half]


def make_figure(
    clouds_by_name: dict[str, CloudsData],
    selected: list[str],
    *,
    vmin: float | None,
    vmax: float | None,
    box_half_size: float | None,
    size_floor: float,
) -> go.Figure:
    if not selected:
        fig = go.Figure()
        fig.update_layout(title="No components selected")
        return fig

    selected_clouds = [clouds_by_name[n] for n in selected if n in clouds_by_name]
    if not selected_clouds:
        fig = go.Figure()
        fig.update_layout(title="No valid components selected")
        return fig

    all_v = np.concatenate([np.asarray(c.vlos_kms, dtype=float) for c in selected_clouds])
    auto_vmax = _robust_vmax(all_v)

    unit = selected_clouds[0].unit if selected_clouds else ""

    if vmin is None and vmax is None:
        cmin, cmax = -auto_vmax, auto_vmax
    else:
        if vmin is None and vmax is not None:
            cmin, cmax = -abs(float(vmax)), abs(float(vmax))
        elif vmax is None and vmin is not None:
            cmin, cmax = -abs(float(vmin)), abs(float(vmin))
        else:
            cmin, cmax = float(vmin), float(vmax)
            if cmin == cmax:
                cmin, cmax = cmin - 1.0, cmax + 1.0
            if cmin > cmax:
                cmin, cmax = cmax, cmin

    fig = go.Figure()

    for i, name in enumerate(selected):
        if name not in clouds_by_name:
            continue
        clouds = clouds_by_name[name]

        show_scale = i == 0
        marker = dict(
            size=_sizes_from_weight(clouds.weight, floor=size_floor),
            color=clouds.vlos_kms,
            colorscale="RdBu",
            cmin=cmin,
            cmax=cmax,
            opacity=0.85,
            line=dict(width=0),
        )
        if show_scale:
            marker["colorbar"] = dict(title="v_los (km/s)")

        fig.add_trace(
            go.Scatter3d(
                x=clouds.dra,
                y=clouds.ddec,
                z=clouds.dlos,
                mode="markers",
                marker=marker,
                name=name,
            )
        )

    if box_half_size is not None:
        L = float(box_half_size)
        if not np.isfinite(L) or L <= 0:
            xr, yr, zr = _axis_cube_ranges(*selected_clouds)
        else:
            xr, yr, zr = [-L, L], [-L, L], [-L, L]
    else:
        xr, yr, zr = _axis_cube_ranges(*selected_clouds)

    fig.update_layout(
        margin=dict(l=0, r=0, t=30, b=0),
        title="Clouds (best-fit)",
        legend=dict(orientation="h"),
        scene=dict(
            xaxis_title=f"ΔRA ({unit})",
            yaxis_title=f"ΔDec ({unit})",
            zaxis_title=f"LOS ({unit})",
            xaxis=dict(range=xr),
            yaxis=dict(range=yr),
            zaxis=dict(range=zr),
            aspectmode="cube",
        ),
    )

    return fig
