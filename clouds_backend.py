from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np


# Make BESLAB importable even if not installed as a package.
# Priority:
# 1) env var BESLAB_SRC
# 2) default absolute path (same as your scripts)
# 3) relative to this repo (../BESLAB/src)
_BESLAB_SRC_CANDIDATES: list[Path] = []
if os.environ.get("BESLAB_SRC"):
    _BESLAB_SRC_CANDIDATES.append(Path(os.environ["BESLAB_SRC"]))
_BESLAB_SRC_CANDIDATES.append(Path("/Users/liruancun/Works/GitHub/BESLAB/src"))
_BESLAB_SRC_CANDIDATES.append((Path(__file__).resolve().parents[1] / "BESLAB" / "src").resolve())

for _p in _BESLAB_SRC_CANDIDATES:
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
        break

from astropy.io import ascii  # noqa: E402
from beslab import besutils as Besutils  # noqa: E402


@dataclass(frozen=True)
class CloudsData:
    dra: np.ndarray
    ddec: np.ndarray
    dlos: np.ndarray
    vlos_kms: np.ndarray
    weight: np.ndarray
    unit: str


def _ld_to_mu_as_scale(distance_pc: float) -> float:
    """Same conversion used in plot_final.py (_to_plot_units): ld -> μas."""
    from beslab import Constant as C

    ld_to_pc = C.ld / C.pc
    return (ld_to_pc / float(distance_pc)) * (180.0 / np.pi) * 3600.0 * 1e6


def _convert_units(x_ld: np.ndarray, y_ld: np.ndarray, z_ld: np.ndarray, distance_pc: float | None):
    if distance_pc is None:
        return x_ld, y_ld, z_ld, "ld"
    try:
        scale = _ld_to_mu_as_scale(float(distance_pc))
    except Exception:
        return x_ld, y_ld, z_ld, "ld"
    return x_ld * scale, y_ld * scale, z_ld * scale, "μas"


def _component_name(model: object, index: int) -> str:
    name = getattr(model, "name", None) or getattr(model, "_beslab_name", None) or ""
    name = str(name).strip()
    return name if name else f"component_{index}"


def _extract_clouds_from_component(model: object, *, distance_pc: float | None) -> CloudsData | None:
    clouds = getattr(model, "clouds", None)
    if clouds is None:
        return None

    dyn6d = getattr(clouds, "dyn6d", None)
    vlos = getattr(clouds, "clouds_vlos", None)
    w = getattr(clouds, "clouds_W", None)
    if dyn6d is None or vlos is None or w is None:
        return None

    dyn6d = np.asarray(dyn6d)
    vlos = np.asarray(vlos)
    w = np.asarray(w)

    x = np.asarray(dyn6d[0], dtype=float)
    y = np.asarray(dyn6d[1], dtype=float)
    z = np.asarray(dyn6d[2], dtype=float)

    # Match plot_final.py: color uses dyn6d[3] (vx) rather than clouds_vlos.
    v = np.asarray(dyn6d[3], dtype=float)

    good = np.isfinite(x) & np.isfinite(y) & np.isfinite(z) & np.isfinite(v) & np.isfinite(w)
    if hasattr(clouds, "bad_clouds"):
        try:
            good &= ~np.asarray(clouds.bad_clouds)
        except Exception:
            pass

    x, y, z, v, w = x[good], y[good], z[good], v[good], w[good]
    if x.size == 0:
        return None

    # Match plot_final.py sky-plane convention:
    # it plots (y, z) as (ΔRA, ΔDec), and reverses ΔRA only in 2D via xlim.
    # Here we keep ΔRA unflipped (3D is rotatable), and apply unit conversion.
    los_u, dra_u, ddec_u, unit = _convert_units(x, y, z, distance_pc)

    return CloudsData(dra=dra_u, ddec=ddec_u, dlos=los_u, vlos_kms=v, weight=w, unit=unit)


def _apply_bestfit_from_summary(Myfitter, workplace: Path, targ: str) -> None:
    sum_path = workplace / f"{targ}.gssummary"
    if not sum_path.exists():
        raise FileNotFoundError(f"Missing summary file: {sum_path}")

    sm = ascii.read(str(sum_path))
    for row in sm:
        try:
            pname = str(row["pname"]).strip()
            bestv = float(row["best_value"])
        except Exception:
            continue

        if pname in getattr(Myfitter, "lmParameters", {}):
            try:
                Myfitter.lmParameters[pname].set(value=bestv)
            except Exception:
                try:
                    Myfitter.lmParameters[pname].value = bestv
                except Exception:
                    pass


def load_components_clouds_from_bestfit(
    *,
    config_file: Path,
    workplace: Path,
    cwd: Path,
    ncloud_plot: int = 15000,
) -> tuple[str, str, dict[str, CloudsData]]:
    """Load best-fit, compute model, and return clouds for each component.

    Coordinates follow your convention:
    - dyn6d = [x,y,z,vx,vy,vz] (BESLAB)
    - LOS = x
    - ΔRA = -y
    - ΔDec = z

    Returns:
    - targ
    - unit: "μas" or "ld"
    - dict: {component_name: CloudsData}
    """

    cwd = Path(cwd).expanduser()
    if not cwd.is_absolute():
        cwd = (Path.cwd() / cwd)
    cwd = cwd.resolve()

    config_file = Path(config_file).expanduser()
    if not config_file.is_absolute():
        config_file = cwd / config_file
    config_file = config_file.resolve()

    workplace = Path(workplace).expanduser()
    if not workplace.is_absolute():
        workplace = cwd / workplace
    workplace = workplace.resolve()

    if not config_file.exists():
        raise FileNotFoundError(f"Config file not found: {config_file}")
    if not workplace.exists():
        raise FileNotFoundError(f"Workplace dir not found: {workplace}")
    if not cwd.exists():
        raise FileNotFoundError(f"Working directory not found: {cwd}")

    old_cwd = Path.cwd()
    os.chdir(cwd)
    try:
        Myfitter, targ, _fs = Besutils.read_config_file(str(config_file), str(workplace))
        _apply_bestfit_from_summary(Myfitter, workplace, targ)
        Myfitter.loose_fix_pars()
        Myfitter.cal_model(Myfitter.pardict)
    finally:
        os.chdir(old_cwd)

    distance_pc = getattr(Myfitter, "distance_pc", None)

    model_list = list(getattr(Myfitter, "model_list", None) or [])
    if not model_list:
        raise ValueError("No model_list found in fitter")

    clouds_by_name: dict[str, CloudsData] = {}
    unit_any: str | None = None
    for i, model in enumerate(model_list):
        name = _component_name(model, i)
        clouds = _extract_clouds_from_component(model, distance_pc=distance_pc)
        if clouds is None:
            continue

        ncloud_plot = int(ncloud_plot)
        if ncloud_plot > 0 and clouds.dra.size > ncloud_plot:
            rng = np.random.default_rng()
            idx = rng.choice(clouds.dra.size, size=ncloud_plot, replace=False)
            clouds = CloudsData(
                dra=clouds.dra[idx],
                ddec=clouds.ddec[idx],
                dlos=clouds.dlos[idx],
                vlos_kms=clouds.vlos_kms[idx],
                weight=clouds.weight[idx],
                unit=clouds.unit,
            )

        clouds_by_name[name] = clouds
        unit_any = unit_any or clouds.unit

    if not clouds_by_name:
        raise ValueError("No model components with clouds were found")

    return targ, (unit_any or "ld"), clouds_by_name
