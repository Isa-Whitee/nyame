"""
Layer 4: graph.
Turns a case into a web of things (nodes) and how they relate (edges).
Every edge keeps the file and line it came from.
"""
from collections import deque

from normalize import find_clothing, find_vehicle

# How each kind of thing looks in the graph.
STYLES = {
    "Event":     {"color": "#8d99ae", "shape": "dot", "size": 14},
    "Flagged event": {"color": "#ff5a5f", "shape": "dot", "size": 18},
    "Place":     {"color": "#4f9cf9", "shape": "hexagon", "size": 22},
    "Source":    {"color": "#b48ead", "shape": "triangle", "size": 18},
    "Clothing":  {"color": "#f4b942", "shape": "diamond", "size": 20},
    "Vehicle":   {"color": "#f78c40", "shape": "diamond", "size": 20},
    "Tip":       {"color": "#e9c46a", "shape": "square", "size": 14},
    "Statement": {"color": "#2ec4b6", "shape": "square", "size": 14},
    "Flag":      {"color": "#ff5a5f", "shape": "star", "size": 24},
}


class CaseGraph:
    def __init__(self):
        self.nodes = {}   # id -> {"id", "label", "type", "details"}
        self.edges = []   # {"from", "to", "label", "evidence"}

    def add_node(self, node_id, label, node_type, details=""):
        if node_id not in self.nodes:
            self.nodes[node_id] = {"id": node_id, "label": label, "type": node_type, "details": details}
        return node_id

    def add_edge(self, a, b, label, evidence=""):
        self.edges.append({"from": a, "to": b, "label": label, "evidence": evidence})

    def neighbors(self, node_id):
        for e in self.edges:
            if e["from"] == node_id:
                yield e["to"], e
            elif e["to"] == node_id:
                yield e["from"], e

    def around(self, node_id, steps):
        """Everything within `steps` links of one node, like zooming in on one person or place."""
        keep = {node_id}
        queue = deque([(node_id, 0)])
        while queue:
            current, distance = queue.popleft()
            if distance == steps:
                continue
            for other, edge in self.neighbors(current):
                if other not in keep:
                    keep.add(other)
                    queue.append((other, distance + 1))
        return self.subgraph(keep)

    def subgraph(self, keep):
        small = CaseGraph()
        small.nodes = {k: v for k, v in self.nodes.items() if k in keep}
        small.edges = [e for e in self.edges if e["from"] in keep and e["to"] in keep]
        return small

    def only_types(self, types):
        return self.subgraph({k for k, v in self.nodes.items() if v["type"] in types})


def evidence(record):
    where = f"page {record['page']}, " if record.get("page") else ""
    return f"{record['source_file'].split('/')[-1]}, {where}line {record['line']}"


def build_graph(case):
    g = CaseGraph()
    flagged = {(r["source_file"], r.get("page"), r["line"]) for f in case["flags"] for r in f["records"]}

    # Sightings: each one is an event linked to its place, its source and any clothing or vehicle.
    for r in case["timeline"]:
        is_flagged = (r["source_file"], r.get("page"), r["line"]) in flagged
        event = g.add_node(
            f"event:{r['source_file']}:{r.get('page') or ''}:{r['line']}",
            f"{r['time']:%I:%M %p}\n{r['description'][:28]}",
            "Flagged event" if is_flagged else "Event",
            f"{r['time']:%a %b %d, %I:%M %p}\n{r['description']}\nplace: {r['place']}\n"
            f"source: {r['source']}\nclothing: {r['clothing'] or 'not stated'}\n{evidence(r)}",
        )
        if r["place"]:
            g.add_edge(event, g.add_node(f"place:{r['place']}", r["place"], "Place"), "at", evidence(r))
        if r["source"]:
            g.add_edge(event, g.add_node(f"source:{r['source']}", r["source"], "Source"), "reported by", evidence(r))
        clothing = find_clothing(r["clothing"])
        if clothing:
            g.add_edge(event, g.add_node(f"detail:{clothing}", clothing, "Clothing"), "wearing", evidence(r))
        if r.get("vehicle"):
            g.add_edge(event, g.add_node(f"detail:{r['vehicle']}", r["vehicle"], "Vehicle"), "vehicle", evidence(r))

    # Places inside other places: 'harlow books back door' is part of 'harlow books'.
    places = [n for n in g.nodes.values() if n["type"] == "Place"]
    for small in places:
        for big in places:
            if small is not big and big["label"] in small["label"]:
                g.add_edge(small["id"], big["id"], "part of")

    # Tips link to the details they mention.
    for t in case["tips"]:
        tip = g.add_node(
            f"tip:{t['source_file']}:{t['line']}", f"Tip {t['tip_id']}", "Tip",
            f"{t['tip']}\nfrom: {t['caller']}\nrating: {t['rating']}\n{evidence(t)}",
        )
        for detail, kind in ((find_clothing(t["tip"]), "Clothing"), (find_vehicle(t["tip"]), "Vehicle")):
            if detail:
                g.add_edge(tip, g.add_node(f"detail:{detail}", detail, kind), "mentions", evidence(t))

    # Statements and notes: one node per file, linked to the details its lines mention.
    for m in case["mentions"]:
        doc = g.add_node(f"doc:{m['source_file']}", m["source"], "Statement", m["source_file"].split("/")[-1])
        for detail, kind in ((m["clothing"], "Clothing"), (m["vehicle"], "Vehicle")):
            if detail:
                g.add_edge(doc, g.add_node(f"detail:{detail}", detail, kind), "mentions", f"{evidence(m)}: {m['text']}")

    # Flags link to every event they involve.
    for number, f in enumerate(case["flags"], start=1):
        flag = g.add_node(f"flag:{number}", f"Flag {number}\n{f['kind']}", "Flag", f"{f['kind']}\n{f['message']}")
        for r in f["records"]:
            g.add_edge(flag, f"event:{r['source_file']}:{r.get('page') or ''}:{r['line']}", "involves", evidence(r))

    return g
