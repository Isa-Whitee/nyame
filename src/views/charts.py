"""Page: pictures that count things for you, and one search box for everything."""
import re

import altair as alt
import streamlit as st

from pipeline import column_kind, geo_columns, search
from ui import PALETTE
from workspace import explain, frames, need_data, pick_dataset, show

explain("4", "Charts & search",
        "Compare values and trends, or group the full table by category. "
        "Search looks through every table at once, like asking \"where did I see this name?\"",
        ["Pick a table and a kind of chart.", "Choose what to count; hover the bars for exact numbers.",
         "**Quick insights** lists anything unusual Nyame noticed.",
         "Use **Search everything** to find a name, number or word in all your data."])
if need_data():
    st.stop()
tab_chart, tab_search = st.tabs(["Charts", "Search everything"])
with tab_chart:
    active = pick_dataset()
    from workspace import datasets
    frame = datasets[active]["frame"]
    # Chart fields can't hold dots, colons or brackets (JSON columns like 'owner.name'), so swap them out.
    data = frame.rename(columns=lambda c: re.sub(r"[.:\[\]\"'\\]", "_", str(c))).head(20000)
    if data.empty:
        st.info("This dataset has no rows.")
    else:
        kinds_of = {c: column_kind(data[c]) for c in data.columns}
        numeric = [c for c, k in kinds_of.items() if k == "number"]
        dates = [c for c, k in kinds_of.items() if k == "date"]
        categories = [c for c, k in kinds_of.items() if k in ("category", "text", "true/false")]
        lat, lon = geo_columns(data)
        charts = ["Bar", "Histogram", "Over time", "Scatter", "Heatmap"] + (["Map"] if lat else [])
        a, b, c, d = st.columns(4)
        chart = a.selectbox("Chart", charts, key="an-chart")
        base = alt.Chart(data)
        if chart == "Bar":
            x = b.selectbox("Category", categories or list(data.columns), key="an-x")
            y = c.selectbox("Measure", ["count"] + numeric, key="an-y")
            agg = d.selectbox("As", ["sum", "mean", "max", "min"], key="an-agg", disabled=y == "count")
            measure = alt.X("count():Q", title="rows") if y == "count" else alt.X(f"{agg}({y}):Q")
            tip = alt.Tooltip("count():Q", title="rows") if y == "count" else alt.Tooltip(f"{agg}({y}):Q")
            top = data[x].astype(str).value_counts().head(30).index
            spec = alt.Chart(data[data[x].astype(str).isin(top)]).mark_bar(cornerRadiusEnd=3, color="#4c90f0").encode(
                y=alt.Y(f"{x}:N", sort="-x", title=None), x=measure, tooltip=[x, tip]
            ).properties(height=max(240, 22 * len(top)))
        elif chart == "Histogram":
            x = b.selectbox("Number", numeric or list(data.columns), key="an-hx")
            bins = c.slider("Bins", 5, 80, 30, key="an-bins")
            spec = base.mark_bar(color="#2ec4b6").encode(x=alt.X(f"{x}:Q", bin=alt.Bin(maxbins=bins)),
                                                          y=alt.Y("count():Q", title="rows"),
                                                          tooltip=[alt.Tooltip("count():Q", title="rows")]).properties(height=360)
        elif chart == "Over time":
            if not dates:
                st.info("No date column. Use the pipeline's **Cast** step to turn a column into dates.")
                spec = None
            else:
                x = b.selectbox("Date", dates, key="an-tx")
                unit = c.selectbox("Per", ["yearmonthdate", "yearmonth", "year", "yearweek", "hours"], key="an-unit")
                y = d.selectbox("Measure", ["count"] + numeric, key="an-ty")
                enc = alt.Y("count():Q", title="rows") if y == "count" else alt.Y(f"sum({y}):Q")
                tip = alt.Tooltip("count():Q", title="rows") if y == "count" else alt.Tooltip(f"sum({y}):Q")
                fade = alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                                    stops=[alt.GradientStop(color="#4c90f000", offset=0),
                                           alt.GradientStop(color="#4c90f088", offset=1)])
                spec = base.mark_area(line={"color": "#4c90f0"}, color=fade).encode(
                    x=alt.X(f"{unit}({x}):T", title=None), y=enc,
                    tooltip=[alt.Tooltip(f"{unit}({x}):T", title=x), tip]).properties(height=340)
        elif chart == "Scatter":
            x = b.selectbox("X", numeric or list(data.columns), key="an-sx")
            y = c.selectbox("Y", numeric or list(data.columns), index=min(1, len(numeric) - 1) if numeric else 0, key="an-sy")
            color = d.selectbox("Color", ["(none)"] + categories, key="an-sc")
            enc = {"x": alt.X(f"{x}:Q", scale=alt.Scale(zero=False)), "y": alt.Y(f"{y}:Q", scale=alt.Scale(zero=False)),
                   "tooltip": list(data.columns[:8])}
            if color != "(none)":
                enc["color"] = alt.Color(f"{color}:N", scale=alt.Scale(range=PALETTE))
            spec = base.mark_circle(size=60, opacity=.75, color="#4c90f0").encode(**enc).interactive().properties(height=420)
        elif chart == "Heatmap":
            x = b.selectbox("Across", categories or list(data.columns), key="an-mx")
            y = c.selectbox("Down", categories or list(data.columns), index=min(1, len(categories) - 1) if categories else 0, key="an-my")
            spec = base.mark_rect().encode(x=alt.X(f"{x}:N"), y=alt.Y(f"{y}:N"),
                                           color=alt.Color("count():Q", scale=alt.Scale(scheme="blues")),
                                           tooltip=[x, y, alt.Tooltip("count():Q", title="rows")]).properties(height=420)
        else:
            spec = None
            st.map(data.rename(columns={lat: "lat", lon: "lon"})[["lat", "lon"]].dropna(), color="#4c90f0", size=40)
        if chart != "Map" and spec is not None:
            st.altair_chart(spec.configure_view(strokeWidth=0).configure_axis(gridColor="#1d2633", domainColor="#263140"),
                            width="stretch")

        st.markdown("##### Quick insights")
        notes = []
        for col in numeric[:12]:
            s = data[col].dropna()
            if len(s) > 10 and s.std() > 0:
                z = (s - s.mean()).abs() / s.std()
                outliers = int((z > 3).sum())
                if outliers:
                    notes.append(f"**{col}** has {outliers} outlier(s) more than 3 standard deviations from the mean ({s.mean():,.4g}).")
        for col in categories[:12]:
            s = data[col].dropna().astype(str)
            if len(s) and s.nunique() < len(s):
                top = s.value_counts()
                if top.iloc[0] / len(s) >= 0.5 and s.nunique() > 1:
                    notes.append(f"**{col}** is dominated by `{top.index[0]}` ({top.iloc[0] / len(s):.0%} of rows).")
        for col in dates[:4]:
            s = data[col].dropna()
            if len(s):
                notes.append(f"**{col}** runs from {s.min():%Y-%m-%d} to {s.max():%Y-%m-%d} ({(s.max() - s.min()).days:,} days).")
        blanks = [c for c in data.columns if data[c].isna().mean() > 0.3]
        if blanks:
            notes.append(f"Mostly blank (>30%): {', '.join(f'**{c}**' for c in blanks[:8])}.")
        dupes = int(data.astype(str).duplicated().sum())
        if dupes:
            notes.append(f"{dupes:,} exact duplicate row(s). Add a **Dedupe** step to remove them.")
        st.markdown("\n".join(f"- {n}" for n in notes) or "Nothing unusual stood out.")


