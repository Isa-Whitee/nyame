"""
Saving workspaces to a database, so they last beyond one visit.

PostgreSQL is the target (docker compose starts one); any database SQLAlchemy speaks works the same way,
which is how the tests run on SQLite. Set DATABASE_URL (environment or Streamlit secrets), for example
    postgresql+psycopg://nyame:nyame@localhost:5432/nyame

Layout:
- nyame_workspaces: one row per saved workspace (id, name, saved_at, tables, rows)
- nyame_datasets:   one row per dataset in it (kind, source, note, parent, pipeline steps as JSON,
                    and the name of the table that holds its data)
- one data table per dataset, named nyame_w<workspace>_<n>, written with pandas

With no DATABASE_URL the feature is off: the hosted demo keeps each visitor's data in their session only,
so no visitor can load another's.
"""
import json
import os
import re
from datetime import datetime, timezone

import pandas as pd

try:
    import sqlalchemy as sa
except ImportError:          # pragma: no cover
    sa = None


def database_url():
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    try:
        import streamlit as st
        return st.secrets.get("DATABASE_URL")
    except Exception:
        return None


def available():
    return sa is not None and bool(database_url())


_engines = {}


def engine(url=None):
    url = url or database_url()
    if url.startswith("postgres://"):            # the form many hosts hand out
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    if url not in _engines:
        _engines[url] = sa.create_engine(url, pool_pre_ping=True, future=True)
    return _engines[url]


meta = sa.MetaData() if sa else None
if sa:
    workspaces = sa.Table(
        "nyame_workspaces", meta,
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tables", sa.Integer, nullable=False),
        sa.Column("rows", sa.BigInteger, nullable=False))
    datasets_t = sa.Table(
        "nyame_datasets", meta,
        sa.Column("workspace_id", sa.Integer, sa.ForeignKey("nyame_workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("source", sa.Text),
        sa.Column("note", sa.Text),
        sa.Column("parent", sa.String(300)),
        sa.Column("steps", sa.Text),
        sa.Column("data_table", sa.String(80), nullable=False),
        sa.Column("rows", sa.BigInteger, nullable=False))

    sa.Index("ix_nyame_datasets_workspace_position", datasets_t.c.workspace_id, datasets_t.c.position)
    sa.Index("ix_nyame_workspaces_saved", workspaces.c.saved_at)


def setup(eng):
    meta.create_all(eng)


def storable(frame):
    """Columns a database can hold: nested values and odd types become text; column names stay unique."""
    out = frame.copy()
    out.columns = [str(c) for c in out.columns]
    for c in out.columns:
        if out[c].dtype == object or str(out[c].dtype).startswith(("string", "str")):
            out[c] = out[c].map(lambda v: v if v is None or isinstance(v, (str, int, float, bool))
                                else (None if pd.isna(v) else str(v)) if not isinstance(v, (list, dict)) else json.dumps(v))
    return out


def save_workspace(name, datasets, url=None):
    """Save every dataset under one workspace name. Returns the new workspace id."""
    eng = engine(url)
    setup(eng)
    with eng.begin() as conn:
        wid = conn.execute(workspaces.insert().values(
            name=name[:200], saved_at=datetime.now(timezone.utc), tables=len(datasets),
            rows=int(sum(len(d["frame"]) for d in datasets.values())))).inserted_primary_key[0]
        for position, (ds_name, d) in enumerate(datasets.items()):
            table = f"nyame_w{wid}_{position}"
            frame = storable(d["frame"])
            # batched inserts, sized to stay under the bound-parameter limit (SQLite 32,766; PostgreSQL 65,535)
            if conn.dialect.name == "sqlite":
                # SQLite is fastest with plain executemany
                frame.to_sql(table, conn, index=False, if_exists="replace", chunksize=50000)
            else:
                chunk = max(1, min(5000, 60000 // max(1, len(frame.columns))))
                frame.to_sql(table, conn, index=False, if_exists="replace", chunksize=chunk, method="multi")
            conn.execute(datasets_t.insert().values(
                workspace_id=wid, position=position, name=ds_name, kind=d["kind"], source=d.get("source"),
                note=d.get("note"), parent=d.get("parent"), steps=json.dumps(d.get("steps") or []),
                data_table=table, rows=len(d["frame"])))
    return wid


def list_workspaces(url=None):
    eng = engine(url)
    setup(eng)
    with eng.connect() as conn:
        rows = conn.execute(workspaces.select().order_by(workspaces.c.saved_at.desc())).mappings().all()
    return [dict(r) for r in rows]


def load_workspace(wid, url=None):
    """{name: dataset} exactly as the app keeps them in a session."""
    eng = engine(url)
    with eng.connect() as conn:
        rows = conn.execute(datasets_t.select().where(datasets_t.c.workspace_id == wid)
                            .order_by(datasets_t.c.position)).mappings().all()
        out = {}
        for r in rows:
            if not re.fullmatch(r"nyame_w\d+_\d+", r["data_table"]):
                raise ValueError(f"unexpected table name {r['data_table']!r}")
            frame = pd.read_sql_table(r["data_table"], conn)
            out[r["name"]] = {"frame": frame, "kind": r["kind"], "source": r["source"], "note": r["note"],
                              "parent": r["parent"], "steps": json.loads(r["steps"] or "[]")}
    return out


def delete_workspace(wid, url=None):
    eng = engine(url)
    with eng.begin() as conn:
        tables = conn.execute(sa.select(datasets_t.c.data_table).where(datasets_t.c.workspace_id == wid)).scalars().all()
        for table in tables:
            if re.fullmatch(r"nyame_w\d+_\d+", table):
                conn.execute(sa.text(f'DROP TABLE IF EXISTS "{table}"'))
        conn.execute(datasets_t.delete().where(datasets_t.c.workspace_id == wid))
        conn.execute(workspaces.delete().where(workspaces.c.id == wid))
