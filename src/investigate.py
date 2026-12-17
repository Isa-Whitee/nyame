"""Review-only tools. No inferred identities or automatic writes to a workspace."""

import re
import zlib
from collections import defaultdict
from graphlib import TopologicalSorter
from heapq import heappop, heappush
from math import log2

import pandas as pd
from rapidfuzz.distance import JaroWinkler, Levenshtein

from pipeline import apply_pipeline


def normalized(value):
    label = " ".join(re.findall(r"\w+", str(value).casefold().replace("_", " ")))
    return re.sub(r" (incorporated|inc|llc|limited|ltd|corp|corporation)$", "", label)


def buckets(text):
    # Banded MinHash supplements prefix and token blocks when leading characters differ.
    yield ("prefix", text[:4])
    for token in text.split()[:8]:
        if len(token) >= 4:
            yield ("token", token)
    shingles = {text[i : i + 3].encode() for i in range(len(text) - 2)}
    if shingles:
        for b in range(4):
            yield (b, *(min(zlib.crc32(bytes([seed]) + x) for x in shingles) for seed in (2 * b, 2 * b + 1)))


def candidates(series, threshold=88, limit=5000, budget=100000):
    """Bounded blocking. Clusters organize candidate pairs only. Always show direct scores."""
    first, index, parent = {}, defaultdict(list), {}
    compared, pairs, capped = 0, [], False

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for row, value in enumerate(series.iloc[:50000], 1):
        if not pd.api.types.is_scalar(value) or pd.isna(value):
            continue
        raw = str(value).strip()
        if raw in first or not raw or len(raw) > 120:
            continue
        text = normalized(raw)
        if len(text) < 3:
            continue
        if len(first) >= limit or compared >= budget:
            capped = True
            break
        first[raw] = row
        parent[row] = row
        possible = set()
        for key in set(buckets(text)):
            possible.update(index[key])
            if len(index[key]) < 100:
                index[key].append((row, raw, text))
            else:
                capped = True
        for i, original, base in sorted(possible):
            if compared >= budget:
                capped = True
                break
            compared += 1
            score = 100 * (
                0.5 * JaroWinkler.normalized_similarity(text, base)
                + 0.5 * Levenshtein.normalized_similarity(text, base)
            )
            if score >= threshold:
                parent[root(row)] = root(i)
                pairs.append((score, i, original, row, raw))
    results = [
        {
            "Group": root(i),
            "Row A": i,
            "Label A": a,
            "Row B": j,
            "Label B": b,
            "Similarity / 100": round(s, 1),
        }
        for s, i, a, j, b in sorted(pairs, reverse=True)[:500]
    ]
    return results, dict(
        labels=len(first), compared=compared, pairs=len(pairs), limited=capped or len(series) > 50000
    )


def build_index(data, limit=20000):
    posts = defaultdict(set)
    records = []
    for name, d in data.items():
        if d["kind"] in ("entities", "file"):
            continue
        for row, values in enumerate(
            d["frame"].iloc[: limit - len(records)].itertuples(index=False, name=None), 1
        ):
            text = " · ".join(str(v)[:512] for v in values[:24])[:2048]
            for word in set(re.findall(r"\w+", text.casefold())):
                posts[word].add(len(records))
            records.append((name, row, text))
    return posts, records


def lookup(index, query):
    posts, records = index
    tokens = set(re.findall(r"\w+", query.casefold()))
    ids = set.intersection(*(posts.get(t, set()) for t in tokens)) if tokens else set()
    return [records[i] for i in sorted(ids)[:250]]


def weighted_path(web, start, end):
    """Dijkstra with extra cost for entering commonly shared labels. Not a probability."""
    adj = defaultdict(list)
    for edge in web.edges:
        a, b = edge["from"], edge["to"]
        adj[a].append((b, edge))
        adj[b].append((a, edge))
    queue, costs, parent = [(0, start)], {start: 0}, {}
    while queue:
        cost, node = heappop(queue)
        if cost != costs[node]:
            continue
        if node == end:
            path, steps = [end], []
            while node != start:
                node, edge = parent[node]
                path.append(node)
                steps.append(edge)
            return path[::-1], steps[::-1]
        for nxt, edge in adj[node]:
            extra = log2(1 + len(adj[nxt])) if web.nodes[nxt]["kind"] == "thing" else 0
            distance = cost + 1 + extra
            if distance < costs.get(nxt, float("inf")):
                costs[nxt], parent[nxt] = distance, (node, edge)
                heappush(queue, (distance, nxt))
    return [], []


def replay(data, target):
    """Rebuild a selected branch, including dependencies of joins and unions."""
    graph, pending = {}, [target]
    while pending:
        name = pending.pop()
        if name in graph:
            continue
        if name not in data:
            raise ValueError(f"Missing input {name}")
        d = data[name]
        deps = [d["parent"]] if d.get("parent") else []
        deps.extend(s["dataset"] for s in d.get("steps", []) if s["op"] in ("join", "union"))
        graph[name] = deps
        pending.extend(deps)
    result = {}
    for name in TopologicalSorter(graph).static_order():
        d = data[name]
        if d.get("parent"):
            frame, _, error = apply_pipeline(result[d["parent"]], d["steps"], result)
            if error:
                raise ValueError(error)
            result[name] = frame
        else:
            result[name] = d["frame"]
    return result[target], list(result)


def aggregate(frame, group, measure):
    """Bounded DuckDB rollup. Only internal names go into SQL."""
    import duckdb

    values = pd.DataFrame(
        {
            "category": frame[group].astype("string"),
            "reading": pd.to_numeric(frame[measure], errors="coerce").astype(float),
        }
    )
    with duckdb.connect(config={"enable_external_access": "false", "threads": "2"}) as db:
        db.register("records", values)
        return db.sql("""SELECT category, count(*) AS records, count(reading) AS numeric_records,
                        sum(reading) AS total, avg(reading) AS average,
                        quantile_cont(reading, 0.95) AS p95
                        FROM records GROUP BY category ORDER BY records DESC, category LIMIT 200""").df()
