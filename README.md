# BESLAB_web

Local Dash web app for BESLAB tools.

This app is now a small tool suite with two pages:

- `Model viewer`: inspect best-fit cloud components from a `.lyric` + `.gssummary` setup.
- `GRAVITY`: interactive forward-model explorer (live Spectrum / DF / VA + LOS cloud map).

## Run

From `GitHub/BESLAB_web`:

```bash
python app.py
```

Open `http://127.0.0.1:8050`.

## Pages

### Front Page

Two buttons only:

- `Model viewer`
- `GRAVITY`

### Model Viewer

The original cloud inspector, now under its own route (`/model-viewer`).

Inputs:

- `.lyric config file`
- `workplace directory`
- `working directory (os.chdir)`
- `n clouds (subsample)`
- `components (multi-select)`
- `vmin`, `vmax`
- `cube half-size L`
- `cloud-size floor [0,1]`

`cloud-size floor [0,1]` controls the lower bound of marker-size scaling:

- `0`: full dynamic range from faint to bright clouds
- `1`: near-uniform marker sizes

### GRAVITY

Interactive page (`/gravity`) for live model exploration.

Top controls:

- `Model` dropdown from `AllBESmodels`
- `Cloud axislim`
- `Cloud |v_los| vmax`
- `Bu [m]`
- `Bv [m]`
- `DA [Mpc]` (default `1600`)

Parameter controls:

- Dynamic sliders for all parameters of the selected model.
- Slider min/max/init are loaded from `BESLAB/example/allmodels.lyric` when available.
- Missing values fall back to inferred safe ranges.

Bottom layout:

- Left 40%: LOS cloud map (`y-z`), color-coded by `v_los`
  - y-axis is reversed as requested: `[axislim, -axislim]`
- Right 60%: convolved `Spectrum`, `DF`, `VA`
  - no subplot titles
  - legend enabled

Important behavior:

- Model outputs come from `beslabfitter.cal_model(pardict)`.
- Displayed curves use convolved/smoothed arrays from fitter outputs.
- Fixed line flux normalization in GRAVITY mode:
  - `logFlux_<line> = 0.1`
  - `logFlux_<line>_<model> = 0.1`
- Default cloud `axislim` initializer:
  - `2 * median(BLRcloud.clouds_rs)`

## Mock Data Setup (GRAVITY)

GRAVITY mode uses mock observational containers (for fast interaction):

- linewave: `2.1`
- wavelength grid: `[2.0, 2.2]`
- oversample: `5`
- instrument velocity width: `240 km/s`
- UV baseline vector starts from user controls (`Bu`, `Bv`)

## Dependency Notes

Required Python packages:

- `dash`
- `plotly`
- `numpy`
- `astropy`

Also requires local BESLAB source. Resolution order:

1. `BESLAB_SRC=/path/to/BESLAB/src`
2. `/Users/liruancun/Works/GitHub/BESLAB/src`
3. `../BESLAB/src` relative to this repo

## Code Layout

- `app.py`: Dash entrypoint and app bootstrapping
- `src/layout.py`: page layouts and route shells
- `src/callbacks.py`: all Dash callbacks (routing + Model Viewer + GRAVITY)
- `src/plotting.py`: Model Viewer plotting logic
- `src/gravity_backend.py`: GRAVITY model registry, mock data, fitter execution, figure builders
- `src/defaults.py`: path and numeric defaults

## Notes

- This repo is optimized for local development and your BESLAB environment.
- Defaults are tuned to your current workflow and can be changed in `src/defaults.py`.
