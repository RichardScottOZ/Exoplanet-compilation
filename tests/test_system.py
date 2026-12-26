"""
Automated test suite for the Exoplanet Database Compilation system.

All tests run offline without requiring live network access.
"""

import subprocess
import sys
from datetime import datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import exoplanet_compilation
from exoplanet_compilation import (
    ExoplanetDataCollector,
    ExoplanetVisualizer,
    generate_demo_data,
)
from exoplanet_compilation.data_sources import (
    JUPITER_MEAN_DENSITY_G_CM3,
    _download_text_with_deadline,
    _normalize_eu_method,
    _parse_dec_to_deg,
    _parse_ra_to_deg,
)


def test_demo_data_generation():
    """Demo data generates expected count, columns, and dynamic year range."""
    data = generate_demo_data(50)

    assert len(data) == 50
    assert "planet_name" in data.columns
    assert "discovery_method" in data.columns
    assert data["planet_radius_jupiter"].notna().all()
    assert data["discovery_year"].max() <= datetime.now().year
    assert len(generate_demo_data(3)) == 3
    assert len(generate_demo_data(0)) == 0


def test_package_entrypoint():
    """Package exports and `python -m exoplanet_compilation` CLI work."""
    assert exoplanet_compilation.ExoplanetDataCollector is ExoplanetDataCollector
    assert exoplanet_compilation.ExoplanetVisualizer is ExoplanetVisualizer
    assert exoplanet_compilation.__version__

    result = subprocess.run(
        [sys.executable, "-m", "exoplanet_compilation", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "Exoplanet Database Compilation" in result.stdout


def test_data_collection_and_enrichment():
    """Data collection, unified schema, and physical enrichment calculations work."""
    collector = ExoplanetDataCollector()
    collector.load_demo_data(40)
    unified = collector.create_unified_schema()
    enriched = collector.enrich_data()

    assert len(unified) == 40
    assert "planet_radius_earth" in enriched.columns
    assert "planet_mass_earth" in enriched.columns
    assert "density_g_cm3" in enriched.columns
    assert "planet_type" in enriched.columns
    assert "hz_inner_au" in enriched.columns
    assert "hz_outer_au" in enriched.columns
    assert "in_habitable_zone" in enriched.columns

    # Verify radius conversion
    expected_r = enriched["planet_radius_jupiter"].iloc[0] * 11.209
    assert enriched["planet_radius_earth"].iloc[0] == pytest.approx(expected_r, rel=1e-6)

    # Verify planet type classification values
    valid_types = {
        "Rocky (Earth-like)",
        "Super-Earth",
        "Neptune-like",
        "Jupiter-like",
        "Unknown",
    }
    assert set(enriched["planet_type"].unique()).issubset(valid_types)


def test_density_calculation_jupiter_reference():
    """A 1 M_J, 1 R_J planet should have Jupiter's mean density (~1.326 g/cm^3)."""
    collector = ExoplanetDataCollector()
    collector.nasa_data = pd.DataFrame(
        [
            {
                "pl_name": "Jupiter Twin",
                "hostname": "Sun Twin",
                "discoverymethod": "Transit",
                "disc_year": 2026,
                "pl_orbper": 4332.59,
                "pl_radj": 1.0,
                "pl_bmassj": 1.0,
                "pl_orbsmax": 5.2,
                "pl_orbeccen": 0.05,
                "pl_eqt": 110.0,
                "sy_dist": 10.0,
                "st_mass": 1.0,
                "st_rad": 1.0,
                "st_teff": 5778.0,
                "ra": 180.0,
                "dec": 0.0,
            }
        ]
    )
    collector.create_unified_schema()
    enriched = collector.enrich_data()

    assert enriched["density_g_cm3"].iloc[0] == pytest.approx(
        JUPITER_MEAN_DENSITY_G_CM3, rel=1e-4
    )


def test_multi_source_deduplication_and_oec_mapping():
    """Deduplication prioritizes NASA > EU > OEC and normalizes spacing/case."""
    collector = ExoplanetDataCollector()
    collector.nasa_data = pd.DataFrame(
        [
            {
                "pl_name": "HD 189733 b",
                "hostname": "HD 189733",
                "discoverymethod": "Transit",
                "disc_year": 2005,
                "pl_radj": 1.14,
                "pl_bmassj": 1.13,
            }
        ]
    )
    collector.eu_data = pd.DataFrame(
        [
            {
                "name": "HD 189733b",  # Duplicate with different spacing
                "star_name": "HD 189733",
                "detection_type": "Transit",
                "discovered": 2005,
                "radius": 1.13,
                "mass": 1.12,
            },
            {
                "name": "109 Psc c",
                "star_name": "109 Psc",
                "detection_type": "Radial Velocity",
                "discovered": 2026,
                "mass_sini": 0.0522,
            },
        ]
    )
    collector.oec_data = pd.DataFrame(
        [
            {
                "name": "Kepler-1032 b",
                "discoverymethod": "transit",
                "discoveryyear": 2016,
                "radius": 0.167,
                "system_rightascension": "19 19 43.4040",
                "system_declination": "+40 05 51.8400",
                "system_distance": 683.854,
            }
        ]
    )

    unified = collector.create_unified_schema()
    assert len(unified) == 3

    by_name = unified.set_index("planet_name")
    assert by_name.loc["HD 189733 b", "data_source"] == "NASA Exoplanet Archive"
    assert by_name.loc["109 Psc c", "data_source"] == "EU Exoplanet Catalogue"
    assert by_name.loc["109 Psc c", "planet_mass_jupiter"] == pytest.approx(0.0522)
    assert by_name.loc["Kepler-1032 b", "data_source"] == "Open Exoplanet Catalogue"
    assert by_name.loc["Kepler-1032 b", "host_star"] == "Kepler-1032"
    assert by_name.loc["Kepler-1032 b", "discovery_method"] == "Transit"
    assert by_name.loc["Kepler-1032 b", "ra_deg"] == pytest.approx(289.93085, abs=1e-3)
    assert by_name.loc["Kepler-1032 b", "dec_deg"] == pytest.approx(40.09773, abs=1e-3)


def test_coordinate_parsers():
    """Sexagesimal and numeric RA/Dec parsing handles positive and negative values."""
    assert _parse_ra_to_deg("12 00 00") == pytest.approx(180.0)
    assert _parse_ra_to_deg("217.4") == pytest.approx(217.4)
    assert _parse_dec_to_deg("-30 30 00") == pytest.approx(-30.5)
    assert _parse_dec_to_deg("+45 15 00") == pytest.approx(45.25)
    assert np.isnan(_parse_ra_to_deg(""))


def test_data_export_and_non_csv_suffix(tmp_path):
    """Export writes both CSV and JSON without overwriting non-.csv paths."""
    collector = ExoplanetDataCollector()
    collector.load_demo_data(15)
    collector.create_unified_schema()
    collector.enrich_data()

    csv_file = tmp_path / "test_exoplanet_data.csv"
    collector.save_data(csv_file)
    assert csv_file.exists()
    assert csv_file.with_suffix(".json").exists()

    loaded = pd.read_csv(csv_file)
    assert len(loaded) == 15

    # Ensure extensionless/custom suffix does not clobber itself
    dat_file = tmp_path / "custom_output.dat"
    collector.save_data(dat_file)
    assert dat_file.exists()
    assert dat_file.with_suffix(".json").exists()
    assert dat_file.read_text(encoding="utf-8").startswith("planet_name,")


def test_visualizations_handle_missing_values_and_recent_years(tmp_path):
    """All visualizations succeed even with NaN radii/masses and 2026+ discovery years."""
    collector = ExoplanetDataCollector()
    collector.load_demo_data(30)
    collector.create_unified_schema()
    enriched = collector.enrich_data()

    # Inject NaNs and a 2026 discovery to mirror real catalog conditions
    enriched.loc[0, "planet_radius_earth"] = np.nan
    enriched.loc[1, "planet_mass_earth"] = np.nan
    enriched.loc[2, "discovery_year"] = 2026

    viz = ExoplanetVisualizer(enriched, output_dir=tmp_path, include_plotlyjs="cdn")

    fig_3d = viz.plot_3d_galaxy_view(save_html=True)
    fig_mr = viz.plot_mass_radius_diagram(save_html=True)
    fig_tl = viz.plot_discovery_timeline(save_html=True)
    fig_hz = viz.plot_habitable_zone_analysis(save_html=True)
    fig_db = viz.create_dashboard(save_html=True)
    fig_dm = viz.plot_detection_methods(save_png=True)
    fig_sp = viz.plot_stellar_properties(save_png=True)
    plt.close(fig_dm)
    plt.close(fig_sp)

    assert fig_3d is not None
    assert fig_mr is not None
    assert fig_hz is not None
    assert fig_db is not None
    # Dynamic timeline range must include 2026+ discoveries
    assert fig_tl.layout.xaxis.range[1] >= 2027

    # Compact CDN HTML files should be far smaller than the old ~4.8 MB embedded bundle
    html_file = tmp_path / "exoplanet_3d_view.html"
    assert html_file.exists()
    assert html_file.stat().st_size < 500_000
    assert (tmp_path / "detection_methods.png").exists()
    assert (tmp_path / "stellar_properties.png").exists()


def test_statistics_does_not_crash():
    """Summary statistics run cleanly on enriched demo data."""
    collector = ExoplanetDataCollector()
    collector.load_demo_data(20)
    collector.create_unified_schema()
    collector.enrich_data()
    collector.get_statistics()


def test_eu_tap_schema_and_method_normalization():
    """EU VO TAP columns (`target_name`, `period`, `mass_sin_i`) and methods map cleanly."""
    collector = ExoplanetDataCollector()
    collector.eu_data = pd.DataFrame(
        [
            {
                "target_name": "109 Psc c",
                "star_name": "109 Psc",
                "detection_type": "Radial Velocity#Astrometry",
                "discovered": 2026,
                "period": 8.1127,
                "mass_sin_i": 0.0522,
                "ra": 26.2326,
                "dec": 20.08315,
            },
            {
                "target_name": "TOI-1234 b",
                "star_name": "TOI-1234",
                "detection_type": "Primary Transit",
                "discovered": 2025,
                "period": 3.5,
                "radius": 0.25,
            },
        ]
    )

    unified = collector.create_unified_schema()
    by_name = unified.set_index("planet_name")
    assert by_name.loc["109 Psc c", "discovery_method"] == "Radial Velocity"
    assert by_name.loc["109 Psc c", "orbital_period_days"] == pytest.approx(8.1127)
    assert by_name.loc["109 Psc c", "planet_mass_jupiter"] == pytest.approx(0.0522)
    assert by_name.loc["TOI-1234 b", "discovery_method"] == "Transit"
    assert _normalize_eu_method("TTV") == "Transit Timing Variations"
    assert _normalize_eu_method("Pulsar") == "Pulsar Timing"


def test_download_deadline_aborts_slow_stream(monkeypatch):
    """Wall-clock download deadline aborts slow-trickling responses."""
    import requests

    class SlowResponse:
        encoding = "utf-8"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            yield b"chunk1"
            yield b"chunk2"

    ticks = iter([0.0, 0.5, 5.0])
    monkeypatch.setattr("exoplanet_compilation.data_sources.time.monotonic", lambda: next(ticks))
    monkeypatch.setattr(
        "exoplanet_compilation.data_sources.requests.get",
        lambda *args, **kwargs: SlowResponse(),
    )

    with pytest.raises(requests.ReadTimeout):
        _download_text_with_deadline("https://example.invalid/slow.csv", total_timeout=1.0)
