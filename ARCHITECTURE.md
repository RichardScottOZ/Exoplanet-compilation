# Project Architecture

## Overview

`exoplanet-compilation` is a modular Python package for collecting confirmed exoplanet data from multiple catalogs, harmonizing and enriching those records into a single schema, and producing interactive and static visualizations.

## System Components

```
┌─────────────────────────────────────────────────────────────────┐
│                     exoplanet_compilation                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ data_sources │→ │  Enrichment  │→ │visualizations│         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│         ↓                  ↓                  ↓                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ NASA Archive │  │Unified Schema│  │ 3D Space View│         │
│  │ EU Catalogue │  │Deduplication │  │ Mass-Radius  │         │
│  │ OEC (GitHub) │  │Derived Fields│  │ Timeline     │         │
│  │ Demo Data    │  │CSV/JSON Save │  │ HZ & Stars   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Package Layout

```
Exoplanet-compilation/
├── exoplanet_compilation/
│   ├── __init__.py          # Public package exports & __version__
│   ├── __main__.py          # `python -m exoplanet_compilation` entry point
│   ├── cli.py               # CLI argument parsing and pipeline orchestration
│   ├── data_sources.py      # Multi-source fetching, merging, enrichment, export
│   ├── visualizations.py    # Plotly (HTML) and Matplotlib/Seaborn (PNG) plots
│   └── demo_data.py         # Deterministic synthetic demo dataset generator
├── tests/
│   └── test_system.py       # Offline pytest suite
├── .github/workflows/
│   └── ci.yml               # GitHub Actions (ruff + pytest on Python 3.10-3.13)
├── exoplanet_analysis.ipynb # Interactive Jupyter workflow
├── pyproject.toml           # PEP 621 package metadata and tool configuration
├── requirements.txt         # Core dependency pins
├── LICENSE                  # MIT License
├── README.md                # Project overview & quick start
├── USAGE.md                 # Detailed examples and tutorials
├── ARCHITECTURE.md          # This document
└── PROJECT_SUMMARY.md       # High-level project summary
```

## Module Responsibilities

### 1. `exoplanet_compilation.data_sources`
- **`ExoplanetDataCollector`**:
  - `fetch_nasa_exoplanet_archive()`: Queries only the 16 required columns from NASA's `pscomppars` table via `astroquery`.
  - `fetch_eu_exoplanet_catalogue()`: Queries the Paris Observatory VO TAP service (`exoplanet.epn_core`), falling back to the legacy `https://exoplanet.eu/catalog/csv/` export with a wall-clock download deadline.
  - `fetch_open_exoplanet_catalogue()`: Fetches the flattened CSV table from `OpenExoplanetCatalogue/oec_tables` on GitHub and parses sexagesimal RA/Dec coordinates and detection method names.
  - `load_demo_data()`: Loads deterministic synthetic data for offline use.
  - `create_unified_schema()`: Vectorized schema mapping and $O(N)$ normalized-name deduplication prioritizing `NASA > EU > OEC`.
  - `enrich_data()`: Computes Earth-unit mass/radius conversions, bulk density ($\rho = (M_J / R_J^3) \times 1.326\text{ g/cm}^3$), planet size classifications, luminosity-scaled habitable zone boundaries, and 3D equatorial Cartesian coordinates (`x_pc`, `y_pc`, `z_pc`).
  - `save_data()` & `get_statistics()`: Exports CSV + JSON safely via `pathlib.Path` and prints completeness/summary metrics.

### 2. `exoplanet_compilation.visualizations`
- **`ExoplanetVisualizer`**:
  - Interactive Plotly HTML charts (`plot_3d_galaxy_view`, `plot_mass_radius_diagram`, `plot_discovery_timeline`, `plot_habitable_zone_analysis`, `create_dashboard`).
  - Uses `include_plotlyjs="cdn"` by default so generated HTML files stay compact (~50–400 KB instead of ~4.8 MB each), with `include_plotlyjs=True` available for offline bundles.
  - Dynamically scales the discovery timeline axis to include the latest catalog year.
  - Static Matplotlib/Seaborn PNG charts (`plot_detection_methods`, `plot_stellar_properties`), cleanly closing figures in batch mode.

### 3. `exoplanet_compilation.demo_data`
- Generates reproducible synthetic exoplanets using a local `numpy.random.default_rng` instance (no global RNG mutation) anchored with 5 well-known real exoplanets and dynamic discovery years up to the current year.

### 4. `exoplanet_compilation.cli`
- Exposes the installed `exoplanet-compilation` console script with flags `--collect`, `--visualize`, `--stats`, `--all`, `--include-oec`, `--demo`, `--output`, `--output-dir`, and `--standalone-html`.

## Data Schema

### Core Fields (17)
```
planet_name              str      Planet designation
host_star                str      Host star name
discovery_method         str      Detection method
discovery_year           float    Year discovered
orbital_period_days      float    Orbital period (days)
planet_radius_jupiter    float    Radius (Jupiter radii)
planet_mass_jupiter      float    Mass (Jupiter masses)
orbital_distance_au      float    Semi-major axis (AU)
eccentricity             float    Orbital eccentricity
equilibrium_temp_k       float    Equilibrium temperature (K)
stellar_distance_pc      float    Distance from Earth (parsecs)
stellar_mass_solar       float    Host star mass (solar masses)
stellar_radius_solar     float    Host star radius (solar radii)
stellar_temp_k           float    Host star effective temperature (K)
ra_deg, dec_deg          float    Equatorial sky coordinates (degrees)
data_source              str      Originating catalog
```

### Derived Fields (10)
```
planet_radius_earth      float    Radius (Earth radii)
planet_mass_earth        float    Mass (Earth masses)
density_g_cm3            float    Bulk density (g/cm^3)
planet_type              str      Size classification
hz_inner_au              float    Estimated HZ inner boundary (AU)
hz_outer_au              float    Estimated HZ outer boundary (AU)
in_habitable_zone        bool     Whether semi-major axis lies within HZ
x_pc, y_pc, z_pc         float    3D equatorial Cartesian coordinates (parsecs)
```

---

*Last updated: 2026*  
*Version: 0.2.0*
