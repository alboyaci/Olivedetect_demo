"""
SQLite persistence layer for OliveDetect.
Tables: orchards, inspections
"""
import os
import sqlite3

_BASE = os.path.dirname(os.path.abspath(__file__))
# Data location is configurable so containers can point it at a writable volume.
DATA_DIR = os.environ.get("OLIVEDETECT_DATA_DIR", os.path.join(_BASE, "data"))
DB_PATH  = os.path.join(DATA_DIR, "olivedetect.db")
IMG_DIR  = os.path.join(DATA_DIR, "images")


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    os.makedirs(IMG_DIR, exist_ok=True)
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db():
    with _conn() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS orchards (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT    NOT NULL,
                region     TEXT    DEFAULT '',
                owner      TEXT    DEFAULT '',
                lat        REAL    DEFAULT 38.45,
                lon        REAL    DEFAULT 27.15,
                notes      TEXT    DEFAULT '',
                created_at TEXT    DEFAULT (datetime('now','localtime'))
            );

            CREATE TABLE IF NOT EXISTS inspections (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                orchard_id    INTEGER NOT NULL REFERENCES orchards(id) ON DELETE CASCADE,
                date          TEXT    NOT NULL,
                prediction    TEXT    DEFAULT '',
                confidence    REAL    DEFAULT 0,
                severity      TEXT    DEFAULT '',
                is_uncertain  INTEGER DEFAULT 0,
                image_filename TEXT   DEFAULT '',
                notes         TEXT    DEFAULT '',
                leaf_count    INTEGER DEFAULT 0,
                disease_count INTEGER DEFAULT 0,
                created_at    TEXT    DEFAULT (datetime('now','localtime'))
            );
        """)


# ── Orchards ────────────────────────────────────────────────────────────────

def add_orchard(name, region="", owner="", lat=38.45, lon=27.15, notes="") -> int:
    with _conn() as db:
        cur = db.execute(
            "INSERT INTO orchards (name,region,owner,lat,lon,notes) VALUES (?,?,?,?,?,?)",
            (name, region, owner, lat, lon, notes),
        )
        return cur.lastrowid


def get_orchards() -> list:
    with _conn() as db:
        rows = db.execute("""
            SELECT o.*,
                   COUNT(i.id)                                        AS total_insp,
                   SUM(CASE WHEN i.prediction LIKE '%Diseased%' THEN 1 ELSE 0 END) AS diseased,
                   SUM(CASE WHEN i.is_uncertain = 1 THEN 1 ELSE 0 END)            AS uncertain
            FROM orchards o
            LEFT JOIN inspections i ON i.orchard_id = o.id
            GROUP BY o.id
            ORDER BY o.name
        """).fetchall()
        return [dict(r) for r in rows]


def get_orchard(oid: int) -> dict | None:
    with _conn() as db:
        r = db.execute("SELECT * FROM orchards WHERE id=?", (oid,)).fetchone()
        return dict(r) if r else None


def update_orchard(oid: int, name, region, owner, lat, lon, notes):
    with _conn() as db:
        db.execute(
            "UPDATE orchards SET name=?,region=?,owner=?,lat=?,lon=?,notes=? WHERE id=?",
            (name, region, owner, lat, lon, notes, oid),
        )


def delete_orchard(oid: int):
    with _conn() as db:
        db.execute("DELETE FROM orchards WHERE id=?", (oid,))


# ── Inspections ─────────────────────────────────────────────────────────────

def add_inspection(orchard_id, date, prediction, confidence, severity,
                   is_uncertain, image_filename, notes, leaf_count, disease_count) -> int:
    with _conn() as db:
        cur = db.execute("""
            INSERT INTO inspections
              (orchard_id,date,prediction,confidence,severity,is_uncertain,
               image_filename,notes,leaf_count,disease_count)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, (orchard_id, date, prediction, round(float(confidence), 4),
              severity, int(is_uncertain), image_filename, notes,
              int(leaf_count), int(disease_count)))
        return cur.lastrowid


def get_inspections(orchard_id=None) -> list:
    with _conn() as db:
        if orchard_id:
            sql = """
                SELECT i.*, o.name AS orchard_name, o.region
                FROM inspections i JOIN orchards o ON i.orchard_id=o.id
                WHERE i.orchard_id=? ORDER BY i.date DESC
            """
            rows = db.execute(sql, (orchard_id,)).fetchall()
        else:
            sql = """
                SELECT i.*, o.name AS orchard_name, o.region
                FROM inspections i JOIN orchards o ON i.orchard_id=o.id
                ORDER BY i.date DESC
            """
            rows = db.execute(sql).fetchall()
        return [dict(r) for r in rows]


