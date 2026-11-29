#!/usr/bin/env python3
"""Stdlib-only local preview server and Markdown-to-HTML5 renderer."""

from __future__ import annotations

import argparse
from functools import lru_cache
import html
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT_DIR = Path(__file__).resolve().parent.parent
SPONSORS_LIGHT_REWRITES = {
    "https://raw.githubusercontent.com/FrankXLT/.github/main/sponsors.svg",
    "./sponsors.svg",
}
SPONSORS_DARK_REWRITES = {
    "https://raw.githubusercontent.com/FrankXLT/.github/main/sponsors-dark.svg",
    "./sponsors-dark.svg",
}
_INLINE_CODE_RE = re.compile(r"(`[^`]+`)")
_INLINE_TOKEN_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*")
_TABLE_SEP_RE = re.compile(r"^\|?(?:\s*:?-{3,}:?\s*\|)+\s*(?::?-{3,}:?\s*\|?)?$")
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$")
_BANNER_RE = re.compile(r'^<p\s+align=["\']center["\']\s*>.*</p>$')
_SRCSET_DESC_RE = re.compile(r"^\d+(?:\.\d+)?[wx]$")


def _safe_url(url: str) -> str | None:
    """Allow only safe http(s) URLs or local /sponsors.svg and /sponsors-dark.svg routes."""
    cleaned = url.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return None
    if cleaned in SPONSORS_LIGHT_REWRITES or cleaned == "/sponsors.svg":
        return "/sponsors.svg"
    if cleaned in SPONSORS_DARK_REWRITES or cleaned == "/sponsors-dark.svg":
        return "/sponsors-dark.svg"
    parsed = urlsplit(cleaned)
    return cleaned if parsed.scheme.lower() in {"http", "https"} and parsed.netloc else None


def _safe_srcset(srcset: str) -> str | None:
    """Validate every comma-separated candidate in a <source srcset> attribute."""
    items: list[str] = []
    for raw in srcset.split(","):
        parts = raw.strip().split()
        if not parts or len(parts) > 2:
            return None
        safe = _safe_url(parts[0])
        if safe is None:
            return None
        if len(parts) == 2 and not _SRCSET_DESC_RE.match(parts[1]):
            return None
        items.append(safe if len(parts) == 1 else f"{safe} {parts[1]}")
    return ", ".join(items) if items else None


