# Exoplanet Database Compilation & Visualization

A Python package for integrating, enriching, and visualizing confirmed exoplanet data from multiple astronomical catalogs into a unified dataset.

## Features

- **Multi-Source Integration**: Fetches and merges data from three authoritative exoplanet catalogs with priority-based deduplication (`NASA > EU > OEC`)
- **Unified Data Schema**: Harmonizes disparate column names, coordinate formats, and detection method labels
- **Physical Data Enrichment**: Calculates Earth-unit conversions, bulk density, planet size classifications, simplified habitable zone boundaries, and 3D Cartesian coordinates
- **Interactive & Static Visualizations**: Generates compact Plotly HTML views (3D distribution, mass-radius, discovery timeline, habitable zone, dashboard) and high-resolution Matplotlib/Seaborn PNG figures
- **Offline Demo Mode**: Built-in synthetic data generator for testing and offline exploration

## Integrated Databases

1. **NASA Exoplanet Archive** ([exoplanetarchive.ipac.caltech.edu](https://exoplanetarchive.ipac.caltech.edu/))
   - Maintained by NASA/IPAC (`pscomppars` Planetary Systems Composite Parameters table)
   - Fetched via `astroquery`
2. **EU Exoplanet Catalogue** ([exoplanet.eu](https://exoplanet.eu/))
   - Maintained by the Paris Observatory
   - Fetched via the Paris Observatory VO TAP service (`exoplanet.epn_core`), with bounded fallback to the `/catalog/csv/` export
3. **Open Exoplanet Catalogue** ([openexoplanetcatalogue.com](https://www.openexoplanetcatalogue.com/))
   - Community-maintained open-source catalog
   - Fetched via GitHub CSV tables (`OpenExoplanetCatalogue/oec_tables`, opt-in via `--include-oec` or `fetch_open_exoplanet_catalogue()`)

## Quick Start

### Installation

Requires **Python 3.10+**.

```bash
# Clone the repository
git clone https://github.com/RichardScottOZ/Exoplanet-compilation.git
cd Exoplanet-compilation

# Install the package and core dependencies
pip install .

# Optional: include Jupyter notebook support or dev tools (pytest, ruff)
pip install ".[notebook]"
pip install -e ".[dev]"
```

### Command-Line Usage

```bash
# Full pipeline (collect NASA + EU data and generate all visualizations)
exoplanet-compilation

# Include Open Exoplanet Catalogue as well
exoplanet-compilation --include-oec

# Run individual stages
exoplanet-compilation --collect
exoplanet-compilation --visualize
exoplanet-compilation --stats

# Offline run using synthetic demo data
exoplanet-compilation --demo

# Write plots to a custom folder or embed full Plotly.js for offline HTML viewing
exoplanet-compilation --visualize --output-dir plots --standalone-html
```

You can also invoke the CLI via `python -m exoplanet_compilation`.

### Python API

```python
import pandas as pd
from exoplanet_compilation import ExoplanetDataCollector, ExoplanetVisualizer

# 1. Collect, merge, and enrich data
collector = ExoplanetDataCollector()
collector.fetch_nasa_exoplanet_archive()
collector.fetch_eu_exoplanet_catalogue()
# Optional: collector.fetch_open_exoplanet_catalogue()

collector.create_unified_schema()
enriched_data = collector.enrich_data()
collector.get_statistics()
collector.save_data("exoplanet_combined_data.csv")

# 2. Generate visualizations (compact CDN-linked HTML by default)
viz = ExoplanetVisualizer(enriched_data)
viz.generate_all_visualizations()
```

### Interactive Analysis (Jupyter Notebook)

```bash
pip install ".[notebook]"
jupyter notebook exoplanet_analysis.ipynb
```

## Visualizations

| Output File | Library | Description |
|---|---|---|
| `exoplanet_3d_view.html` | Plotly | Interactive 3D spatial distribution around the Solar System |
| `exoplanet_mass_radius.html` | Plotly | Log-log mass-radius diagram with Earth & Jupiter reference lines |
| `exoplanet_discovery_timeline.html` | Plotly | Stacked area chart of discoveries over time by detection method |
| `exoplanet_habitable_zone.html` | Plotly | Orbital distance vs. equilibrium temperature with habitable zone band |
| `exoplanet_dashboard.html` | Plotly | Four-panel interactive overview dashboard |
| `detection_methods.png` | Matplotlib/Seaborn | Pie and bar chart breakdown of detection methods |
| `stellar_properties.png` | Matplotlib/Seaborn | Host star mass, temperature, simplified HR diagram, and distance distributions |

## Data Schema

### Core Fields
- **Planet**: `planet_name`, `planet_radius_jupiter`, `planet_mass_jupiter`
- **Orbit**: `orbital_period_days`, `orbital_distance_au`, `eccentricity`, `equilibrium_temp_k`
- **Host Star**: `host_star`, `stellar_mass_solar`, `stellar_radius_solar`, `stellar_temp_k`, `stellar_distance_pc`
- **Sky & Discovery**: `ra_deg`, `dec_deg`, `discovery_method`, `discovery_year`, `data_source`

### Derived Fields
- `planet_radius_earth`, `planet_mass_earth`: Conversions from Jupiter units
- `density_g_cm3`: Bulk density in $\text{g/cm}^3$
- `planet_type`: `Rocky (Earth-like)`, `Super-Earth`, `Neptune-like`, `Jupiter-like`, or `Unknown`
- `hz_inner_au`, `hz_outer_au`, `in_habitable_zone`: Simplified luminosity-scaled habitable zone estimate
- `x_pc`, `y_pc`, `z_pc`: 3D equatorial Cartesian coordinates in parsecs

## Development & Testing

```bash
pip install -e ".[dev]"
ruff check exoplanet_compilation tests
pytest -v
```

See [USAGE.md](USAGE.md) for detailed query examples and [ARCHITECTURE.md](ARCHITECTURE.md) for design notes.

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.

## Acknowledgments

Data provided by:
- NASA Exoplanet Science Institute (NASA Exoplanet Archive)
- Paris Observatory (`exoplanet.eu`)
- Open Exoplanet Catalogue contributors

## Exoplanet Snapshot (2026)

- Over **6,400** confirmed exoplanets are cataloged in the NASA Exoplanet Archive
- First confirmed exoplanets: 1992 (around pulsar PSR B1257+12); first around a Sun-like star: 51 Pegasi b (1995)
- Dominant detection method: Transit photometry (driven by Kepler, K2, and TESS)
- Closest known exoplanet: Proxima Centauri b (~1.3 parsecs / ~4.2 light-years)
