"""Your project's dashboard lives here. Run it with:

    streamlit run dashboard.py

Start with Part 2 of the session 8 guide. For a finished model, see example_dashboard.py.
"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import time
from scipy import stats

from pieces.base.theme import apply_theme, COLORS, DIVERGING

st.set_page_config(page_title="Can Money Buy Olympic Medals?", layout="wide")
apply_theme()
# Compact page so the first three charts fit on screen: less padding, smaller headings and metrics
st.markdown("""
<style>
.block-container, [data-testid="stMainBlockContainer"] {padding-top: 3.5rem; padding-bottom: 1rem;}  /* clears Streamlit's top toolbar */
h1 {font-size: 1.8rem !important; padding: 0 0 0.25rem 0 !important;}
h3 {font-size: 1.1rem !important; padding: 0.25rem 0 !important;}
[data-testid="stMetricValue"] {font-size: 1.4rem;}
[data-testid="stCaptionContainer"] {margin-top: -0.5rem;}
</style>
""", unsafe_allow_html=True)
GREY = "#b5b4ad"

st.title("Can Money Buy Olympic Medals?")

# noc_regions.csv names that are spelled differently in the World Bank GDP file
NAME_FIX = {
    "USA": "United States", "UK": "United Kingdom", "Russia": "Russian Federation",
    "South Korea": "Korea, Rep.", "North Korea": "Korea, Dem. People's Rep.",
    "Iran": "Iran, Islamic Rep.", "Egypt": "Egypt, Arab Rep.", "Venezuela": "Venezuela, RB",
    "Turkey": "Turkiye", "Czech Republic": "Czechia", "Slovakia": "Slovak Republic",
    "Vietnam": "Viet Nam", "Syria": "Syrian Arab Republic", "Kyrgyzstan": "Kyrgyz Republic",
    "Laos": "Lao PDR", "Macedonia": "North Macedonia", "Ivory Coast": "Cote d'Ivoire",
    "Bahamas": "Bahamas, The", "Gambia": "Gambia, The", "Yemen": "Yemen, Rep.",
    "Cape Verde": "Cabo Verde", "Swaziland": "Eswatini", "Brunei": "Brunei Darussalam",
    "Boliva": "Bolivia", "Trinidad": "Trinidad and Tobago", "Antigua": "Antigua and Barbuda",
    "Saint Kitts": "St. Kitts and Nevis", "Saint Lucia": "St. Lucia",
    "Saint Vincent": "St. Vincent and the Grenadines", "Micronesia": "Micronesia, Fed. Sts.",
    "Democratic Republic of the Congo": "Congo, Dem. Rep.", "Republic of Congo": "Congo, Rep.",
    "Puerto Rico": "Puerto Rico (US)", "Palestine": "West Bank and Gaza",
    "Somalia": "Somalia, Fed. Rep.", "Virgin Islands, US": "Virgin Islands (U.S.)",
    "Virgin Islands, British": "British Virgin Islands",
}

# Host city -> host country (World Bank spelling). Sarajevo 1984 was hosted by Yugoslavia,
# which noc_regions.csv files under Serbia.
HOST_COUNTRY = {
    "Athina": "Greece", "Paris": "France", "Chamonix": "France", "Grenoble": "France",
    "Albertville": "France", "St. Louis": "United States", "Los Angeles": "United States",
    "Lake Placid": "United States", "Squaw Valley": "United States", "Atlanta": "United States",
    "Salt Lake City": "United States", "London": "United Kingdom", "Stockholm": "Sweden",
    "Antwerpen": "Belgium", "Amsterdam": "Netherlands", "Sankt Moritz": "Switzerland",
    "Berlin": "Germany", "Garmisch-Partenkirchen": "Germany", "Munich": "Germany",
    "Helsinki": "Finland", "Oslo": "Norway", "Lillehammer": "Norway", "Melbourne": "Australia",
    "Sydney": "Australia", "Cortina d'Ampezzo": "Italy", "Roma": "Italy", "Torino": "Italy",
    "Tokyo": "Japan", "Sapporo": "Japan", "Nagano": "Japan", "Innsbruck": "Austria",
    "Mexico City": "Mexico", "Montreal": "Canada", "Calgary": "Canada", "Vancouver": "Canada",
    "Moskva": "Russian Federation", "Sochi": "Russian Federation", "Sarajevo": "Serbia",
    "Seoul": "Korea, Rep.", "Barcelona": "Spain", "Beijing": "China",
    "Rio de Janeiro": "Brazil",
}


def melt_world_bank(g, value_name):
    """World Bank files have one column per year; turn them into one row per country and year."""
    g = g.drop(columns=["Indicator Name", "Indicator Code"] + [c for c in g if c.startswith("Unnamed")])
    g = g.melt(id_vars=["Country Name", "Country Code"], var_name="Year", value_name=value_name)
    g["Year"] = g["Year"].astype(int)
    return g.dropna(subset=[value_name])


@st.cache_data
def load_GDP():
    """Total GDP (current US$) in long format: one row per country and year.
    GDP1.csv has 4 metadata lines before the header."""
    time.sleep(2)  # pretend the file is large
    g = melt_world_bank(pd.read_csv("data/GDP1.csv", skiprows=4), "GDP")
    g["GDP_bn"] = g.GDP / 1e9  # billions of US$, easier to read
    return g


@st.cache_data
def country_codes():
    """Country name -> ISO-3 code, used by the world map."""
    codes = pd.read_csv("data/GDP1.csv", skiprows=4, usecols=["Country Name", "Country Code"])
    codes = dict(zip(codes["Country Name"], codes["Country Code"]))
    codes["Taiwan"] = "TWN"  # not in World Bank data
    return codes


@st.cache_data
def load_Olympic_Data():
    """Athlete rows with a 'Country Name' that matches the GDP file."""
    time.sleep(2)  # pretend the file is large
    a = pd.read_csv("data/athlete_events.csv")
    a["NOC"] = a["NOC"].replace({"SGP": "SIN"})  # Singapore uses SIN in noc_regions.csv
    regions = pd.read_csv("data/noc_regions.csv")[["NOC", "region"]]
    a = a.merge(regions, on="NOC", how="left")
    a["Country Name"] = a["region"].replace(NAME_FIX)
    return a


@st.cache_data
def medals_by_country_year(a):
    """Athletes sent and medals won per country, year and season.

    Team events list one row per athlete, so medals are de-duplicated to
    one per country, Games, event and medal type.
    """
    athletes = a.groupby(["Country Name", "Year", "Season"])["ID"].nunique().rename("Athletes")
    m = a.dropna(subset=["Medal"]).drop_duplicates(["NOC", "Games", "Event", "Medal"])
    medals = m.groupby(["Country Name", "Year", "Season"]).size().rename("Medals")
    return pd.concat([athletes, medals], axis=1).fillna({"Medals": 0}).reset_index()


@st.cache_data
def host_table(a):
    """One row per Games with its host country. 1956 had two cities; keep the main one (Melbourne)."""
    games = a.groupby(["Year", "Season"])["City"].agg(lambda c: c.value_counts().index[0]).reset_index()
    games["Host"] = games["City"].map(HOST_COUNTRY)
    return games


df_GDP = load_GDP()
df_Olympic = load_Olympic_Data()
df_medals = medals_by_country_year(df_Olympic)
# Medals + total GDP together (1960–2016 only); includes Country Code for maps
df_both = df_medals.merge(df_GDP, on=["Country Name", "Year"], how="inner")


def show(fig):
    """Draw a Plotly chart with our own theme (theme=None stops Streamlit restyling it)."""
    st.plotly_chart(fig, theme=None, width="stretch")


def top_bar(table, value, label, n=10, fmt=",.0f", color=COLORS[0]):
    """Horizontal bar chart of the n largest values, biggest at the top."""
    t = table.nlargest(n, value)
    fig = px.bar(t, x=value, y="Country Name", orientation="h", labels={value: label, "Country Name": ""})
    fig.update_traces(marker_color=color, hovertemplate="<b>%{y}</b><br>" + label + ": %{x:" + fmt + "}<extra></extra>")
    return fig.update_layout(yaxis={"autorange": "reversed"}, height=26 * len(t) + 110, margin={"t": 20})


# ---------------------------------------------------------------- filters
with st.sidebar:
    st.header("Filters")
    season = st.radio("Games", ["Both", "Summer", "Winter"], horizontal=True)
    all_years = sorted(df_Olympic.Year.unique())
    first, last = st.select_slider("Years", options=all_years, value=(1960, 2016))
    st.caption("GDP data starts in 1960, so the GDP charts only use Games from 1960 onward.")
    st.caption("Historical teams are merged into today's countries: the Soviet Union counts as "
               "Russia, East and West Germany as Germany, Yugoslavia as Serbia.")

seasons = ["Summer", "Winter"] if season == "Both" else [season]


def in_filters(df):
    return df[df.Season.isin(seasons) & df.Year.between(first, last)]


medals = in_filters(df_medals)
both = in_filters(df_both)
athletes = in_filters(df_Olympic)

if medals.empty:
    st.warning("No Games match these filters. Widen the year range.")
    st.stop()

totals = medals.groupby("Country Name")[["Medals", "Athletes"]].sum().reset_index()
# Each country's share of all medals handed out at each Games
share = medals.copy()
share["Share"] = share.Medals / share.groupby(["Year", "Season"]).Medals.transform("sum")

# Summary numbers for the current filters, in the sidebar under the filters (2 × 2 grid)
with st.sidebar:
    st.header("In this selection")
    c1, c2 = st.columns(2)
    c1.metric("Games", len(medals[["Year", "Season"]].drop_duplicates()))
    c2.metric("Countries", medals["Country Name"].nunique())
    c3, c4 = st.columns(2)
    c3.metric("Athletes", f"{athletes.ID.nunique():,}")
    c4.metric("Medals", f"{int(medals.Medals.sum()):,}")


def no_gdp():
    """GDP charts need Games from 1960 onward."""
    if both.empty:
        st.info("No GDP data for these years. Move the year range to 1960 or later.")
        return True
    return False


# Country-level table used by the 'richer countries' and 'predicted medals' charts
profile = both.groupby(["Country Name", "Country Code"]).agg(
    Games=("Year", "size"), Medals=("Medals", "sum"), GDP_bn=("GDP_bn", "mean")).reset_index()
profile = profile[profile.Games >= 3]
profile["Medals per Games"] = profile.Medals / profile.Games
if len(profile) >= 5:
    # Fit medals against total GDP on log scales (both are very skewed)
    fit = stats.linregress(np.log10(profile.GDP_bn), np.log1p(profile["Medals per Games"]))
    profile["Expected"] = np.expm1(fit.intercept + fit.slope * np.log10(profile.GDP_bn))
    profile["Gap"] = profile["Medals per Games"] - profile.Expected


# ---------------------------------------------------------------- 1 & 2
# ---------------------------------------------------------------- 6 & 7

head, toggle = st.columns([3, 1], vertical_alignment="bottom")
head.subheader("Where are medals and wealth concentrated?")
map_measure = toggle.radio("Colour the map by", ["Medals", "GDP"], horizontal=True, key="map_measure",
                           label_visibility="collapsed")

# Every Olympic country in the filters, with its medal total and average GDP over the selected years
# (GDP data starts in 1960). Both numbers show on hover whichever measure colours the map.
world = totals.assign(Code=totals["Country Name"].map(country_codes())).dropna(subset=["Code"])
gdp = df_GDP[df_GDP.Year.between(max(first, 1960), last)].groupby("Country Name").GDP_bn.mean()
world["GDP_bn"] = world["Country Name"].map(gdp)
world["GDP text"] = world.GDP_bn.map(lambda v: "no data for these years" if pd.isna(v) else f"${v:,.0f} billion")

if map_measure == "Medals":
    shown = world[world.Medals > 0].assign(Log=lambda t: np.log10(t.Medals))
    scale, title, fmt = "Blues", "Medals", "{:,}"
    caption = "Colour = total medals. Blank = no medals."
else:
    shown = world.dropna(subset=["GDP_bn"]).assign(Log=lambda t: np.log10(t.GDP_bn))
    scale, title, fmt = "Greens", "Average GDP", "${:,}bn"
    caption = "Colour = average GDP over the selected years (1960 onward). Blank = no GDP data."

if shown.empty:
    st.info("No GDP data for these years. Move the year range to 1960 or later.")
else:
    fig = px.choropleth(shown, locations="Code", color="Log", hover_name="Country Name",
                        custom_data=["Medals", "GDP text"], color_continuous_scale=scale)
    fig.update_traces(hovertemplate="<b>%{hovertext}</b><br>Medals: %{customdata[0]:,.0f}"
                                    "<br>Average GDP: %{customdata[1]}<extra></extra>")
    # Log colour scale, labelled in real units
    top_value = 10 ** shown.Log.max()
    ticks = [v for v in [1, 10, 100, 1000, 10000, 100000] if v <= top_value]
    fig.update_coloraxes(colorbar={"title": title, "tickvals": np.log10(ticks),
                                "ticktext": [fmt.format(v) for v in ticks]})
    # Centre on the Greenwich meridian (longitude 0) and show the whole world, like a standard world map
    fig.update_geos(showframe=False, projection_type="natural earth", showcountries=True, countrycolor="white",
                    projection_rotation={"lon": 0, "lat": 0, "roll": 0}, center={"lon": 0, "lat": 0},
                    lonaxis_range=[-180, 180], fitbounds=False)
    fig.update_layout(height=380, margin={"t": 0, "b": 0, "l": 0, "r": 0})
    show(fig)
    st.caption(caption + " Log scale, so smaller countries stay visible next to the biggest. "
            "Hover to see both medals and GDP.")

# ---------------------------------------------------------------- 2
# ---------------------------------------------------------------- 6 & 7
left, right = st.columns(2)
with left:
    st.subheader("Which countries have the highest Olympic medal-to-GDP ratio, and how do the biggest winners compare?")
    if not no_gdp():
        per = both.groupby("Country Name").agg(Medals=("Medals", "sum"), GDP_bn=("GDP_bn", "mean")).reset_index()
        per["Ratio"] = per.Medals / (per.GDP_bn / 100)

        # Countries in the chart: the 10 highest ratios and the 10 with the most medals
        top_ratio = set(per.nlargest(10, "Ratio")["Country Name"])
        top_medals = set(per.nlargest(10, "Medals")["Country Name"])
        hidden = {"Tonga", "Grenada", "Japan", "France"}  # left out of this chart on purpose
        per = per[per["Country Name"].isin(top_ratio | top_medals) & ~per["Country Name"].isin(hidden)].copy()
        per["Group"] = np.select([per["Country Name"].isin(top_ratio & top_medals),
                                per["Country Name"].isin(top_ratio)],
                                ["Both", "Highest ratio"], "Most medals")

        # 95% exact Poisson interval for the medal count, divided by GDP like the ratio itself.
        # Few medals = wide interval, so small countries with a high ratio show how uncertain it is.
        k = per.Medals
        per["Low"] = np.where(k > 0, stats.chi2.ppf(0.025, 2 * k) / 2, 0) / (per.GDP_bn / 100)
        per["High"] = stats.chi2.ppf(0.975, 2 * (k + 1)) / 2 / (per.GDP_bn / 100)

        # Each country's best sport and its share of their medals (hover only). Medals are de-duplicated
        # the same way as the medal table (a team win counts once), using only the Games in the ratio.
        m = (athletes.dropna(subset=["Medal"]).drop_duplicates(["NOC", "Games", "Event", "Medal"])
            .merge(both[["Country Name", "Year", "Season"]], on=["Country Name", "Year", "Season"]))
        by_sport = (m[m["Country Name"].isin(per["Country Name"])]
                    .groupby(["Country Name", "Sport"]).size().rename("n").reset_index())
        best = by_sport.sort_values("n", ascending=False).drop_duplicates("Country Name")
        best["Share"] = best.n / best["Country Name"].map(by_sport.groupby("Country Name").n.sum())
        per = per.merge(best[["Country Name", "Sport", "Share"]], on="Country Name", how="left")
        per = per.sort_values("Ratio", ascending=False)

        hover = ("<b>%{y}</b> (%{fullData.name})<br>Medals per $100 billion of GDP: %{x:,.1f}"
                "<br>95% interval: %{customdata[0]:,.1f} – %{customdata[1]:,.1f}"
                "<br>Medals: %{customdata[2]:,.0f}"
                "<br>Top sport: %{customdata[3]} (%{customdata[4]:.0%} of medals)<extra></extra>")
        fig = go.Figure()
        for group, color in [("Highest ratio", COLORS[0]), ("Most medals", COLORS[1]), ("Both", COLORS[2])]:
            g = per[per.Group == group]
            if g.empty:
                continue
            fig.add_trace(go.Scatter(
                x=g.Ratio, y=g["Country Name"], mode="markers", name=group,
                marker={"color": color, "size": 8, "line": {"width": 1, "color": "white"}},
                error_x={"type": "data", "symmetric": False, "array": g.High - g.Ratio,
                        "arrayminus": g.Ratio - g.Low, "color": color, "thickness": 1.5, "width": 4},
                customdata=g[["Low", "High", "Medals", "Sport", "Share"]], hovertemplate=hover))
            # Ratio value written just past the end of each interval line, with a fixed gap in pixels
            for country, high, ratio in zip(g["Country Name"], g.High, g.Ratio):
                fig.add_annotation(x=high, y=country, text=f"{ratio:,.0f}", showarrow=False,
                                   xanchor="left", xshift=6, font={"color": color, "size": 11},
                                   bgcolor="rgba(255,255,255,0.8)", borderpad=1)
        fig.update_layout(height=380, margin={"t": 10, "b": 10, "r": 45}, legend={"orientation": "h", "y": 1.06},
                        xaxis={"type": "linear", "rangemode": "tozero", "tickformat": ",.0f",
                               "title": "Medals per $100 billion of GDP"},
                        yaxis={"categoryorder": "array", "categoryarray": per["Country Name"].tolist(),
                                "autorange": "reversed", "title": ""})
        show(fig)
        st.caption("Blue = the 10 highest "
                "ratios, orange = the 10 countries with the most medals with a 95% interval from treating "
                "the medal total as a count: the fewer medals, the less certain the ratio. "
                "Hover over a dot to see the country's best sport.")

# ---------------------------------------------------------------- 5
with right:
    st.subheader("How strong is the correlation between total GDP and medals?")
    if not no_gdp() and len(profile) >= 5:
        k1, k2 = st.columns(2)
        k1.metric("Rank correlation (Spearman ρ)", f"{stats.spearmanr(profile.GDP_bn, profile['Medals per Games'])[0]:.2f}",
                help="1 = a bigger economy always means more medals, 0 = no link.")
        k2.metric("Correlation on log scales (Pearson r)",
                f"{stats.pearsonr(np.log10(profile.GDP_bn), np.log1p(profile['Medals per Games']))[0]:.2f}",
                help="How well a straight line fits log GDP vs log medals.")
        winners = profile[profile.Medals > 0]
        fig = px.scatter(winners, x="GDP_bn", y="Medals per Games", log_x=True, log_y=True, hover_name="Country Name",
                        labels={"GDP_bn": "Average GDP (US$ billions, log scale)",
                                "Medals per Games": "Medals per Games (log scale)"})
        fig.update_traces(marker={"size": 9, "color": COLORS[0], "opacity": 0.75,
                                "line": {"width": 1, "color": "white"}},
                        hovertemplate="<b>%{hovertext}</b><br>GDP: $%{x:,.0f} bn<br>Medals per Games: %{y:.1f}<extra></extra>",
                        name="Country", showlegend=True)
        # Least-squares line on log10 GDP vs log10 medals, so it is straight on these log-log axes
        reg = stats.linregress(np.log10(winners.GDP_bn), np.log10(winners["Medals per Games"]))
        xs = np.logspace(np.log10(winners.GDP_bn.min()), np.log10(winners.GDP_bn.max()), 50)
        fig.add_trace(go.Scatter(x=xs, y=10 ** (reg.intercept + reg.slope * np.log10(xs)), mode="lines",
                                name=f"Regression line (R² = {reg.rvalue ** 2:.2f})",
                                line={"color": COLORS[1], "width": 2}, hoverinfo="skip"))
        # Shorter than the chart on the left, to leave room for the two metrics above it
        fig.update_layout(height=300, margin={"t": 10, "b": 10}, xaxis_tickprefix="$", xaxis_tickformat=",.0f",
                        legend={"orientation": "h", "y": 1.08})
        show(fig)
        st.caption(f"The correlations use all {len(profile)} countries with at least 3 Games. The chart shows the "
                f"{len(winners)} that won at least one medal (a log scale can't show zero). "
                f"The orange line is a least-squares fit on log scales: a 10× bigger economy goes with about "
                f"{10 ** reg.slope:.1f}× more medals per Games.")
    elif not both.empty:
        st.info("Pick a range with at least 3 Games to compare countries.")


# ---------------------------------------------------------------- 6 & 7
left, right = st.columns(2)
with left:
    st.subheader("Which countries have the highest Olympic medal-to-athlete ratio?")
    # Distinct people per country: everyone sent, and everyone who won at least one medal
    sent = athletes.groupby("Country Name").ID.nunique().rename("Sent")
    won = athletes.dropna(subset=["Medal"]).groupby("Country Name").ID.nunique().rename("Won")
    ratio = (totals[totals.Athletes >= 100].assign(Ratio=lambda t: t.Medals / t.Athletes)
            .join(pd.concat([sent, won], axis=1).fillna(0), on="Country Name")
            .nlargest(10, "Ratio"))
    fig = px.bar(ratio, x="Ratio", y="Country Name", orientation="h",
                custom_data=["Sent", "Won", "Medals"],
                labels={"Ratio": "Medals per athlete", "Country Name": ""})
    fig.update_traces(marker_color=COLORS[0],
                    hovertemplate="<b>%{y}</b><br>Medals per athlete: %{x:.2f}"
                                    "<br>Athletes sent: %{customdata[0]:,.0f}"
                                    "<br>Athletes who won a medal: %{customdata[1]:,.0f}"
                                    "<br>Medals: %{customdata[2]:,.0f}<extra></extra>")
    fig.update_layout(yaxis={"autorange": "reversed"}, height=26 * len(ratio) + 110, margin={"t": 20})
    show(fig)
    st.caption("Only countries with at least 100 athlete entries, so tiny teams don't top the list by luck. "
            "The ratio counts an athlete once per Games they attend; the hover counts each person once.")
        
with right:
    st.subheader("Has the link between wealth and medals become stronger or weaker over time?")
    if not no_gdp():
        rows = []
        for (year, s), g in both.groupby(["Year", "Season"]):
            if len(g) >= 10:
                rows.append({"Year": year, "Season": s, "rho": stats.spearmanr(g.GDP, g.Medals)[0]})
        trend = pd.DataFrame(rows)
        if trend.empty:
            st.info("Not enough countries per Games to measure the link.")
        else:
            fig = px.line(trend, x="Year", y="rho", color="Season", markers=True,
                        color_discrete_map={"Summer": COLORS[0], "Winter": COLORS[1]},
                        labels={"rho": "GDP vs medals (Spearman ρ)"})
            fig.update_traces(line_width=2, marker_size=8,
                            hovertemplate="%{x} %{fullData.name}: ρ = %{y:.2f}<extra></extra>")
            fig.add_hline(y=0, line_color=GREY, line_width=1)
            fig.update_layout(height=400, margin={"t": 20}, showlegend=season == "Both")
            show(fig)
            st.caption("Each point compares wealth and medals across every country at that Games, "
                    "including countries that won nothing. Higher = wealth matters more.")