class _BannerParser(HTMLParser):
    """Strict parser for the centered sponsors banner <picture>/<img> block."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.valid = True
        self.href: str | None = None
        self.sources: list[dict[str, str]] = []
        self.img: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        if tag == "p" and amap.get("align") == "center":
            return
        if tag == "picture":
            return
        if tag == "a" and self.href is None:
            self.href = _safe_url(amap.get("href", ""))
            self.valid = self.valid and (self.href is not None)
            return
        if tag == "source":
            srcset = _safe_srcset(amap.get("srcset", ""))
            media = amap.get("media", "").strip()
            if srcset is None or not media:
                self.valid = False
                return
            self.sources.append({"media": media, "srcset": srcset})
            return
        if tag == "img" and self.img is None:
            src = _safe_url(amap.get("src", ""))
            if src is None:
                self.valid = False
                return
            w = amap.get("width", "")
            self.img = {"src": src, "alt": amap.get("alt", ""), "width": w if w.isdigit() else ""}
            return
        self.valid = False

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.valid = False


def _render_banner_block(line: str) -> str | None:
    """Render an explicit safe <p align='center'> banner or return None."""
    if not _BANNER_RE.match(line):
        return None
    parser = _BannerParser()
    parser.feed(line)
    parser.close()
    if not parser.valid or parser.img is None:
        return None
    w_attr = f' width="{parser.img["width"]}"' if parser.img["width"] else ""
    img = (
        f'<img src="{html.escape(parser.img["src"], quote=True)}" '
        f'alt="{html.escape(parser.img["alt"], quote=True)}"{w_attr} />'
    )
    if parser.sources:
        srcs = "".join(
            f'<source media="{html.escape(s["media"], quote=True)}" '
            f'data-base-media="{html.escape(s["media"], quote=True)}" '
            f'srcset="{html.escape(s["srcset"], quote=True)}" />'
            for s in parser.sources
        )
        media_el = f"<picture>{srcs}{img}</picture>"
    else:
        media_el = img
    inner = f'<a href="{html.escape(parser.href, quote=True)}">{media_el}</a>' if parser.href else media_el
    return f'<div class="banner-frame">{inner}</div>'


def _render_inline(text: str) -> str:
    """Escape text and render inline code, bold spans, and safe links."""
    out: list[str] = []
    for seg in _INLINE_CODE_RE.split(text):
        if seg.startswith("`") and seg.endswith("`") and len(seg) >= 2:
            out.append(f"<code>{html.escape(seg[1:-1])}</code>")
            continue
        pos = 0
        for m in _INLINE_TOKEN_RE.finditer(seg):
            if m.start() > pos:
                out.append(html.escape(seg[pos:m.start()]))
            label, url, bold = m.groups()
            if bold is not None:
                out.append(f"<strong>{html.escape(bold)}</strong>")
            else:
                safe = _safe_url(url)
                esc = html.escape(label)
                out.append(f'<a href="{html.escape(safe, quote=True)}">{esc}</a>' if safe else esc)
            pos = m.end()
        if pos < len(seg):
            out.append(html.escape(seg[pos:]))
    return "".join(out)


def _strip_md(text: str) -> str:
    """Strip inline Markdown markers for plain text labels and titles."""
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text).strip()


def _split_row(line: str) -> list[str]:
    """Split a GFM pipe-table row into trimmed cell strings."""
    s = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip() for cell in s.split("|")]


def _render_table(rows: list[str]) -> str:
    """Render a GFM pipe table inside an accessible responsive wrapper."""
    headers = _split_row(rows[0])
    labels = [_strip_md(h) for h in headers]
    ths = "".join(f'<th scope="col">{_render_inline(h)}</th>' for h in headers)
    body = []
    for row in rows[2:]:
        tds = [
            f'<td data-label="{html.escape(labels[i] if i < len(labels) else f"Col {i + 1}", quote=True)}">'
            f"{_render_inline(c)}</td>"
            for i, c in enumerate(_split_row(row))
        ]
        body.append(f"<tr>{''.join(tds)}</tr>")
    return (
        '<div tabindex="0" role="region" aria-label="Data table" class="table-wrapper">'
        f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    )


def markdown_to_html(md_text: str) -> tuple[str, str]:
    """Convert Markdown text into (page_title, semantic_html_body)."""
    lines, blocks, title, found_h1, i = md_text.splitlines(), [], "FrankXLT Preview", False, 0
    while i < len(lines):
        cur = lines[i].strip()
        if not cur:
            i += 1
        elif cur.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            blocks.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
        elif (banner := _render_banner_block(cur)) is not None:
            blocks.append(banner)
            i += 1
        elif (hm := _HEADING_RE.match(cur)) is not None:
            lvl, raw = len(hm.group(1)), hm.group(2).strip()
            if lvl == 1 and not found_h1:
                title, found_h1 = _strip_md(raw), True
                blocks.append(f'<h1 tabindex="-1">{_render_inline(raw)}</h1>')
            else:
                blocks.append(f"<h{lvl}>{_render_inline(raw)}</h{lvl}>")
            i += 1
        elif cur.startswith("|") and i + 1 < len(lines) and _TABLE_SEP_RE.match(lines[i + 1].strip()):
            t_rows = [lines[i], lines[i + 1]]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                t_rows.append(lines[i])
                i += 1
            blocks.append(_render_table(t_rows))
        elif cur.startswith(("- ", "* ")):
            items = []
            while i < len(lines) and lines[i].strip().startswith(("- ", "* ")):
                items.append(f"<li>{_render_inline(lines[i].strip()[2:].strip())}</li>")
                i += 1
            blocks.append(f"<ul>{''.join(items)}</ul>")
        else:
            para = []
            while i < len(lines):
                s = lines[i].strip()
                is_tbl = s.startswith("|") and i + 1 < len(lines) and _TABLE_SEP_RE.match(lines[i + 1].strip())
                if para and (not s or s.startswith(("```", "- ", "* ")) or _HEADING_RE.match(s) or _render_banner_block(s) is not None or is_tbl):
                    break
                para.append(s)
                i += 1
            blocks.append(f"<p>{_render_inline(' '.join(para))}</p>")
    return title, "\n".join(blocks)


@lru_cache(maxsize=1)
def _base_css() -> str:
    """Return responsive, theme-aware CSS compliant with modern web guidance."""
    return (
        ':root{color-scheme:light dark;--bg:#fff;--surface:#f6f8fa;--text:#1f2328;--muted:#59636e;--border:#d0d7de;--link:#0969da;--code-bg:#eff1f3;}'
        ':root[data-theme="white"]{color-scheme:light;--bg:#fff;--surface:#f6f8fa;--text:#1f2328;--muted:#59636e;--border:#d0d7de;--link:#0969da;--code-bg:#eff1f3;}'
        ':root[data-theme="paper"]{color-scheme:light;--bg:#fbf8f1;--surface:#f2ede2;--text:#26231f;--muted:#615b52;--border:#ddd5c7;--link:#1c5fb8;--code-bg:#ebe4d6;}'
        ':root[data-theme="dark-paper"]{color-scheme:dark;--bg:#1c1b19;--surface:#252320;--text:#ece7df;--muted:#b0a99e;--border:#3a3630;--link:#79b8ff;--code-bg:#2d2a26;}'
        ':root[data-theme="dark"]{color-scheme:dark;--bg:#0d1117;--surface:#161b22;--text:#e6edf3;--muted:#8b949e;--border:#30363d;--link:#58a6ff;--code-bg:#1f242c;}'
        '@media(prefers-color-scheme:dark){:root:not([data-theme="white"]):not([data-theme="paper"]){color-scheme:dark;--bg:#0d1117;--surface:#161b22;--text:#e6edf3;--muted:#8b949e;--border:#30363d;--link:#58a6ff;--code-bg:#1f242c;}}'
        '*,*::before,*::after{box-sizing:border-box;}html,body{margin:0;padding:0;max-inline-size:100%;overflow-x:clip;}'
        'body{background:var(--bg);color:var(--text);font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;line-height:1.6;}'
        'header{border-block-end:1px solid var(--border);background:var(--surface);}'
        'nav{max-inline-size:56rem;margin-inline:auto;padding:.75rem 1rem;display:flex;flex-wrap:wrap;gap:.75rem 1.25rem;align-items:center;}'
        'nav a{color:var(--muted);text-decoration:none;font-weight:600;font-size:.95rem;}'
        'nav a[aria-current="page"]{color:var(--link);text-decoration:underline;text-underline-offset:.3rem;}'
        'main{max-inline-size:56rem;margin-inline:auto;padding:1.5rem 1rem 3rem;}'
        'h1,h2,h3{line-height:1.25;margin-block:1.5rem .75rem;}h1{margin-block-start:.25rem;font-size:clamp(1.75rem,3vw,2.2rem);}a{color:var(--link);}'
        'code{background:var(--code-bg);padding:.12rem .35rem;border-radius:.25rem;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.9em;}'
        'td code{white-space:nowrap;}'
        'pre{background:var(--code-bg);border:1px solid var(--border);border-radius:.5rem;padding:1rem;overflow-x:auto;max-inline-size:100%;white-space:pre-wrap;overflow-wrap:anywhere;}pre code{background:none;padding:0;}'
        '.banner-frame{display:flex;justify-content:center;margin-block:1.25rem;max-inline-size:100%;}.banner-frame a{display:block;max-inline-size:100%;}'
        'img{max-inline-size:100%;block-size:auto;height:auto;display:block;}'
        '.table-wrapper{container-type:inline-size;overflow-x:auto;max-inline-size:100%;margin-block:1.25rem;}'
        'table{border-collapse:collapse;inline-size:100%;}th,td{border:1px solid var(--border);padding:.6rem .75rem;text-align:start;vertical-align:top;}th{background:var(--surface);font-weight:600;}'
        '@container (width < 600px){thead{display:none;}tbody tr{display:grid;gap:.375rem;padding:.75rem;margin-block-end:.75rem;border:1px solid var(--border);border-radius:.5rem;background:var(--surface);}'
        'tbody td{display:block;border:0;padding:.125rem 0;word-break:break-word;}tbody td::before{content:attr(data-label) ": ";font-weight:600;color:var(--muted);}}'
    )


def _theme_sync_scripts() -> tuple[str, str]:
    """Return early-head and post-DOM theme synchronization scripts."""
    head_js = (
        "(function(){try{var t=localStorage.getItem('theme');"
        "if(['white','paper','dark-paper','dark'].indexOf(t)!==-1)"
        "{document.documentElement.dataset.theme=t;}}catch(e){}})();"
    )
    body_js = (
        "(function(){function sync(){var t=document.documentElement.dataset.theme||'';"
        "var isDark=t==='dark'||t==='dark-paper';var isLight=t==='white'||t==='paper';"
        "document.querySelectorAll('.banner-frame picture source[data-base-media]').forEach(function(s){"
        "s.media=isDark?'all':(isLight?'not all':(s.dataset.baseMedia||'(prefers-color-scheme: dark)'));});}"
        "sync();if(window.MutationObserver){new MutationObserver(sync).observe(document.documentElement,"
        "{attributes:true,attributeFilter:['data-theme']});}"
        "if(window.matchMedia){var mq=window.matchMedia('(prefers-color-scheme: dark)');"
        "if(mq.addEventListener){mq.addEventListener('change',sync);}}})();"
    )
    return head_js, body_js


def render_markdown_document(md_path: Path, active_route: str) -> str:
    """Render a repository Markdown file into a full responsive HTML5 document."""
    title, body_html = markdown_to_html(Path(md_path).read_text(encoding="utf-8"))
    home_cur = ' aria-current="page"' if active_route in {"/", "/index.html"} else ""
    readme_cur = ' aria-current="page"' if active_route == "/readme" else ""
    head_js, body_js = _theme_sync_scripts()
    return (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        '<meta name="color-scheme" content="light dark" />\n'
        '<link rel="icon" href="data:," />\n'
        f"<title>{html.escape(title)} — Preview</title>\n<script>{head_js}</script>\n<style>{_base_css()}</style>\n</head>\n<body>\n"
        f'<header><nav aria-label="Preview navigation"><a href="/"{home_cur}>Profile Overview (WF-01)</a>'
        f'<a href="/readme"{readme_cur}>Root Overview (WF-03)</a></nav></header>\n'
        f"<main>\n{body_html}\n</main>\n<script>{body_js}</script>\n</body>\n</html>\n"
    )


class _PreviewHandler(BaseHTTPRequestHandler):
    """Serve local Markdown previews, light/dark SVG banners, and health check."""

    def _send(
        self,
        status: int,
        content_type: str,
        payload: bytes,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        route = urlsplit(self.path).path
        if route == "/favicon.ico":
            return self._send(204, "", b"")
        if route == "/health":
            return self._send(200, "application/json; charset=utf-8", b'{"status": "ok"}')
        if route in {"/sponsors.svg", "/sponsors-dark.svg"}:
            svg = ROOT_DIR / route.lstrip("/")
            if not svg.is_file():
                return self._send(404, "text/plain; charset=utf-8", b"Not Found")
            csp = {"Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:"}
            return self._send(200, "image/svg+xml; charset=utf-8", svg.read_bytes(), csp)
        routes = {"/": ROOT_DIR / "profile" / "README.md", "/index.html": ROOT_DIR / "profile" / "README.md", "/readme": ROOT_DIR / "README.md"}
        md_path = routes.get(route)
        if md_path is None or not md_path.is_file():
            return self._send(404, "text/plain; charset=utf-8", b"Not Found")
        return self._send(200, "text/html; charset=utf-8", render_markdown_document(md_path, route).encode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Parse CLI args and run the local preview HTTP server."""
    parser = argparse.ArgumentParser(description="Local preview server for FrankXLT/.github.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8791, help="Bind port (default: 8791)")
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), _PreviewHandler)
    print(f"Serving preview at http://{args.host}:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
