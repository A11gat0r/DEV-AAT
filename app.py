
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

from analysis_utils import METRICS, latest_by_country


# --------------------------------------------------
# PAGE SETTINGS AND VISUAL STYLE
# --------------------------------------------------

st.set_page_config(page_title="Econolytics | BRICS × G7", page_icon="🌍", layout="wide")
st.markdown("""
<style>
    .block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px;}
    [data-testid="stMetric"] {background:#f4f7fb; border:1px solid #e2e8f0; padding:16px 18px; border-radius:12px;}
    [data-testid="stMetricLabel"] {color:#52647a;}
    h1, h2, h3 {letter-spacing:-.02em;}
    div[data-testid="stTabs"] button {font-weight:600;}
</style>
""", unsafe_allow_html=True)

GROUP_COLORS = {"Emerging": "#D97706", "Established": "#2563EB"}
CHART_LABELS = {"country": "Country", "year": "Year", "group": "Economic group"}
BASE = Path(__file__).resolve().parent
DATA_PATH = BASE / "data" / "processed" / "economic_data_clean.csv"

st.title("🌍 Econolytics")
st.markdown("### BRICS and G7: comparing economic paths")
st.caption("Explore growth, income, development, and structural change across 12 emerging and 7 established economies (2000–2024). Group labels are analytical choices for this project.")

if not DATA_PATH.exists():
    st.error("Cleaned dataset not found. Run the data pipeline to create it.")
    st.code("python fetch_data.py\npython preprocess.py")
    st.stop()

df = pd.read_csv(DATA_PATH)
df["year"] = pd.to_numeric(df["year"], errors="coerce")
for column in METRICS:
    if column in df.columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")
df = df.dropna(subset=["year", "country"]).sort_values(["country", "year"])
available_metrics = [c for c in METRICS if c in df.columns and df[c].notna().any()]
if not available_metrics:
    st.error("No usable economic indicators were found.")
    st.stop()

# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------

st.sidebar.header("Analysis controls")
st.sidebar.caption("Choose groups, countries, years, and an indicator.")

groups = sorted(df["group"].dropna().unique())
group_options = ["Both groups", *groups]
selected_group_option = st.sidebar.radio("Country set", group_options, horizontal=False)
selected_groups = groups if selected_group_option == "Both groups" else [selected_group_option]

min_year = int(df["year"].min())
max_year = int(df["year"].max())

year_range = st.sidebar.slider(
    "Select year range",
    min_year,
    max_year,
    (min_year, max_year)
)

group_countries = sorted(df.loc[df["group"].isin(selected_groups), "country"].unique())
country_selection = st.sidebar.radio(
    "Countries to include",
    ["All countries in selected group(s)", "Choose specific countries"],
    key="country_selection_mode"
)
if country_selection == "Choose specific countries":
    selected_countries = st.sidebar.pills(
        "Select countries",
        options=group_countries,
        selection_mode="multi",
        default=group_countries,
        key="selected_country_pills"
    )
else:
    selected_countries = group_countries

selected_metric = st.sidebar.selectbox(
    "Select primary indicator",
    available_metrics,
    format_func=lambda x: METRICS[x]
)


# Apply filters
view = df[
    df["year"].between(year_range[0], year_range[1])
    & df["country"].isin(selected_countries)
    & df["group"].isin(selected_groups)
].copy()

if view.empty:
    st.warning("No data available. Please select at least one country.")
    st.stop()

latest = latest_by_country(view)


# --------------------------------------------------
# DASHBOARD TABS
# --------------------------------------------------

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "BRICS vs G7",
    "Country Profiles",
    "Country Comparison",
    "Statistical Analysis",
    "Data Explorer"
])


# --------------------------------------------------
# 1. OVERVIEW
# --------------------------------------------------

