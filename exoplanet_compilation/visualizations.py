"""
Exoplanet Data Visualization Module.

Provides interactive (Plotly) and static (Matplotlib/Seaborn) visualizations:
- 3D spatial view of exoplanet positions
- Mass-radius diagram
- Discovery timeline by detection method
- Detection method breakdown
- Habitable zone analysis
- Host star properties
- Combined interactive dashboard
"""

from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns
from plotly.subplots import make_subplots


class ExoplanetVisualizer:
    """Main class for creating exoplanet data visualizations."""

    def __init__(self, data, output_dir=".", include_plotlyjs="cdn"):
        """
        Initialize visualizer with exoplanet data.

        Parameters
        ----------
        data : pandas.DataFrame
            Combined exoplanet dataset.
        output_dir : str or Path
            Directory where saved plot files will be written (default: current dir).
        include_plotlyjs : str or bool
            Passed to Plotly's `write_html` (default: 'cdn' for compact HTML files;
            use True for self-contained offline HTML).
        """
        self.data = data
        self.output_dir = Path(output_dir)
        self.include_plotlyjs = include_plotlyjs

    def _output_path(self, filename):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        return self.output_dir / filename

    def _save_plotly(self, fig, filename):
        path = self._output_path(filename)
        fig.write_html(path, include_plotlyjs=self.include_plotlyjs)
        print(f"Saved to {path}")

    def plot_3d_galaxy_view(self, save_html=True):
        """Create interactive 3D visualization of exoplanet positions in space."""
        print("Creating 3D galaxy view...")

        plot_data = self.data.dropna(subset=["x_pc", "y_pc", "z_pc"]).copy()
        color_column = (
            "planet_type" if "planet_type" in plot_data.columns else "discovery_method"
        )
        if color_column in plot_data.columns:
            plot_data[color_column] = plot_data[color_column].fillna("Unknown")

        fig = px.scatter_3d(
            plot_data,
            x="x_pc",
            y="y_pc",
            z="z_pc",
            color=color_column if color_column in plot_data.columns else None,
            hover_name="planet_name" if "planet_name" in plot_data.columns else None,
            title="3D Distribution of Exoplanets in Space",
            labels={
                "x_pc": "X (parsecs)",
                "y_pc": "Y (parsecs)",
                "z_pc": "Z (parsecs)",
                color_column: color_column.replace("_", " ").title(),
            },
            opacity=0.8,
        )
        fig.update_traces(marker={"size": 4})

        # Add Sun at origin
        fig.add_trace(
            go.Scatter3d(
                x=[0],
                y=[0],
                z=[0],
                mode="markers",
                marker={"size": 10, "color": "yellow", "symbol": "diamond"},
                name="Sun",
                hovertext="Solar System",
            )
        )

        fig.update_layout(
            scene={
                "xaxis_title": "X (parsecs)",
                "yaxis_title": "Y (parsecs)",
                "zaxis_title": "Z (parsecs)",
                "bgcolor": "rgb(10, 10, 30)",
            },
            showlegend=True,
            height=800,
            paper_bgcolor="rgb(20, 20, 40)",
            font={"color": "white"},
        )

        if save_html:
            self._save_plotly(fig, "exoplanet_3d_view.html")

        return fig

    def plot_mass_radius_diagram(self, save_html=True):
        """Create log-log mass-radius diagram with planet type classifications."""
        print("Creating mass-radius diagram...")

        plot_data = self.data.dropna(
            subset=["planet_mass_earth", "planet_radius_earth"]
        )
        plot_data = plot_data[
            (plot_data["planet_mass_earth"] > 0) & (plot_data["planet_radius_earth"] > 0)
        ]

        fig = px.scatter(
            plot_data,
            x="planet_mass_earth",
            y="planet_radius_earth",
            color="planet_type" if "planet_type" in plot_data.columns else None,
            log_x=True,
            log_y=True,
            hover_data=["planet_name", "host_star", "discovery_method"],
            title="Exoplanet Mass-Radius Diagram",
            labels={
                "planet_mass_earth": "Mass (Earth masses)",
                "planet_radius_earth": "Radius (Earth radii)",
                "planet_type": "Planet Type",
            },
            color_discrete_sequence=px.colors.qualitative.Set2,
        )

        # Reference lines for Earth and Jupiter
        fig.add_hline(
            y=1, line_dash="dash", line_color="green", annotation_text="Earth radius"
        )
        fig.add_vline(
            x=1, line_dash="dash", line_color="green", annotation_text="Earth mass"
        )
        fig.add_hline(
            y=11.209,
            line_dash="dash",
            line_color="orange",
            annotation_text="Jupiter radius",
        )
        fig.add_vline(
            x=317.8,
            line_dash="dash",
            line_color="orange",
            annotation_text="Jupiter mass",
        )

        fig.update_layout(height=700, hovermode="closest", template="plotly_dark")

        if save_html:
            self._save_plotly(fig, "exoplanet_mass_radius.html")

        return fig

    def plot_discovery_timeline(self, save_html=True):
        """Visualize exoplanet discoveries over time by detection method."""
        print("Creating discovery timeline...")

        plot_data = self.data.dropna(subset=["discovery_year"]).copy()
        plot_data["discovery_method"] = plot_data["discovery_method"].fillna("Unknown")

        timeline = (
            plot_data.groupby(["discovery_year", "discovery_method"])
            .size()
            .reset_index(name="count")
        )

        max_year = max(
            int(plot_data["discovery_year"].max()) if len(plot_data) > 0 else datetime.now().year,
            datetime.now().year,
        )
        min_year = min(
            int(plot_data["discovery_year"].min()) if len(plot_data) > 0 else 1990,
            1990,
        )

        fig = px.area(
            timeline,
            x="discovery_year",
            y="count",
            color="discovery_method",
            title="Exoplanet Discoveries Over Time by Detection Method",
            labels={
                "discovery_year": "Year",
                "count": "Number of Discoveries",
                "discovery_method": "Detection Method",
            },
            color_discrete_sequence=px.colors.qualitative.Plotly,
        )

        fig.update_layout(
            height=600,
            hovermode="x unified",
            template="plotly_dark",
            xaxis={"range": [min_year, max_year + 1]},
        )

        if save_html:
            self._save_plotly(fig, "exoplanet_discovery_timeline.html")

        return fig

    def plot_detection_methods(self, save_png=True):
        """Create pie chart and bar chart of detection methods."""
        print("Creating detection method analysis...")

        method_counts = self.data["discovery_method"].dropna().value_counts()

        with sns.axes_style("darkgrid"):
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

            # Group very small slices for a readable pie chart
            if len(method_counts) > 6:
                top_methods = method_counts.iloc[:5]
                other_count = method_counts.iloc[5:].sum()
                pie_counts = pd.concat([top_methods, pd.Series({"Other": other_count})])
            else:
                pie_counts = method_counts

            pie_colors = sns.color_palette("husl", len(pie_counts))
            ax1.pie(
                pie_counts.values,
                labels=pie_counts.index,
                autopct="%1.1f%%",
                colors=pie_colors,
                startangle=90,
            )
            ax1.set_title(
                "Exoplanet Detection Methods Distribution",
                fontsize=14,
                fontweight="bold",
            )

            bar_colors = sns.color_palette("husl", len(method_counts.head(10)))
            method_counts.head(10).plot(kind="barh", ax=ax2, color=bar_colors)
            ax2.invert_yaxis()
            ax2.set_xlabel("Number of Planets", fontsize=12)
            ax2.set_title("Top Detection Methods (Count)", fontsize=14, fontweight="bold")
            ax2.grid(axis="x", alpha=0.3)

            plt.tight_layout()
            if save_png:
                out_path = self._output_path("detection_methods.png")
                fig.savefig(out_path, dpi=300, bbox_inches="tight")
                print(f"Saved to {out_path}")

        return fig

    def plot_habitable_zone_analysis(self, save_html=True):
        """Visualize planets in the habitable zone."""
        print("Creating habitable zone analysis...")

        required = ["orbital_distance_au", "equilibrium_temp_k", "planet_radius_earth"]
        plot_data = self.data.dropna(subset=required).copy()
        plot_data = plot_data[
            (plot_data["orbital_distance_au"] > 0)
            & (plot_data["planet_radius_earth"] > 0)
        ]

        if "in_habitable_zone" not in plot_data.columns:
            plot_data["in_habitable_zone"] = False
        else:
            plot_data["in_habitable_zone"] = plot_data["in_habitable_zone"].fillna(False)

        fig = px.scatter(
            plot_data,
            x="orbital_distance_au",
            y="equilibrium_temp_k",
            color="in_habitable_zone",
            size="planet_radius_earth",
            hover_data=["planet_name", "host_star", "planet_type"],
            log_x=True,
            title="Exoplanet Orbital Distance vs. Temperature (Habitable Zone)",
            labels={
                "orbital_distance_au": "Orbital Distance (AU)",
                "equilibrium_temp_k": "Equilibrium Temperature (K)",
                "in_habitable_zone": "In Habitable Zone",
                "planet_radius_earth": "Radius (Earth radii)",
            },
            color_discrete_map={True: "green", False: "gray"},
        )

        # Liquid water temperature band (273-373 K)
        fig.add_hrect(
            y0=273,
            y1=373,
            fillcolor="green",
            opacity=0.2,
            layer="below",
            line_width=0,
            annotation_text="Habitable Zone (Water)",
            annotation_position="top left",
        )

        fig.update_layout(height=700, hovermode="closest", template="plotly_dark")

        if save_html:
            self._save_plotly(fig, "exoplanet_habitable_zone.html")

        return fig

    def plot_stellar_properties(self, save_png=True):
        """Analyze host star properties."""
        print("Creating stellar properties analysis...")

        plot_data = self.data.dropna(subset=["stellar_mass_solar", "stellar_temp_k"])

        with sns.axes_style("darkgrid"):
            fig, axes = plt.subplots(2, 2, figsize=(16, 12))

            # Stellar mass distribution
            axes[0, 0].hist(
                plot_data["stellar_mass_solar"],
                bins=50,
                color="orange",
                alpha=0.7,
                edgecolor="black",
            )
            axes[0, 0].axvline(1.0, color="red", linestyle="--", linewidth=2, label="Sun")
            axes[0, 0].set_xlabel("Stellar Mass (Solar masses)", fontsize=11)
            axes[0, 0].set_ylabel("Count", fontsize=11)
            axes[0, 0].set_title(
                "Distribution of Host Star Masses", fontsize=12, fontweight="bold"
            )
            axes[0, 0].legend()
            axes[0, 0].grid(alpha=0.3)

            # Stellar temperature distribution
            axes[0, 1].hist(
                plot_data["stellar_temp_k"],
                bins=50,
                color="skyblue",
                alpha=0.7,
                edgecolor="black",
            )
            axes[0, 1].axvline(
                5778, color="red", linestyle="--", linewidth=2, label="Sun"
            )
            axes[0, 1].set_xlabel("Stellar Temperature (K)", fontsize=11)
            axes[0, 1].set_ylabel("Count", fontsize=11)
            axes[0, 1].set_title(
                "Distribution of Host Star Temperatures", fontsize=12, fontweight="bold"
            )
            axes[0, 1].legend()
            axes[0, 1].grid(alpha=0.3)

            # Simplified HR Diagram
            axes[1, 0].scatter(
                plot_data["stellar_temp_k"],
                plot_data["stellar_mass_solar"],
                alpha=0.5,
                s=20,
                c="purple",
            )
            axes[1, 0].scatter(
                5778,
                1.0,
                color="yellow",
                s=200,
                marker="*",
                edgecolors="red",
                linewidths=2,
                label="Sun",
                zorder=5,
            )
            axes[1, 0].set_xlabel("Stellar Temperature (K)", fontsize=11)
            axes[1, 0].set_ylabel("Stellar Mass (Solar masses)", fontsize=11)
            axes[1, 0].set_title(
                "Simplified HR Diagram of Host Stars", fontsize=12, fontweight="bold"
            )
            axes[1, 0].invert_xaxis()
            axes[1, 0].legend()
            axes[1, 0].grid(alpha=0.3)

            # Distance distribution
            dist_data = self.data.dropna(subset=["stellar_distance_pc"])
            dist_data = dist_data[dist_data["stellar_distance_pc"] >= 0]
            if len(dist_data) > 0:
                q95 = float(dist_data["stellar_distance_pc"].quantile(0.95))
                axes[1, 1].hist(
                    dist_data["stellar_distance_pc"],
                    bins=50,
                    range=(0, q95) if q95 > 0 else None,
                    color="green",
                    alpha=0.7,
                    edgecolor="black",
                )
                if q95 > 0:
                    axes[1, 1].set_xlim(0, q95)
            axes[1, 1].set_xlabel("Distance (parsecs)", fontsize=11)
            axes[1, 1].set_ylabel("Count", fontsize=11)
            axes[1, 1].set_title(
                "Distribution of Host Star Distances", fontsize=12, fontweight="bold"
            )
            axes[1, 1].grid(alpha=0.3)

            plt.tight_layout()
            if save_png:
                out_path = self._output_path("stellar_properties.png")
                fig.savefig(out_path, dpi=300, bbox_inches="tight")
                print(f"Saved to {out_path}")

        return fig

    def create_dashboard(self, save_html=True):
        """Create a comprehensive interactive dashboard with multiple views."""
        print("Creating comprehensive dashboard...")

        method_counts = self.data["discovery_method"].dropna().value_counts().head(8)
        type_counts = self.data["planet_type"].dropna().value_counts()

        fig = make_subplots(
            rows=2,
            cols=2,
            subplot_titles=(
                "Detection Methods",
                "Planet Types",
                "Discovery Timeline",
                "Mass vs Radius",
            ),
            specs=[
                [{"type": "pie"}, {"type": "pie"}],
                [{"type": "scatter"}, {"type": "scatter"}],
            ],
            vertical_spacing=0.12,
            horizontal_spacing=0.1,
        )

        # 1. Detection methods pie
        fig.add_trace(
            go.Pie(
                labels=method_counts.index,
                values=method_counts.values,
                name="Detection Methods",
            ),
            row=1,
            col=1,
        )

        # 2. Planet types pie
        fig.add_trace(
            go.Pie(
                labels=type_counts.index,
                values=type_counts.values,
                name="Planet Types",
            ),
            row=1,
            col=2,
        )

        # 3. Discovery timeline
        timeline_data = self.data.dropna(subset=["discovery_year"])
        yearly_counts = (
            timeline_data.groupby("discovery_year").size().reset_index(name="count")
        )
        fig.add_trace(
            go.Scatter(
                x=yearly_counts["discovery_year"],
                y=yearly_counts["count"],
                mode="lines+markers",
                name="Discoveries",
                line={"color": "cyan", "width": 3},
            ),
            row=2,
            col=1,
        )

        # 4. Mass vs Radius
        mr_data = self.data.dropna(subset=["planet_mass_earth", "planet_radius_earth"])
        mr_data = mr_data[
            (mr_data["planet_mass_earth"] > 0) & (mr_data["planet_radius_earth"] > 0)
        ]
        fig.add_trace(
            go.Scatter(
                x=mr_data["planet_mass_earth"],
                y=mr_data["planet_radius_earth"],
                mode="markers",
                name="Planets",
                marker={"size": 5, "opacity": 0.6, "color": "orange"},
                text=mr_data["planet_name"],
            ),
            row=2,
            col=2,
        )

        fig.update_xaxes(title_text="Year", row=2, col=1)
        fig.update_yaxes(title_text="Count", row=2, col=1)
        fig.update_xaxes(title_text="Mass (Earth)", type="log", row=2, col=2)
        fig.update_yaxes(title_text="Radius (Earth)", type="log", row=2, col=2)

        fig.update_layout(
            title_text="Exoplanet Data Dashboard",
            showlegend=False,
            height=900,
            template="plotly_dark",
        )

        if save_html:
            self._save_plotly(fig, "exoplanet_dashboard.html")

        return fig

    def generate_all_visualizations(self):
        """Generate all available visualizations."""
        print("\n" + "=" * 60)
        print("GENERATING ALL VISUALIZATIONS")
        print("=" * 60 + "\n")

        self.plot_3d_galaxy_view()
        self.plot_mass_radius_diagram()
        self.plot_discovery_timeline()
        fig_methods = self.plot_detection_methods()
        plt.close(fig_methods)
        self.plot_habitable_zone_analysis()
        fig_stellar = self.plot_stellar_properties()
        plt.close(fig_stellar)
        self.create_dashboard()

        print("\n" + "=" * 60)
        print("ALL VISUALIZATIONS COMPLETE!")
        print("=" * 60 + "\n")


def main():
    """Generate visualizations from exoplanet_combined_data.csv."""
    try:
        data = pd.read_csv("exoplanet_combined_data.csv")
        print(f"Loaded {len(data)} planets from exoplanet_combined_data.csv")
    except FileNotFoundError:
        print("Error: exoplanet_combined_data.csv not found.")
        print("Please run `exoplanet-compilation --collect` first to collect data.")
        return

    viz = ExoplanetVisualizer(data)
    viz.generate_all_visualizations()


if __name__ == "__main__":
    main()
