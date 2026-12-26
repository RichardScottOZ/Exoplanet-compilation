# Usage Examples and Tutorials

This document provides practical examples of using the `exoplanet-compilation` package.

## Table of Contents
1. [Quick Start](#quick-start)
2. [Data Collection](#data-collection)
3. [Data Analysis](#data-analysis)
4. [Visualizations](#visualizations)
5. [Custom Queries](#custom-queries)
6. [Troubleshooting](#troubleshooting)

---

## Quick Start

### Option 1: Command Line

```bash
# Run the complete pipeline (collect NASA + EU data and generate visualizations)
exoplanet-compilation

# Include the Open Exoplanet Catalogue as well
exoplanet-compilation --include-oec

# Run specific steps
exoplanet-compilation --collect        # Only collect data
exoplanet-compilation --visualize      # Only create visualizations
exoplanet-compilation --stats          # Only show statistics

# Offline mode using synthetic demo data
exoplanet-compilation --demo

# Save plots to a custom directory or embed Plotly.js for offline HTML viewing
exoplanet-compilation --visualize --output-dir plots --standalone-html
```

### Option 2: Python Script

```python
from exoplanet_compilation import ExoplanetDataCollector, ExoplanetVisualizer

# Collect data
collector = ExoplanetDataCollector()
collector.fetch_nasa_exoplanet_archive()
collector.fetch_eu_exoplanet_catalogue()
collector.create_unified_schema()
enriched_data = collector.enrich_data()
collector.save_data("my_exoplanet_data.csv")

# Create visualizations
viz = ExoplanetVisualizer(enriched_data, output_dir="plots")
viz.generate_all_visualizations()
```

### Option 3: Jupyter Notebook

```bash
pip install ".[notebook]"
jupyter notebook exoplanet_analysis.ipynb
```

---

## Data Collection

### Fetching from Individual Sources

```python
from exoplanet_compilation import ExoplanetDataCollector

collector = ExoplanetDataCollector()

# NASA Exoplanet Archive (most comprehensive)
nasa_data = collector.fetch_nasa_exoplanet_archive()
print(f"NASA: {len(nasa_data)} planets")

# EU Exoplanet Catalogue
eu_data = collector.fetch_eu_exoplanet_catalogue()
print(f"EU: {len(eu_data)} planets")

# Open Exoplanet Catalogue (optional)
oec_data = collector.fetch_open_exoplanet_catalogue()
print(f"OEC: {len(oec_data)} planets")
```

### Creating and Enriching the Unified Dataset

```python
# Merge all fetched sources with deduplication (NASA > EU > OEC)
combined_data = collector.create_unified_schema()
print(f"Total unique planets: {len(combined_data)}")

# Add derived properties
enriched_data = collector.enrich_data()

# Derived columns added:
# - planet_radius_earth, planet_mass_earth
# - density_g_cm3
# - planet_type
# - hz_inner_au, hz_outer_au, in_habitable_zone
# - x_pc, y_pc, z_pc
```

### Saving Data

```python
# Saves both exoplanet_data.csv and exoplanet_data.json
collector.save_data("exoplanet_data.csv")
```

### Using Demo Data (Offline Mode)

```python
collector = ExoplanetDataCollector()
collector.load_demo_data(num_planets=100)
collector.create_unified_schema()
enriched_data = collector.enrich_data()
```

---

## Data Analysis

### Loading Saved Data

```python
import pandas as pd

data = pd.read_csv("exoplanet_combined_data.csv")
print(data.shape)
print(list(data.columns))
```

### Filtering Data

```python
# Earth-like planets
earth_like = data[data["planet_type"] == "Rocky (Earth-like)"]
print(f"Earth-like planets: {len(earth_like)}")

# Planets in the simplified habitable zone
habitable = data[data["in_habitable_zone"] == True]
print(f"Habitable zone planets: {len(habitable)}")

# Nearby potentially habitable rocky/super-Earth candidates (within 100 parsecs)
potentially_habitable = data[
    (data["in_habitable_zone"] == True)
    & (data["planet_type"].isin(["Rocky (Earth-like)", "Super-Earth"]))
    & (data["stellar_distance_pc"] < 100)
].sort_values("stellar_distance_pc")

print(
    potentially_habitable[
        ["planet_name", "stellar_distance_pc", "planet_radius_earth", "equilibrium_temp_k"]
    ].head(10)
)
```

### Grouping and Aggregation

```python
method_stats = (
    data.groupby("discovery_method")
    .agg(
        count=("planet_name", "count"),
        avg_mass_earth=("planet_mass_earth", "mean"),
        avg_radius_earth=("planet_radius_earth", "mean"),
        avg_distance_pc=("stellar_distance_pc", "mean"),
    )
    .round(2)
    .sort_values("count", ascending=False)
)
print(method_stats)

# Systems with the most known planets
multi_planet = data.groupby("host_star").size().sort_values(ascending=False)
print(multi_planet.head(10))
```

---

## Visualizations

### Creating Individual Visualizations

```python
import pandas as pd
from exoplanet_compilation import ExoplanetVisualizer

data = pd.read_csv("exoplanet_combined_data.csv")

# Compact CDN HTML by default; pass include_plotlyjs=True for offline HTML
viz = ExoplanetVisualizer(data, output_dir=".", include_plotlyjs="cdn")

fig_3d = viz.plot_3d_galaxy_view(save_html=True)
fig_mr = viz.plot_mass_radius_diagram(save_html=True)
fig_timeline = viz.plot_discovery_timeline(save_html=True)
fig_methods = viz.plot_detection_methods(save_png=True)
fig_hz = viz.plot_habitable_zone_analysis(save_html=True)
fig_stellar = viz.plot_stellar_properties(save_png=True)
fig_dashboard = viz.create_dashboard(save_html=True)
```

### Generate All at Once

```python
viz.generate_all_visualizations()
```

---

## Custom Queries

```python
def find_earth_twins(df, max_radius_diff=0.2, max_mass_diff=0.5):
    """Find habitable-zone planets close to Earth's size and mass."""
    return df[
        (abs(df["planet_radius_earth"] - 1.0) < max_radius_diff)
        & (abs(df["planet_mass_earth"] - 1.0) < max_mass_diff)
        & (df["in_habitable_zone"] == True)
    ].sort_values("stellar_distance_pc")

# Handling missing values without deprecated inplace mutations
filled = data.copy()
filled["planet_mass_earth"] = filled["planet_mass_earth"].fillna(
    filled["planet_mass_earth"].median()
)
```

---

## Troubleshooting

### Network Issues
If live catalog requests fail or you are offline, run with `--demo` or call `collector.load_demo_data()`.

### Missing Dependencies
```bash
pip install .
# Or with Jupyter support:
pip install ".[notebook]"
```

---

## Additional Resources

- NASA Exoplanet Archive: https://exoplanetarchive.ipac.caltech.edu/
- EU Exoplanet Catalogue: https://exoplanet.eu/
- Open Exoplanet Catalogue: https://github.com/OpenExoplanetCatalogue/oec_tables

For an overview of the repository, see [README.md](README.md).
