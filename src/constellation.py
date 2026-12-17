"""A bounded one-hop web. Full record text stays on the server until requested."""
from collections import defaultdict
from pathlib import Path
import streamlit as st

render = st.components.v2.component("nyame_constellation",
    js=Path(__file__).with_suffix(".js").read_text(encoding="utf-8"))
PAGE = 8


def index(web):
    links = defaultdict(dict)
    for e in web.edges:
        a, b = e["from"], e["to"]
        links[a].setdefault(b, []).append(e)
        links[b].setdefault(a, []).append(e)
    return links


def lead_notes(web, links, key, neighbors):
    node = web.nodes[key]
    lines = [f"Selected {node['kind']} · {node['group']}: {node['label']}",
             f"[{node['source'] or 'graph'}] {node['details'][:1200]}",
             f"Direct neighbors: {len(links[key])}. Here are the visible connections only."]
    for other in neighbors:
        n = web.nodes[other]
        for e in links[key][other][:3]:
            lines.append(f"[{n['source'] or e['evidence'] or 'graph'}] {e['label']} → "
                         f"{n['label'][:140]} {n['details'][:240]}")
    return "\n".join(lines)


def show(known, topic):
    web = known["web"]
    if "adjacency" not in known:
        known["adjacency"] = index(web)
    links = known["adjacency"]
    if known.get("root") != topic:
        known.update(root=topic, trail=[(topic, 0)])
    trail = known["trail"]
    def move(key):
        if key in web.nodes and key != trail[-1][0]:
            trail.append((key, 0))
    def reset():
        trail[:] = [(topic, 0)]
    def pick():
        move(st.session_state.get("lead_search"))

    a, b, c = st.columns([5, 1, 1], vertical_alignment="bottom")
    with a:
        st.selectbox("Find any indexed lead or row", list(web.nodes), index=None,
            placeholder="Search names, IDs, files or rows…", key="lead_search",
            format_func=lambda k: web.nodes[k]['label'][:85] + " · " + (web.nodes[k]['source'] or web.nodes[k]['group']),
            on_change=pick)
    b.button("Back", disabled=len(trail)==1, on_click=trail.pop, width="stretch")
    c.button("Reset", on_click=reset, width="stretch")
    key, start = trail[-1]
    node = web.nodes[key]
    near = sorted(links[key], key=lambda k:(web.nodes[k]["kind"]=="record",
                  web.nodes[k]["when"] or "~", -len(links[k]), web.nodes[k]["label"]))
    visible = near[start:start+PAGE]
    known["visible"] = visible
    def card(k):
        n = web.nodes[k]
        return dict(id=k, label=n["label"][:120], kind=n["kind"], group=n["group"][:36],
                    source=n["source"][:80], count=len(links[k]))
    def receive():
        selected = st.session_state.orbit.get("pick")
        if selected in links[key]:
            move(selected)
    render(key="orbit", height=570, data=dict(center=card(key), focused=len(trail)>1,
           neighbors=[dict(**card(k), relation=links[key][k][0]["label"][:50]) for k in visible]),
           on_pick_change=receive)
    def page(delta):
        trail[-1] = (key, start+delta)
    if len(near)>PAGE:
        l,m,r=st.columns([1,2,1])
        l.button("Previous",disabled=start==0,on_click=page,args=(-PAGE,))
        m.caption(f"Connections {start+1}–{start+len(visible)} of {len(near):,}")
        r.button("Next",disabled=start+PAGE>=len(near),on_click=page,args=(PAGE,))
    st.subheader(node["label"][:150])
    st.caption(f"{node['group']} · {len(near):,} direct connections · {node['source'] or 'Graph index'}")
    with st.expander("Inspect sources and connections"):
        st.text(node["details"][:4000])
        for other in visible:
            for e in links[key][other]:
                st.text(f"{web.nodes[other]['label']}  /  {e['label']}  /  {e['evidence']}")
    if len(trail)>1:
        with st.expander("Path to the main topic and timeline"):
            from web import connection_story
            story = connection_story(web, topic, key)
            st.text(" → ".join(web.nodes[k]["label"] for k in story["path"]) or "No path in this sample.")
            st.dataframe([{"When": n["when_label"], "Source": n["source"], "Record": n["text"][:400]}
                          for n in story["events"]], hide_index=True, height=220)
    return lead_notes(web, links, key, visible), len(trail)>1


nebula = st.components.v2.component("nyame_orbits", js="""
export default function({parentElement, data, setStateValue}) {
    let frame = parentElement.querySelector('iframe');
    if (!frame) {
        frame = document.createElement('iframe');
        frame.title = 'Nyame nebula';
        frame.setAttribute('sandbox','allow-scripts');
        frame.style.cssText = 'width:100%;height:765px;border:0;display:block';
        parentElement.appendChild(frame);
    }
    if (frame.srcdoc !== data.html) frame.srcdoc = data.html;
    const onPick = e => {
        if(e.source === frame.contentWindow && e.data && Object.hasOwn(e.data,'nyamePick'))
            setStateValue('lead', e.data.nyamePick || '');
    };
    window.addEventListener('message',onPick);
    return () => window.removeEventListener('message',onPick);
}
""")


def orbit(known, topic):
    from nebula_view import nebula_html
    web = known["web"]
    if "adjacency" not in known:
        known["adjacency"] = index(web)
    links = known["adjacency"]
    result = nebula(data={"html": nebula_html(web, topic, height=760)},
                    key=f"nebula-{id(web)}-{topic}",height=770,on_lead_change=lambda:None)
    key = result.lead
    if not isinstance(key,str) or key not in web.nodes:
        known.pop("trail",None)
        known.pop("root",None)
        return "",False
    known["root"] = None
    known["trail"] = [(key,0)]
    known["visible"] = list(links[key])[:16]
    return lead_notes(web,links,key,known["visible"]),True
