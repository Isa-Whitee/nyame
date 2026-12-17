"""Page: maintenance intelligence. Which equipment needs attention, and why."""
import altair as alt
import pandas as pd
import streamlit as st

from workspace import explain, load_sample, need_data, understanding

explain("6", "Maintenance",
        "Machines tell you when they're getting sick: they break more often, the same part keeps failing, "
        "and the alarms and notes start saying the same words. Nyame reads your work orders, alarms and notes, "
        "works out that 'Pump 101 A' and 'P101A' are the same pump, and tells you which machine to worry about first.",
        ["Bring in work orders (a table with equipment and dates), and if you have them alarm logs, an asset list "
         "and inspection notes. Or load the practice **water plant**.",
         "**Findings** says what matters most, in plain words, with the numbers behind it.",
         "**Risk** ranks every asset. Higher means: fails more, fixes don't hold, costs more downtime, getting worse, "
         "alarms going off, and the site depends on it.",
         "**Same thing, written differently** shows every way each asset was written, and what it was matched to."])
if need_data():
    st.stop()

report = understanding()["maintenance"]
if report is None:
    st.info("None of these tables look like maintenance work orders (a column of equipment and a date). "
            "Try the practice water plant to see what this page does.")
    if st.button("Load the practice water plant", type="primary"):
        load_sample("plant")
        st.rerun()
    st.stop()

assets = report["assets"]
m = st.columns(5)
m[0].metric("Work orders", f"{report['rows']:,}")
m[1].metric("Assets", len(assets))
m[2].metric("Failures", int(assets["failures"].sum()))
m[3].metric("Repeat failures", len(report["repeats"]), help="Same failure on the same asset within 30 days of a fix")
m[4].metric("Spellings matched", f"{report['spellings']} → {len(assets)}",
            help="Different ways the equipment was written, joined into one name per asset")

st.markdown("<div class='nx-section'>Findings</div>", unsafe_allow_html=True)
for line in report["findings"]:
    st.markdown(f"- {line}")

tab_risk, tab_time, tab_repeat, tab_match = st.tabs(["Risk", "Over time", "Repeat failures", "Same thing, written differently"])
with tab_risk:
    top = assets.head(12)
    chart = (alt.Chart(top).mark_bar(cornerRadiusEnd=3)
             .encode(x=alt.X("risk:Q", title="Risk (0-100)", scale=alt.Scale(domain=[0, 100])),
                     y=alt.Y("asset:N", sort="-x", title=None),
                     color=alt.Color("risk:Q", scale=alt.Scale(scheme="orangered"), legend=None),
                     tooltip=["asset", "description", "criticality", "failures", "repeat failures", "MTBF (days)",
                              "MTTR (h)", "downtime (h)", "alarms last 90d", "signals", "risk"])
             .properties(height=28 * len(top) + 20))
    st.altair_chart(chart, width="stretch")
    st.dataframe(assets, hide_index=True, width="stretch",
                 column_config={"risk": st.column_config.ProgressColumn("risk", min_value=0, max_value=100, format="%d"),
                                "cost": st.column_config.NumberColumn("cost", format="%.0f")})
    st.caption("MTBF: mean time between failures (longer is better). MTTR: mean time to repair (shorter is better).")
with tab_time:
    monthly = report["monthly"].melt("month", var_name="work", value_name="work orders")
    st.altair_chart(alt.Chart(monthly).mark_area(opacity=0.75)
                    .encode(x=alt.X("month:T", title=None), y=alt.Y("work orders:Q", stack=True),
                            color=alt.Color("work:N", scale=alt.Scale(domain=["corrective", "preventive", "other"],
                                                                      range=["#ff7b72", "#4c90f0", "#8d99ae"])),
                            tooltip=["month:T", "work:N", "work orders:Q"])
                    .properties(height=280), width="stretch")
    st.markdown("**Failure modes**")
    st.dataframe(report["modes"], hide_index=True, width="stretch")
with tab_repeat:
    if report["repeats"].empty:
        st.write("No repeat failures: every fix held for at least 30 days.")
    else:
        st.dataframe(report["repeats"], hide_index=True, width="stretch")
with tab_match:
    st.dataframe(pd.DataFrame(report["matched"]), hide_index=True, width="stretch")
    st.caption("Equipment tags are read exactly (Pump 101 A, PMP-0101-A and P101A_VIB_HI are all P-101A). "
               "Other names are matched when their spelling is close enough.")