with tab1:

    st.subheader("Group-level economic paths")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Countries in view", view["country"].nunique())
    col2.metric("Years covered", view["year"].nunique())
    col3.metric("Country-year records", len(view))
    col4.metric("Indicator", METRICS[selected_metric])

    st.divider()
    st.subheader("Latest country values")

    fig = px.bar(
        latest,
        x="country",
        y=selected_metric,
        color="group",
        title=METRICS[selected_metric],
        labels={
            **CHART_LABELS,
            selected_metric: METRICS[selected_metric]
        },
        color_discrete_map=GROUP_COLORS
    )

    st.plotly_chart(fig, use_container_width=True)

    valid_latest = latest.dropna(subset=[selected_metric])
    if not valid_latest.empty:
        highest = valid_latest.loc[valid_latest[selected_metric].idxmax()]
        lowest = valid_latest.loc[valid_latest[selected_metric].idxmin()]
        with st.container(border=True):
            st.markdown("**Latest-value inference**")
            st.write(f"Among the selected countries, {highest['country']} has the highest latest available {METRICS[selected_metric].lower()} ({highest[selected_metric]:,.2f}); {lowest['country']} has the lowest ({lowest[selected_metric]:,.2f}).")
            st.caption("Latest values can refer to different years when source coverage differs. Use the year range and country table to check comparability.")

    st.subheader("Trend comparison")
    trend_mode = st.radio("View trend as", ["Actual values", "Indexed to first available year (100)"], horizontal=True)
    trend_data = view.groupby(["year", "group"], as_index=False).agg(
        **{selected_metric: (selected_metric, "mean"), "countries_with_data": (selected_metric, "count")}
    )
    trend_label = METRICS[selected_metric]
    if trend_mode.startswith("Indexed"):
        trend_data["indexed_value"] = trend_data.groupby("group")[selected_metric].transform(
            lambda values: values / values.dropna().iloc[0] * 100 if values.notna().any() and values.dropna().iloc[0] != 0 else values * float("nan")
        )
        plot_metric = "indexed_value"
        trend_label = "Index (first available year = 100)"
    else:
        plot_metric = selected_metric
    fig = px.line(trend_data, x="year", y=plot_metric, color="group", markers=True,
                  title=f"{trend_label} by economic group", labels={**CHART_LABELS, plot_metric: trend_label},
                  color_discrete_map=GROUP_COLORS)
    fig.update_layout(legend_title_text="Group", hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Group values are unweighted means across available countries. Indexed values compare proportional change from each group's first available observation; they do not compare absolute levels.")
    with st.expander("Coverage behind group averages"):
        counts = trend_data.pivot(index="year", columns="group", values="countries_with_data").fillna(0).astype(int)
        st.dataframe(counts, use_container_width=True)
    with st.container(border=True):
        st.markdown("**How to read this analysis**")
        if trend_mode.startswith("Indexed"):
            st.write("A rising index means the group's average indicator increased relative to its own starting value. Compare slopes and percentage changes; the lines do not show which group has the higher absolute level.")
        else:
            st.write("The line shows the unweighted group average in the indicator's original units. Compare levels and direction, while checking the coverage table for the number of countries behind each year.")
        st.caption("This descriptive comparison cannot establish that group membership caused the observed difference.")


# --------------------------------------------------
# 2. COUNTRY PROFILES
# --------------------------------------------------

with tab2:

    st.subheader("Explore an Individual Country")

    countries = sorted(view["country"].unique())

    chosen_country = st.selectbox(
        "Choose a country",
        countries
    )

    country_data = view[
        view["country"] == chosen_country
    ].sort_values("year")

    st.write("Economic group:", country_data["group"].iloc[0])

    country_metric = st.selectbox(
        "Choose an indicator",
        available_metrics,
        format_func=lambda x: METRICS[x],
        key="country_metric"
    )

    fig = px.line(
        country_data,
        x="year",
        y=country_metric,
        markers=True,
        title=f"{chosen_country}: {METRICS[country_metric]}",
        labels={
            **CHART_LABELS,
            country_metric: METRICS[country_metric]
        }
    )

    st.plotly_chart(fig, use_container_width=True)

    country_values = country_data.dropna(subset=[country_metric]).sort_values("year")
    if len(country_values) >= 2:
        first = country_values.iloc[0]
        last = country_values.iloc[-1]
        change = last[country_metric] - first[country_metric]
        pct_change = (change / abs(first[country_metric]) * 100) if first[country_metric] != 0 else None
        with st.container(border=True):
            st.markdown("**What this profile suggests**")
            pct_text = f" ({pct_change:+.1f}%)" if pct_change is not None else ""
            st.write(f"{chosen_country}'s {METRICS[country_metric].lower()} changed from {first[country_metric]:,.2f} in {int(first['year'])} to {last[country_metric]:,.2f} in {int(last['year'])}, a net change of {change:+,.2f}{pct_text}.")
            st.caption("This summarizes endpoints only; it does not explain why the indicator changed or whether the path was steady.")

    st.subheader("Country Data")

    st.dataframe(
        country_data,
        use_container_width=True
    )


# --------------------------------------------------
# 3. COUNTRY COMPARISON
# --------------------------------------------------

with tab3:

    st.subheader("Compare Countries")

    comparison_metric = st.selectbox(
        "Select an indicator to compare",
        available_metrics,
        format_func=lambda x: METRICS[x],
        key="comparison_metric"
    )

    # Compare trends across countries
    fig = px.line(
        view,
        x="year",
        y=comparison_metric,
        color="country",
        markers=True,
        title=f"{METRICS[comparison_metric]} Across Countries",
        labels={
            **CHART_LABELS,
            comparison_metric: METRICS[comparison_metric]
        }
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Income convergence")
    if "gdp_per_capita_ppp" in available_metrics:
        ppp = view.dropna(subset=["gdp_per_capita_ppp"]).copy()
        established = ppp[ppp["group"] == "Established"].groupby("year")["gdp_per_capita_ppp"].mean()
        emerging = ppp[ppp["group"] == "Emerging"].groupby("year")["gdp_per_capita_ppp"].mean()
        convergence = pd.concat([emerging.rename("Emerging mean"), established.rename("Established mean")], axis=1).reset_index()
        convergence["Emerging / Established"] = convergence["Emerging mean"] / convergence["Established mean"] * 100
        fig = px.line(convergence, x="year", y="Emerging / Established", markers=True,
                      title="Emerging group mean GDP per capita PPP as % of established group mean",
                      labels={"year": "Year", "Emerging / Established": "Percent of established mean"})
        fig.add_hline(y=100, line_dash="dash", line_color="#64748b")
        st.plotly_chart(fig, use_container_width=True)
        convergence_valid = convergence.dropna(subset=["Emerging / Established"])
        if len(convergence_valid) >= 2:
            first_ratio = convergence_valid.iloc[0]["Emerging / Established"]
            last_ratio = convergence_valid.iloc[-1]["Emerging / Established"]
            with st.container(border=True):
                st.markdown("**Income convergence inference**")
                direction = "narrowed" if last_ratio > first_ratio else "widened" if last_ratio < first_ratio else "was unchanged"
                st.write(f"The emerging-to-established PPP income ratio {direction} from {first_ratio:.1f}% in {int(convergence_valid.iloc[0]['year'])} to {last_ratio:.1f}% in {int(convergence_valid.iloc[-1]['year'])}.")
                st.caption("An increasing ratio indicates relative convergence in group means; it does not mean every emerging economy converged, and the comparison is descriptive.")
    else:
        st.info("GDP per capita PPP is not available in this dataset.")

    # Compare latest available values
    st.subheader("Latest Available Values")

    comparison_data = latest.dropna(
        subset=[comparison_metric]
    ).sort_values(
        comparison_metric,
        ascending=False
    )

    fig = px.bar(
        comparison_data,
        x="country",
        y=comparison_metric,
        color="group",
        title="Country Comparison",
        labels={
            **CHART_LABELS,
            comparison_metric: METRICS[comparison_metric]
        },
        color_discrete_map=GROUP_COLORS
    )

    st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# 4. STATISTICAL ANALYSIS
# --------------------------------------------------

with tab4:

    st.subheader("Descriptive Statistics")

    group_summary = view.groupby("group")[selected_metric].agg(["count", "mean", "median", "std"]).round(2)
    st.write("Selected indicator by group")
    st.dataframe(group_summary, use_container_width=True)
    if len(group_summary) == 2 and group_summary["mean"].notna().all():
        emerging_mean = group_summary.loc["Emerging", "mean"] if "Emerging" in group_summary.index else None
        established_mean = group_summary.loc["Established", "mean"] if "Established" in group_summary.index else None
        with st.container(border=True):
            st.markdown("**Group summary inference**")
            if emerging_mean is not None and established_mean is not None:
                higher = "Emerging" if emerging_mean > established_mean else "Established" if established_mean > emerging_mean else "Neither group"
                st.write(f"Across the selected country-years, {higher} has the higher mean for {METRICS[selected_metric].lower()}. Compare the median and standard deviation too: a large gap between mean and median or high spread can indicate that country-years vary substantially within a group.")
                st.caption("These pooled summaries weight every available country-year equally, so countries with more observations can contribute more. They are not a causal or significance test.")

    stat_metric = st.selectbox(
        "Choose a variable",
        available_metrics,
        format_func=lambda x: METRICS[x],
        key="stat_metric"
    )

    stat_data = view.dropna(
        subset=[stat_metric]
    )

    # Histogram
    st.write("Distribution of Values")

    fig = px.histogram(
        stat_data,
        x=stat_metric,
        color="group",
        title=f"Distribution of {METRICS[stat_metric]}",
        labels={
            **CHART_LABELS,
            stat_metric: METRICS[stat_metric]
        },
        color_discrete_map=GROUP_COLORS
    )

    st.plotly_chart(fig, use_container_width=True)

    # Box plot
    st.write("Comparison of Distributions")

    fig = px.box(
        stat_data,
        x="group",
        y=stat_metric,
        color="group",
        title=f"{METRICS[stat_metric]} by Economic Group",
        labels={
            **CHART_LABELS,
            stat_metric: METRICS[stat_metric]
        },
        color_discrete_map=GROUP_COLORS
    )

    st.plotly_chart(fig, use_container_width=True)

    with st.container(border=True):
        st.markdown("**How to interpret the distribution**")
        st.write("The histogram shows where country-year values cluster; the box plot summarizes the median, middle spread, and potential extreme observations for each group. Wider spreads suggest more variation among the selected observations.")
        st.caption("Values repeat within countries over time, and unusual values are not necessarily errors. Treat these as descriptive distributions, not independent samples or causal evidence.")

    # Descriptive statistics
    st.write("Summary Statistics")

    statistics = stat_data.groupby("country")[stat_metric].agg(
        ["count", "mean", "median", "std", "min", "max"]
    ).round(2)

    st.dataframe(
        statistics,
        use_container_width=True
    )

    # Correlation analysis
    st.divider()
    st.subheader("Correlation Analysis")

    numeric_data = view[available_metrics]

    if len(available_metrics) >= 2:

        # Replace internal column names with display names
        correlation_data = numeric_data.rename(columns=METRICS)
        correlation = correlation_data.corr()

        fig = px.imshow(
            correlation,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1,
            zmax=1,
            title="Correlation Heatmap"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.caption(
            "Correlation measures the strength and direction of a relationship. "
            "Correlation does not necessarily imply causation."
        )
        st.info("Interpretation: a positive correlation means the two indicators tend to move together in this pooled sample; a negative value means they tend to move in opposite directions. Correlation can also reflect differences between countries or shared time trends.")

    else:
        st.info("At least two indicators are needed for correlation analysis.")


# --------------------------------------------------
# 5. DATA EXPLORER
# --------------------------------------------------

with tab5:

    st.subheader("Explore the Dataset")

    st.write("Cleaned Economic Dataset")

    st.dataframe(
        view,
        use_container_width=True
    )

    st.divider()
    st.subheader("Outlier review")
    OUTLIER_PATH = BASE / "reports" / "outlier_flags.csv"
    if OUTLIER_PATH.exists():
        outliers = pd.read_csv(OUTLIER_PATH)
        if not outliers.empty and {"country", "year", "indicator", "value", "lower_fence", "upper_fence"}.issubset(outliers.columns):
            indicator_labels = {key: label for key, label in METRICS.items()}
            outliers["indicator_label"] = outliers["indicator"].map(indicator_labels).fillna(outliers["indicator"])
            filtered_outliers = outliers[
                outliers["country"].isin(selected_countries)
                & outliers["year"].between(year_range[0], year_range[1])
                & outliers["indicator"].isin(available_metrics)
            ].copy()
            outlier_count, country_count, indicator_count = st.columns(3)
            outlier_count.metric("Flagged observations", len(filtered_outliers))
            country_count.metric("Countries affected", filtered_outliers["country"].nunique())
            indicator_count.metric("Indicators affected", filtered_outliers["indicator"].nunique())
            if not filtered_outliers.empty:
                display_outliers = filtered_outliers.rename(columns={
                    "indicator_label": "Indicator", "country": "Country", "year": "Year",
                    "value": "Observed value", "lower_fence": "Lower IQR fence", "upper_fence": "Upper IQR fence"
                })[["Country", "Year", "Indicator", "Observed value", "Lower IQR fence", "Upper IQR fence"]]
                st.dataframe(display_outliers.sort_values(["Indicator", "Country", "Year"]), use_container_width=True)
                top_indicator = filtered_outliers["indicator_label"].value_counts().idxmax()
                top_country = filtered_outliers["country"].value_counts().idxmax()
                with st.container(border=True):
                    st.markdown("**Outlier inference**")
                    st.write(f"The current selection contains {len(filtered_outliers)} IQR-flagged observations across {filtered_outliers['country'].nunique()} countries. {top_indicator} has the most flags, and {top_country} has the most flagged observations among countries.")
                    st.caption("IQR flags identify values far from the pooled indicator distribution. They may reflect real scale differences between economies, structural change, or data issues. They are retained in the dataset and should be checked against source context; a flag alone is not evidence of an error.")
            else:
                st.info("No IQR-flagged observations match the current country and year filters for the available indicators.")
        else:
            st.info("The outlier report is empty or does not have the expected columns. Run preprocessing to regenerate it.")
    else:
        st.info("Outlier report not found. Run preprocessing to generate it.")

    st.divider()

    # Missing value analysis
    st.subheader("Missing Value Analysis")

    missing_values = pd.DataFrame({
        "Missing Count": view.isna().sum(),
        "Missing Percentage": (
            view.isna().mean() * 100
        ).round(2)
    })

    st.dataframe(
        missing_values,
        use_container_width=True
    )
    with st.container(border=True):
        st.markdown("**Data quality inference**")
        missing_pct = view.isna().mean() * 100
        most_missing = missing_pct.idxmax()
        if missing_pct.max() == 0:
            st.write("All displayed fields are complete for the current filter.")
        else:
            st.write(f"{most_missing.replace('_', ' ').capitalize()} has the largest missing share ({missing_pct[most_missing]:.1f}%) in the current selection. Analyses using this field may represent fewer countries or years.")
        st.caption("Missingness may be systematic; it should not be interpreted as zero or assumed random.")

    # Download dataset
    st.subheader("Download Data")

    csv_data = view.to_csv(index=False)

    st.download_button(
        label="Download Filtered Dataset",
        data=csv_data,
        file_name="economic_data.csv",
        mime="text/csv"
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Econolytics | BRICS and G7 economic trend comparison"
)