with tab_search:
    query = st.text_input("Search every dataset", placeholder="a name, an email, a plate, an amount…", key="ws-search")
    if query.strip():
        hits = search(frames(), query)
        if hits.empty:
            st.info("No matches.")
        else:
            st.caption(f"{len(hits):,} matching cell(s) in {hits['dataset'].nunique()} dataset(s)"
                       + (" (first 500)" if len(hits) >= 500 else ""))
            by = hits.groupby("dataset").size().reset_index(name="hits")
            st.altair_chart(alt.Chart(by).mark_bar(color="#4c90f0", cornerRadiusEnd=3).encode(
                y=alt.Y("dataset:N", sort="-x", title=None), x="hits:Q", tooltip=["dataset", "hits"]
            ).properties(height=max(80, 26 * len(by))).configure_view(strokeWidth=0), width="stretch")
            show(hits, height=420)


with st.expander('Group totals and percentiles · DuckDB'):
    st.caption('Uses the entire selected table. Shows the 200 largest groups. Missing measurements are excluded from the statistics.')
    numbers = list(frame.select_dtypes(include='number'))
    if numbers and len(frame.columns)>1:
        measure = st.selectbox('Measurement',numbers)
        group = st.selectbox('Group by',[c for c in frame.columns if c!=measure])
        if st.button('Calculate full-table summary'):
            from investigate import aggregate
            try:
                show(aggregate(frame,group,measure))
            except ImportError:
                st.info('Install the updated requirements to use DuckDB.')
    else:
        st.info('Select a table with a numeric measurement and a grouping field.')
