"""
Exoplanet Data Source Integration Module.

Provides unified access to exoplanet databases:
- NASA Exoplanet Archive (Planetary Systems Composite Parameters via astroquery)
- EU Exoplanet Catalogue (exoplanet.eu CSV export)
- Open Exoplanet Catalogue (GitHub oec_tables CSV export)
"""

import re
import time
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from exoplanet_compilation.demo_data import generate_demo_data

HTTP_HEADERS = {
    "User-Agent": "exoplanet-compilation/0.2.0 (https://github.com/RichardScottOZ/Exoplanet-compilation)"
}

NASA_SELECT_COLUMNS = ",".join(
    [
        "pl_name",
        "hostname",
        "discoverymethod",
        "disc_year",
        "pl_orbper",
        "pl_radj",
        "pl_bmassj",
        "pl_orbsmax",
        "pl_orbeccen",
        "pl_eqt",
        "sy_dist",
        "st_mass",
        "st_rad",
        "st_teff",
        "ra",
        "dec",
    ]
)

EU_TAP_URL = "http://voparis-tap-planeto.obspm.fr/tap/sync"
EU_TAP_QUERY = (
    "SELECT target_name, star_name, detection_type, discovered, period, "
    "radius, mass, mass_sin_i, semi_major_axis, eccentricity, temp_calculated, "
    "star_distance, star_mass, star_radius, star_teff, ra, dec "
    "FROM exoplanet.epn_core"
)
EU_CATALOG_URL = "https://exoplanet.eu/catalog/csv/"
OEC_CATALOG_URL = (
    "https://raw.githubusercontent.com/OpenExoplanetCatalogue/"
    "oec_tables/master/comma_separated/open_exoplanet_catalogue.txt"
)

UNIFIED_COLUMNS = [
    "planet_name",
    "host_star",
    "discovery_method",
    "discovery_year",
    "orbital_period_days",
    "planet_radius_jupiter",
    "planet_mass_jupiter",
    "orbital_distance_au",
    "eccentricity",
    "equilibrium_temp_k",
    "stellar_distance_pc",
    "stellar_mass_solar",
    "stellar_radius_solar",
    "stellar_temp_k",
    "ra_deg",
    "dec_deg",
    "data_source",
]

NUMERIC_COLUMNS = [
    "discovery_year",
    "orbital_period_days",
    "planet_radius_jupiter",
    "planet_mass_jupiter",
    "orbital_distance_au",
    "eccentricity",
    "equilibrium_temp_k",
    "stellar_distance_pc",
    "stellar_mass_solar",
    "stellar_radius_solar",
    "stellar_temp_k",
    "ra_deg",
    "dec_deg",
]

# Jupiter mean density (g/cm^3): 1.898e30 g / 1.4313e30 cm^3
JUPITER_MEAN_DENSITY_G_CM3 = 1.326

OEC_METHOD_MAP = {
    "transit": "Transit",
    "rv": "Radial Velocity",
    "imaging": "Imaging",
    "microlensing": "Microlensing",
    "timing": "Timing",
    "ttv": "Transit Timing Variations",
    "astrometry": "Astrometry",
}

EU_METHOD_MAP = {
    "primary transit": "Transit",
    "transit": "Transit",
    "radial velocity": "Radial Velocity",
    "imaging": "Imaging",
    "microlensing": "Microlensing",
    "pulsar": "Pulsar Timing",
    "ttv": "Transit Timing Variations",
    "astrometry": "Astrometry",
    "timing": "Timing",
}


