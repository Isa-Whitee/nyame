import streamlit as st
from constellation import index, lead_notes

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
