"""
ledger.py — Ledger: knowledge recall agent.

Searches KIOS DB for past evaluations matching a query.
Returns formatted results with tier, title, channel, date, and summary.

Primary interface:
  recall(query, db_path, limit=5) -> str
"""

import sqlite3
from pathlib import Path

TIER_EMOJI = {
    "deep_watch": "🟢",
    "skim": "🟡",
    "summary_only": "🟠",
    "skip": "⚫",
    "DISCARD": "🔴",
}


def recall(query: str, db_path: Path, limit: int = 5) -> str:
    """
    Search KIOS DB for past evaluations matching query.

    Searches across: title, channel, summary, reasoning.
    Returns formatted Telegram-ready string.
    """
    if not query.strip():
        return "Usage: /recall &lt;query&gt;\n\nExample: /recall machine learning"

    if not db_path.exists():
        return "❌ KIOS DB not found."

    terms = query.strip().split()
    limit = min(max(limit, 1), 20)

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row

        # Build a LIKE clause for each term across all searchable fields
        # A row matches if ALL terms appear somewhere across the searchable fields
        clauses = []
        params = []
        for term in terms:
            pattern = f"%{term}%"
            clauses.append(
                "(title LIKE ? OR channel LIKE ? OR summary LIKE ? OR reasoning LIKE ?)"
            )
            params.extend([pattern, pattern, pattern, pattern])

        where = " AND ".join(clauses) if clauses else "1=1"

        rows = conn.execute(
            f"SELECT title, channel, tier, summary, reasoning, url, created_at "
            f"FROM content_items WHERE {where} "
            f"ORDER BY created_at DESC LIMIT ?",
            params + [limit],
        ).fetchall()

        total_matches = conn.execute(
            f"SELECT COUNT(*) FROM content_items WHERE {where}",
            params,
        ).fetchone()[0]

    if not rows:
        return f"📚 <b>Ledger</b> — no results for <i>{query}</i>\n\nNothing in KIOS DB matches that query."

    shown = len(rows)
    header = (
        f"📚 <b>Ledger — Recall</b>\n"
        f"Query: <i>{query}</i>  |  {total_matches} match{'es' if total_matches != 1 else ''}"
        f"{f'  (showing {shown})' if total_matches > shown else ''}\n"
    )

    entries = []
    for r in rows:
        emoji = TIER_EMOJI.get(r["tier"], "⚪")
        title = r["title"] or "Unknown"
        channel = r["channel"] or "Unknown"
        date = (r["created_at"] or "")[:10]
        summary = (r["summary"] or "—")[:150]
        entries.append(
            f"{emoji} <b>{title}</b>\n"
            f"   {channel}  |  {r['tier']}  |  {date}\n"
            f"   {summary}"
        )

    return header + "\n\n" + "\n\n".join(entries)


def stats_by_channel(db_path: Path, limit: int = 10) -> str:
    """Return top channels by evaluation count."""
    if not db_path.exists():
        return "❌ KIOS DB not found."

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT channel, COUNT(*) as n, "
            "SUM(CASE WHEN tier='deep_watch' THEN 1 ELSE 0 END) as dw "
            "FROM content_items WHERE channel IS NOT NULL "
            "GROUP BY channel ORDER BY n DESC LIMIT ?",
            (limit,),
        ).fetchall()

    if not rows:
        return "No channel data yet."

    lines = [f"<b>Top Channels in KIOS DB</b>\n"]
    for r in rows:
        lines.append(f"  <b>{r['channel']}</b> — {r['n']} eval{'s' if r['n'] != 1 else ''} ({r['dw']} deep_watch)")
    return "\n".join(lines)