def _download_text_with_deadline(
    url,
    *,
    params=None,
    connect_timeout=10,
    read_timeout=15,
    total_timeout=30,
):
    """Download a text response while enforcing a total wall-clock deadline."""
    deadline = time.monotonic() + total_timeout
    chunks = []
    with requests.get(
        url,
        params=params,
        headers=HTTP_HEADERS,
        timeout=(connect_timeout, read_timeout),
        stream=True,
    ) as response:
        response.raise_for_status()
        encoding = response.encoding or "utf-8"
        for chunk in response.iter_content(chunk_size=65536):
            if chunk:
                chunks.append(chunk)
            if time.monotonic() > deadline:
                raise requests.ReadTimeout(
                    f"Download from {url} exceeded total timeout of {total_timeout}s"
                )
    return b"".join(chunks).decode(encoding, errors="replace")


def _normalize_eu_method(method):
    """Normalize EU Exoplanet Catalogue detection_type values to standard names."""
    if pd.isna(method):
        return ""
    primary = str(method).split("#", 1)[0].strip()
    if not primary:
        return ""
    return EU_METHOD_MAP.get(primary.lower(), primary)


def _normalize_planet_name(name):
    """Normalize planet names for cross-catalog deduplication."""
    if pd.isna(name):
        return ""
    return re.sub(r"\s+", "", str(name).strip().lower())


def _parse_ra_to_deg(value):
    """Parse RA in sexagesimal ('HH MM SS.s') or numeric degrees into float degrees."""
    if pd.isna(value):
        return np.nan
    text = str(value).strip()
    if not text:
        return np.nan
    try:
        return float(text)
    except ValueError:
        parts = re.split(r"[:\s]+", text)
        if len(parts) < 2:
            return np.nan
        try:
            hours = float(parts[0])
            minutes = float(parts[1])
            seconds = float(parts[2]) if len(parts) >= 3 else 0.0
            return (hours + minutes / 60.0 + seconds / 3600.0) * 15.0
        except ValueError:
            return np.nan


def _parse_dec_to_deg(value):
    """Parse Dec in sexagesimal ('±DD MM SS.s') or numeric degrees into float degrees."""
    if pd.isna(value):
        return np.nan
    text = str(value).strip()
    if not text:
        return np.nan
    try:
        return float(text)
    except ValueError:
        sign = -1.0 if text.startswith("-") else 1.0
        parts = re.split(r"[:\s]+", text.lstrip("+-"))
        if len(parts) < 2:
            return np.nan
        try:
            degrees = float(parts[0])
            arcmin = float(parts[1])
            arcsec = float(parts[2]) if len(parts) >= 3 else 0.0
            return sign * (degrees + arcmin / 60.0 + arcsec / 3600.0)
        except ValueError:
            return np.nan


def _derive_host_star(planet_name):
    """Derive host star name from planet designation when not provided."""
    if pd.isna(planet_name):
        return ""
    text = str(planet_name).strip()
    return re.sub(r"\s+[b-z]$", "", text)


def _series_or_default(df, column, default=np.nan):
    """Return column from DataFrame if present, else a Series filled with default."""
    if column in df.columns:
        return df[column]
    return pd.Series(default, index=df.index)


