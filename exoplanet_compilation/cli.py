"""
Command-line interface for Exoplanet Database Compilation.

Usage:
    exoplanet-compilation --collect      # Collect data from sources
    exoplanet-compilation --visualize    # Generate visualizations
    exoplanet-compilation --all          # Do both (default)
    exoplanet-compilation --stats        # Show statistics only
"""

import argparse
from pathlib import Path

import pandas as pd

from exoplanet_compilation.data_sources import ExoplanetDataCollector
from exoplanet_compilation.visualizations import ExoplanetVisualizer


def collect_data(
    output_file="exoplanet_combined_data.csv",
    include_oec=False,
    use_demo=False,
):
    """Collect and integrate exoplanet data."""
    print("\n" + "=" * 70)
    print(" EXOPLANET DATA COLLECTION")
    print("=" * 70 + "\n")

    collector = ExoplanetDataCollector()

    if use_demo:
        print("Step 1: Loading demo data...")
        collector.load_demo_data()
        step_num = 2
    else:
        success = False

        print("Step 1: Fetching data from NASA Exoplanet Archive...")
        nasa_data = collector.fetch_nasa_exoplanet_archive()
        if nasa_data is not None and len(nasa_data) > 0:
            success = True

        print("\nStep 2: Fetching data from EU Exoplanet Catalogue...")
        eu_data = collector.fetch_eu_exoplanet_catalogue()
        if eu_data is not None and len(eu_data) > 0:
            success = True

        step_num = 3
        if include_oec:
            print(f"\nStep {step_num}: Fetching data from Open Exoplanet Catalogue...")
            oec_data = collector.fetch_open_exoplanet_catalogue()
            if oec_data is not None and len(oec_data) > 0:
                success = True
            step_num += 1

        if not success:
            print("\n" + "!" * 70)
            print("! No network access or API errors - using demo data instead")
            print("!" * 70 + "\n")
            print(f"Step {step_num}: Loading demo data...")
            collector.load_demo_data()
            step_num += 1

    print(f"\nStep {step_num}: Creating unified schema...")
    collector.create_unified_schema()

    print(f"\nStep {step_num + 1}: Enriching data with derived values...")
    collector.enrich_data()

    print(f"\nStep {step_num + 2}: Saving data...")
    collector.save_data(output_file)

    print(f"\nStep {step_num + 3}: Generating statistics...")
    collector.get_statistics()

    print("\n" + "=" * 70)
    print(" DATA COLLECTION COMPLETE!")
    print("=" * 70 + "\n")

    return collector.combined_data


def generate_visualizations(
    data_file="exoplanet_combined_data.csv",
    output_dir=".",
    include_plotlyjs="cdn",
):
    """Generate all visualizations from a saved CSV file."""
    print("\n" + "=" * 70)
    print(" EXOPLANET VISUALIZATION GENERATION")
    print("=" * 70 + "\n")

    try:
        data = pd.read_csv(data_file)
        print(f"Loaded {len(data)} planets from {data_file}\n")
    except FileNotFoundError:
        print(f"Error: {data_file} not found!")
        print("Please run with --collect first to collect data.")
        return

    viz = ExoplanetVisualizer(
        data, output_dir=output_dir, include_plotlyjs=include_plotlyjs
    )
    viz.generate_all_visualizations()

    out = Path(output_dir)
    print("\n" + "=" * 70)
    print(" VISUALIZATION GENERATION COMPLETE!")
    print("=" * 70 + "\n")
    print(f"Generated files in {out.resolve()}:")
    print("  - exoplanet_3d_view.html")
    print("  - exoplanet_mass_radius.html")
    print("  - exoplanet_discovery_timeline.html")
    print("  - exoplanet_habitable_zone.html")
    print("  - exoplanet_dashboard.html")
    print("  - detection_methods.png")
    print("  - stellar_properties.png")
    print("\nOpen the HTML files in your web browser for interactive visualizations!\n")


def show_statistics(data_file="exoplanet_combined_data.csv"):
    """Show statistics only for an existing dataset."""
    try:
        data = pd.read_csv(data_file)
        collector = ExoplanetDataCollector()
        collector.combined_data = data
        collector.get_statistics()
    except FileNotFoundError:
        print(f"Error: {data_file} not found!")
        print("Please run with --collect first to collect data.")


def main(argv=None):
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Exoplanet Database Compilation & Visualization Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  exoplanet-compilation                    # Run full pipeline (collect + visualize)
  exoplanet-compilation --collect          # Collect data only
  exoplanet-compilation --include-oec      # Include Open Exoplanet Catalogue
  exoplanet-compilation --demo             # Use synthetic offline demo data
  exoplanet-compilation --visualize        # Generate visualizations only
  exoplanet-compilation --stats            # Show statistics only
        """,
    )

    parser.add_argument(
        "--collect", action="store_true", help="Collect data from exoplanet catalogs"
    )
    parser.add_argument(
        "--visualize", action="store_true", help="Generate visualizations"
    )
    parser.add_argument("--stats", action="store_true", help="Show statistics only")
    parser.add_argument(
        "--all", action="store_true", help="Run full pipeline (collect + visualize)"
    )
    parser.add_argument(
        "--include-oec",
        action="store_true",
        help="Also fetch from the Open Exoplanet Catalogue on GitHub",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use offline synthetic demo data instead of querying live APIs",
    )
    parser.add_argument(
        "--output",
        default="exoplanet_combined_data.csv",
        help="Output CSV path for combined data (default: exoplanet_combined_data.csv)",
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory for generated visualization files (default: current directory)",
    )
    parser.add_argument(
        "--standalone-html",
        action="store_true",
        help="Embed full Plotly.js bundle inside HTML outputs (~4.8 MB each) for offline use",
    )

    args = parser.parse_args(argv)

    if not any([args.collect, args.visualize, args.stats, args.all]):
        args.all = True

    plotlyjs = True if args.standalone_html else "cdn"

    if args.stats:
        show_statistics(args.output)
    elif args.collect and not args.visualize:
        collect_data(args.output, include_oec=args.include_oec, use_demo=args.demo)
    elif args.visualize and not args.collect:
        generate_visualizations(
            args.output, output_dir=args.output_dir, include_plotlyjs=plotlyjs
        )
    else:
        collect_data(args.output, include_oec=args.include_oec, use_demo=args.demo)
        generate_visualizations(
            args.output, output_dir=args.output_dir, include_plotlyjs=plotlyjs
        )

    print("\nAll done! Check the generated files for results.\n")


if __name__ == "__main__":
    main()