def get_inspection(iid: int) -> dict | None:
    with _conn() as db:
        r = db.execute("""
            SELECT i.*, o.name AS orchard_name, o.region, o.owner,
                   o.lat, o.lon
            FROM inspections i JOIN orchards o ON i.orchard_id=o.id
            WHERE i.id=?
        """, (iid,)).fetchone()
        return dict(r) if r else None


def delete_inspection(iid: int):
    with _conn() as db:
        db.execute("DELETE FROM inspections WHERE id=?", (iid,))


# ── Dashboard stats ──────────────────────────────────────────────────────────

def dashboard_stats() -> dict:
    with _conn() as db:
        n_orchards = db.execute("SELECT COUNT(*) FROM orchards").fetchone()[0]
        n_insp     = db.execute("SELECT COUNT(*) FROM inspections").fetchone()[0]
        n_diseased = db.execute(
            "SELECT COUNT(*) FROM inspections WHERE prediction LIKE '%Diseased%' AND is_uncertain=0"
        ).fetchone()[0]
        n_uncertain = db.execute(
            "SELECT COUNT(*) FROM inspections WHERE is_uncertain=1"
        ).fetchone()[0]
        n_healthy  = n_insp - n_diseased - n_uncertain
        # Trend: disease rate last 30 days vs previous 30
        trend_rows = db.execute("""
            SELECT
              SUM(CASE WHEN date >= date('now','-30 days') AND prediction LIKE '%Diseased%' AND is_uncertain=0 THEN 1 ELSE 0 END) AS recent_d,
              SUM(CASE WHEN date >= date('now','-30 days') THEN 1 ELSE 0 END) AS recent_t,
              SUM(CASE WHEN date BETWEEN date('now','-60 days') AND date('now','-30 days') AND prediction LIKE '%Diseased%' AND is_uncertain=0 THEN 1 ELSE 0 END) AS prev_d,
              SUM(CASE WHEN date BETWEEN date('now','-60 days') AND date('now','-30 days') THEN 1 ELSE 0 END) AS prev_t
            FROM inspections
        """).fetchone()
        recent_rate = (trend_rows[0] / trend_rows[1] * 100) if trend_rows[1] else 0
        prev_rate   = (trend_rows[2] / trend_rows[3] * 100) if trend_rows[3] else 0
        trend_delta = round(recent_rate - prev_rate, 1)

        return {
            "orchards":     n_orchards,
            "inspections":  n_insp,
            "diseased":     n_diseased,
            "uncertain":    n_uncertain,
            "healthy":      n_healthy,
            "disease_rate": round(n_diseased / n_insp * 100, 1) if n_insp else 0.0,
            "trend_delta":  trend_delta,
        }


def trend_series() -> list:
    """Return daily (date, disease_rate%) for the last 60 days."""
    with _conn() as db:
        rows = db.execute("""
            SELECT date,
                   COUNT(*) AS total,
                   SUM(CASE WHEN prediction LIKE '%Diseased%' AND is_uncertain=0 THEN 1 ELSE 0 END) AS diseased
            FROM inspections
            WHERE date >= date('now','-60 days')
            GROUP BY date
            ORDER BY date
        """).fetchall()
        return [{"date": r["date"],
                 "rate": round(r["diseased"] / r["total"] * 100, 1) if r["total"] else 0}
                for r in rows]


def orchard_disease_rates() -> list:
    """Return (orchard_name, disease_rate%) for all orchards with inspections."""
    with _conn() as db:
        rows = db.execute("""
            SELECT o.name,
                   COUNT(i.id) AS total,
                   SUM(CASE WHEN i.prediction LIKE '%Diseased%' AND i.is_uncertain=0 THEN 1 ELSE 0 END) AS diseased
            FROM orchards o
            JOIN inspections i ON i.orchard_id = o.id
            GROUP BY o.id
            HAVING total > 0
            ORDER BY diseased * 1.0 / total DESC
        """).fetchall()
        return [{"name": r["name"],
                 "rate": round(r["diseased"] / r["total"] * 100, 1)}
                for r in rows]