class ExoplanetDataCollector:
    """Main class for collecting and integrating exoplanet data from multiple sources."""

    def __init__(self):
        self.nasa_data = None
        self.eu_data = None
        self.oec_data = None
        self.combined_data = None

    def load_demo_data(self, num_planets=100):
        """Load demo data for testing when network access is unavailable."""
        print("Loading demo data...")
        try:
            demo_df = generate_demo_data(num_planets)
            self.nasa_data = demo_df
            print(f"Successfully loaded {len(demo_df)} demo planets")
            return demo_df
        except (ValueError, KeyError, RuntimeError) as e:
            print(f"Error loading demo data: {e}")
            return None

    def fetch_nasa_exoplanet_archive(self):
        """
        Fetch data from the NASA Exoplanet Archive.
        Uses the Planetary Systems Composite Parameters (pscomppars) table.
        """
        print("Fetching NASA Exoplanet Archive data...")
        try:
            try:
                from astroquery.ipac.nexsci.nasa_exoplanet_archive import (
                    NasaExoplanetArchive,
                )
            except ImportError:
                from astroquery.nasa_exoplanet_archive import NasaExoplanetArchive

            self.nasa_data = NasaExoplanetArchive.query_criteria(
                table="pscomppars",
                select=NASA_SELECT_COLUMNS,
            ).to_pandas()

            print(f"Successfully fetched {len(self.nasa_data)} planets from NASA")
            return self.nasa_data
        except Exception as e:
            print(f"Error fetching NASA data: {e}")
            return None

    def fetch_eu_exoplanet_catalogue(self, total_timeout=30):
        """
        Fetch data from the EU Exoplanet Catalogue (exoplanet.eu).

        Uses the fast Paris Observatory VO TAP endpoint (`exoplanet.epn_core`)
        first, falling back to the legacy `/catalog/csv/` export with a strict
        wall-clock download deadline.
        """
        print("Fetching EU Exoplanet Catalogue data...")
        try:
            tap_text = _download_text_with_deadline(
                EU_TAP_URL,
                params={
                    "REQUEST": "doQuery",
                    "LANG": "ADQL",
                    "FORMAT": "csv",
                    "QUERY": EU_TAP_QUERY,
                },
                total_timeout=total_timeout,
            )
            df = pd.read_csv(StringIO(tap_text), on_bad_lines="skip")
            if len(df) > 0:
                self.eu_data = df
                print(
                    f"Successfully fetched {len(self.eu_data)} planets from EU catalogue (VO TAP)"
                )
                return self.eu_data
        except (requests.RequestException, pd.errors.ParserError, ValueError) as e:
            print(f"EU VO TAP fetch unavailable ({e}); falling back to CSV export...")

        try:
            csv_text = _download_text_with_deadline(
                EU_CATALOG_URL,
                total_timeout=total_timeout,
            )
            self.eu_data = pd.read_csv(StringIO(csv_text), on_bad_lines="skip")
            print(f"Successfully fetched {len(self.eu_data)} planets from EU catalogue")
            return self.eu_data
        except (requests.RequestException, pd.errors.ParserError, ValueError) as e:
            print(f"Error fetching EU data: {e}")
            return None

    def fetch_open_exoplanet_catalogue(self, total_timeout=30):
        """Fetch data from the Open Exoplanet Catalogue CSV table on GitHub."""
        print("Fetching Open Exoplanet Catalogue data...")
        try:
            csv_text = _download_text_with_deadline(
                OEC_CATALOG_URL,
                total_timeout=total_timeout,
            )
            self.oec_data = pd.read_csv(StringIO(csv_text), on_bad_lines="skip")
            print(f"Successfully fetched {len(self.oec_data)} planets from OEC")
            return self.oec_data
        except (requests.RequestException, pd.errors.ParserError, ValueError) as e:
            print(f"Error fetching OEC data: {e}")
            return None

    def _map_nasa_frame(self, df):
        if "data_source" in df.columns:
            # Already in unified schema (e.g. demo data)
            mapped = pd.DataFrame(index=df.index)
            text_cols = {"planet_name", "host_star", "discovery_method", "data_source"}
            for col in UNIFIED_COLUMNS:
                default = "" if col in text_cols else np.nan
                mapped[col] = _series_or_default(df, col, default)
            return mapped

        return pd.DataFrame(
            {
                "planet_name": _series_or_default(df, "pl_name", ""),
                "host_star": _series_or_default(df, "hostname", ""),
                "discovery_method": _series_or_default(df, "discoverymethod", ""),
                "discovery_year": _series_or_default(df, "disc_year"),
                "orbital_period_days": _series_or_default(df, "pl_orbper"),
                "planet_radius_jupiter": _series_or_default(df, "pl_radj"),
                "planet_mass_jupiter": _series_or_default(df, "pl_bmassj"),
                "orbital_distance_au": _series_or_default(df, "pl_orbsmax"),
                "eccentricity": _series_or_default(df, "pl_orbeccen"),
                "equilibrium_temp_k": _series_or_default(df, "pl_eqt"),
                "stellar_distance_pc": _series_or_default(df, "sy_dist"),
                "stellar_mass_solar": _series_or_default(df, "st_mass"),
                "stellar_radius_solar": _series_or_default(df, "st_rad"),
                "stellar_temp_k": _series_or_default(df, "st_teff"),
                "ra_deg": _series_or_default(df, "ra"),
                "dec_deg": _series_or_default(df, "dec"),
                "data_source": "NASA Exoplanet Archive",
            }
        )

    def _map_eu_frame(self, df):
        if "target_name" in df.columns:
            name_col = "target_name"
        elif "name" in df.columns:
            name_col = "name"
        else:
            name_col = "# name"

        period_col = "period" if "period" in df.columns else "orbital_period"

        mass_series = _series_or_default(df, "mass")
        for alt_mass_col in ("mass_sin_i", "mass_sini"):
            if alt_mass_col in df.columns:
                mass_series = mass_series.combine_first(df[alt_mass_col])

        methods = _series_or_default(df, "detection_type", "").apply(_normalize_eu_method)

        return pd.DataFrame(
            {
                "planet_name": _series_or_default(df, name_col, ""),
                "host_star": _series_or_default(df, "star_name", ""),
                "discovery_method": methods,
                "discovery_year": _series_or_default(df, "discovered"),
                "orbital_period_days": _series_or_default(df, period_col),
                "planet_radius_jupiter": _series_or_default(df, "radius"),
                "planet_mass_jupiter": mass_series,
                "orbital_distance_au": _series_or_default(df, "semi_major_axis"),
                "eccentricity": _series_or_default(df, "eccentricity"),
                "equilibrium_temp_k": _series_or_default(df, "temp_calculated"),
                "stellar_distance_pc": _series_or_default(df, "star_distance"),
                "stellar_mass_solar": _series_or_default(df, "star_mass"),
                "stellar_radius_solar": _series_or_default(df, "star_radius"),
                "stellar_temp_k": _series_or_default(df, "star_teff"),
                "ra_deg": _series_or_default(df, "ra"),
                "dec_deg": _series_or_default(df, "dec"),
                "data_source": "EU Exoplanet Catalogue",
            }
        )

    def _map_oec_frame(self, df):
        names = _series_or_default(df, "name", "")
        raw_methods = _series_or_default(df, "discoverymethod", "").fillna("")
        methods = raw_methods.apply(
            lambda m: OEC_METHOD_MAP.get(str(m).strip().lower(), str(m).strip())
        )

        return pd.DataFrame(
            {
                "planet_name": names,
                "host_star": names.apply(_derive_host_star),
                "discovery_method": methods,
                "discovery_year": _series_or_default(df, "discoveryyear"),
                "orbital_period_days": _series_or_default(df, "period"),
                "planet_radius_jupiter": _series_or_default(df, "radius"),
                "planet_mass_jupiter": _series_or_default(df, "mass"),
                "orbital_distance_au": _series_or_default(df, "semimajoraxis"),
                "eccentricity": _series_or_default(df, "eccentricity"),
                "equilibrium_temp_k": _series_or_default(df, "temperature"),
                "stellar_distance_pc": _series_or_default(df, "system_distance"),
                "stellar_mass_solar": _series_or_default(df, "hoststar_mass"),
                "stellar_radius_solar": _series_or_default(df, "hoststar_radius"),
                "stellar_temp_k": _series_or_default(df, "hoststar_temperature"),
                "ra_deg": _series_or_default(df, "system_rightascension").apply(_parse_ra_to_deg),
                "dec_deg": _series_or_default(df, "system_declination").apply(_parse_dec_to_deg),
                "data_source": "Open Exoplanet Catalogue",
            }
        )

    def create_unified_schema(self):
        """
        Create a unified schema from all fetched data sources.
        Deduplicates planets across catalogs in priority order: NASA > EU > OEC.
        """
        print("Creating unified data schema...")
        frames = []

        if self.nasa_data is not None and len(self.nasa_data) > 0:
            frames.append(self._map_nasa_frame(self.nasa_data))

        if self.eu_data is not None and len(self.eu_data) > 0:
            frames.append(self._map_eu_frame(self.eu_data))

        if self.oec_data is not None and len(self.oec_data) > 0:
            frames.append(self._map_oec_frame(self.oec_data))

        if not frames:
            self.combined_data = pd.DataFrame(columns=UNIFIED_COLUMNS)
            print("Created unified dataset with 0 planets")
            return self.combined_data

        combined = pd.concat(frames, ignore_index=True)
        combined["planet_name"] = combined["planet_name"].fillna("").astype(str).str.strip()
        combined = combined[combined["planet_name"] != ""].copy()

        # O(N) normalized deduplication preserving source priority (NASA > EU > OEC)
        combined["_norm_name"] = combined["planet_name"].map(_normalize_planet_name)
        combined = combined.drop_duplicates(subset=["_norm_name"], keep="first")
        combined = combined.drop(columns=["_norm_name"]).reset_index(drop=True)

        for col in NUMERIC_COLUMNS:
            combined[col] = pd.to_numeric(combined[col], errors="coerce")

        self.combined_data = combined
        print(f"Created unified dataset with {len(self.combined_data)} planets")
        return self.combined_data

    def enrich_data(self):
        """Add derived columns and enrich the dataset with physical calculations."""
        if self.combined_data is None or len(self.combined_data) == 0:
            print("No data to enrich. Run create_unified_schema() first.")
            return self.combined_data

        print("Enriching dataset with derived values...")
        df = self.combined_data

        # Convert radius to Earth radii (1 R_J = 11.209 R_Earth)
        if "planet_radius_jupiter" in df.columns:
            df["planet_radius_earth"] = df["planet_radius_jupiter"] * 11.209

        # Convert mass to Earth masses (1 M_J = 317.8 M_Earth)
        if "planet_mass_jupiter" in df.columns:
            df["planet_mass_earth"] = df["planet_mass_jupiter"] * 317.8

        # Calculate bulk density in g/cm^3 using Jupiter mean density (1.326 g/cm^3)
        if "planet_mass_jupiter" in df.columns and "planet_radius_jupiter" in df.columns:
            valid = (df["planet_mass_jupiter"] > 0) & (df["planet_radius_jupiter"] > 0)
            df["density_g_cm3"] = np.where(
                valid,
                (df["planet_mass_jupiter"] / (df["planet_radius_jupiter"] ** 3))
                * JUPITER_MEAN_DENSITY_G_CM3,
                np.nan,
            )

        # Classify planets by Earth radius
        if "planet_radius_earth" in df.columns:
            radii = df["planet_radius_earth"]
            df["planet_type"] = np.select(
                [
                    radii.isna(),
                    radii < 1.5,
                    radii < 2.0,
                    radii < 6.0,
                ],
                [
                    "Unknown",
                    "Rocky (Earth-like)",
                    "Super-Earth",
                    "Neptune-like",
                ],
                default="Jupiter-like",
            )

        # Simplified conservative habitable zone boundaries (0.95-1.37 AU scaled by sqrt(L/L_sun))
        if "stellar_radius_solar" in df.columns and "stellar_temp_k" in df.columns:
            stellar_luminosity = (df["stellar_radius_solar"] ** 2) * (
                (df["stellar_temp_k"] / 5778.0) ** 4
            )
            valid_lum = stellar_luminosity > 0
            safe_lum = np.where(valid_lum, stellar_luminosity, 0.0)
            sqrt_lum = np.where(valid_lum, np.sqrt(safe_lum), np.nan)
            df["hz_inner_au"] = 0.95 * sqrt_lum
            df["hz_outer_au"] = 1.37 * sqrt_lum

        # Check if orbit falls within estimated habitable zone
        if "orbital_distance_au" in df.columns and "hz_inner_au" in df.columns:
            df["in_habitable_zone"] = (
                (df["orbital_distance_au"] >= df["hz_inner_au"])
                & (df["orbital_distance_au"] <= df["hz_outer_au"])
            )

        # Convert equatorial sky coordinates (RA/Dec) + distance to 3D Cartesian parsecs
        if "ra_deg" in df.columns and "dec_deg" in df.columns:
            dist = df["stellar_distance_pc"].fillna(100.0)
            ra_rad = np.radians(df["ra_deg"])
            dec_rad = np.radians(df["dec_deg"])

            df["x_pc"] = dist * np.cos(dec_rad) * np.cos(ra_rad)
            df["y_pc"] = dist * np.cos(dec_rad) * np.sin(ra_rad)
            df["z_pc"] = dist * np.sin(dec_rad)

        print("Data enrichment complete!")
        return self.combined_data

    def save_data(self, filename="exoplanet_combined_data.csv"):
        """Save the combined dataset to CSV and JSON files."""
        if self.combined_data is None:
            print("No data to save.")
            return

        path = Path(filename)
        if path.suffix.lower() == ".json":
            json_path = path
            csv_path = path.with_suffix(".csv")
        else:
            csv_path = path
            json_path = path.with_suffix(".json")

        csv_path.parent.mkdir(parents=True, exist_ok=True)
        self.combined_data.to_csv(csv_path, index=False)
        print(f"Data saved to {csv_path}")

        self.combined_data.to_json(json_path, orient="records", indent=2)
        print(f"Data also saved to {json_path}")

    def get_statistics(self):
        """Print summary statistics about the combined dataset."""
        if self.combined_data is None or len(self.combined_data) == 0:
            print("No data available.")
            return

        df = self.combined_data
        print("\n" + "=" * 60)
        print("EXOPLANET DATABASE STATISTICS")
        print("=" * 60)

        print(f"\nTotal planets: {len(df)}")

        if "data_source" in df.columns:
            print("\nPlanets by source:")
            print(df["data_source"].value_counts())

        if "discovery_method" in df.columns:
            print("\nPlanets by discovery method:")
            print(df["discovery_method"].value_counts().head(10))

        if "discovery_year" in df.columns and df["discovery_year"].notna().any():
            print("\nDiscovery year range:")
            print(f"  First: {int(df['discovery_year'].min())}")
            print(f"  Latest: {int(df['discovery_year'].max())}")

        if "planet_type" in df.columns:
            print("\nPlanets by type:")
            print(df["planet_type"].value_counts())

        if "in_habitable_zone" in df.columns:
            hz_count = int(df["in_habitable_zone"].sum())
            print(f"\nPlanets in habitable zone: {hz_count}")

        print("\nData completeness:")
        key_columns = [
            "planet_radius_jupiter",
            "planet_mass_jupiter",
            "orbital_period_days",
            "orbital_distance_au",
        ]
        for col in key_columns:
            if col in df.columns:
                completeness = (1 - df[col].isna().sum() / len(df)) * 100
                print(f"  {col}: {completeness:.1f}%")

        print("=" * 60 + "\n")


def main():
    """Collect data from NASA and EU catalogs (falling back to demo data if offline)."""
    collector = ExoplanetDataCollector()

    success = False
    nasa_result = collector.fetch_nasa_exoplanet_archive()
    if nasa_result is not None and len(nasa_result) > 0:
        success = True

    eu_result = collector.fetch_eu_exoplanet_catalogue()
    if eu_result is not None and len(eu_result) > 0:
        success = True

    if not success:
        print("\n" + "!" * 70)
        print("! No network access or API errors - using demo data instead")
        print("!" * 70 + "\n")
        collector.load_demo_data()

    collector.create_unified_schema()
    collector.enrich_data()
    collector.get_statistics()
    collector.save_data()
    return collector


if __name__ == "__main__":
    main()
