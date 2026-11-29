"""Render a Report into one HTML document (data embedded as JSON)."""
from __future__ import annotations

import html
import json
import re
from collections import Counter
from datetime import datetime
from importlib.resources import files

from .model import JsonObject, Report


class HtmlRenderer:
    """Embed normalized report data in the packaged HTML template."""

    _PLACEHOLDER = re.compile(r"__(PAGE_TITLE|TITLE|DATA)__")
    DEFAULT_TITLE = "tskel report"

    def render(self, report: Report, title_override: str | None = None) -> str:
        """Escape values for their HTML contexts and fill the packaged template."""
        title = html.escape(self._title(report.title_hint, title_override))
        values = {
            "PAGE_TITLE": title,
            "TITLE": title,
            "DATA": self._embed(self._payload(report)),
        }
        # One pass, so text inside a value (e.g. a title containing "__DATA__") is never re-substituted.
        return self._PLACEHOLDER.sub(lambda m: values[m.group(1)], self._template())

    def _title(self, hint: str, override: str | None) -> str:
        if override and override.strip():
            return override.strip()
        return f"{self.DEFAULT_TITLE}: {hint}" if hint else self.DEFAULT_TITLE

    def _template(self) -> str:
        return files(__package__).joinpath("templates").joinpath("report.html").read_text(encoding="utf-8")

    def _payload(self, report: Report) -> JsonObject:
        decls = report.items["decl"]
        cats = Counter(d["cat"] for d in decls)
        languages = {f["language"] for f in report.files if f["language"]}
        return {
            "level": report.level,
            "total": len(decls),
            "fileCount": len(report.files),
            "entryCount": sum(1 for f in report.files if f["entry"]),
            "catCounts": dict(cats),
            "languages": sorted(languages),
            "hasNoLanguage": any(not f["language"] for f in report.files),
            "files": report.files,
            "items": report.items,
            "notes": report.notes,
            "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

    def _embed(self, payload: JsonObject) -> str:
        """JSON safe for a <script type="application/json"> block."""
        # ensure_ascii: lone surrogates and U+2028/9 in the input cannot break encoding or the page.
        s = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
        return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
