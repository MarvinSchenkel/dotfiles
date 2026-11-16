"""Render a repro write-up (`repros/<repo>-<n>.md`) as a standalone HTML page.

The write-ups are loose key/list text, not strict markdown, so this handles only what they use: `#`/`##`
headings, `---`, `key: value` lines, numbered and dashed lists with indented continuations, code fences,
inline code, **bold** and bare URLs. Runs on Python 3.9, stdlib only.
"""
import re
from html import escape
from typing import List, Optional, Tuple

OUTCOMES = {"hw": ("reproduced", "ok"), "norepro": ("not reproduced", "muted"), "blocked": ("blocked", "warn")}
KEY = re.compile(r"(?:\*\*)?([a-z_]+):(?:\*\*)?(?:\s+(.*))?$")  # two write-ups bold the key
OL_ITEM = re.compile(r" ?\d+\.\s+(.*)$")
UL_ITEM = re.compile(r" ?-\s+(.*)$")
REF = re.compile(r"(?:([\w.-]+)/)?([\w.-]+)#(\d+)")
CODE = re.compile(r"`([^`]+)`")
URL = re.compile(r"https?://[^\s<]+?(?=[.,;:!?)\]]*(?:\s|$))")
BOLD = re.compile(r"\*\*(.+?)\*\*")
DEFAULT_OWNER = "music-assistant"

CSS = """
:root { --foreground: #18201d; --muted-foreground: #5b6863; --border: #d9e0dc; --card: #ffffff;
  --background: #f4f6f5; --accent: #eaefec; --warning: #a66a12; --info: #2c5e8c; --ok: #2f7d4f;
  --radius: 8px; --font-sans: system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, monospace; color-scheme: light; }
@media (prefers-color-scheme: dark) { :root { --foreground: #e4eae7; --muted-foreground: #95a39d; --border: #2c3632;
  --card: #1a211e; --background: #121715; --accent: #1f2824; --warning: #e2a64a; --info: #7fb0de; --ok: #6fcf97;
  color-scheme: dark; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--background); color: var(--foreground); font: 15px/1.6 var(--font-sans);
  padding: 28px max(16px, env(safe-area-inset-right, 0px)) 72px max(16px, env(safe-area-inset-left, 0px)); }
main { max-width: 860px; margin: 0 auto; }
a { color: var(--info); text-decoration: none; } a:hover { text-decoration: underline; }
nav { display: flex; gap: 16px; font-size: 13px; margin-bottom: 20px; }
h1 { font-size: 22px; line-height: 1.3; margin: 0 0 16px; overflow-wrap: anywhere; }
h2 { font-size: 18px; margin: 32px 0 12px; }
h2.label, .kv .label { font-size: 11.5px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase;
  color: var(--muted-foreground); }
h2.label { margin: 22px 0 6px; }
.kv { margin: 4px 0; } .kv .label { margin-right: 10px; }
p { margin: 6px 0; overflow-wrap: anywhere; }
ol, ul { margin: 6px 0; padding-left: 26px; }
li { margin: 4px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
code { font: 0.88em var(--font-mono); background: var(--accent); border-radius: 4px; padding: 1px 4px; }
pre { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px;
  margin: 8px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
pre code { background: none; padding: 0; font-size: 13px; }
hr { border: 0; border-top: 1px solid var(--border); margin: 36px 0; }
.badge { --b: var(--muted-foreground); display: inline-block; font-size: 12px; font-weight: 600; padding: 1px 9px;
  border-radius: 999px; color: var(--b); border: 1px solid var(--b);
  background: color-mix(in srgb, var(--b) 12%, transparent); }
.badge.ok { --b: var(--ok); } .badge.warn { --b: var(--warning); }
"""


def render(text: str) -> str:
    """Return a complete HTML page for a repro write-up."""
    lines = _unwrap(text.splitlines())
    title = next((line[2:].strip() for line in lines if line.startswith("# ")), "Repro")
    body: List[str] = []
    fence: Optional[List[str]] = None
    items: List[str] = []
    kind = ""
    for line in lines:
        if fence is not None:
            if line.lstrip().startswith("```"):
                body.append(f"<pre><code>{escape(chr(10).join(fence))}</code></pre>")
                fence = None
            else:
                fence.append(line)
            continue
        item = _list_item(line)
        if items and not item and line[:1].isspace() and line.strip():
            # Keep indentation past the item's own two spaces; `li` is pre-wrap, so nested lines stay nested.
            items[-1] += "\n" + (line[2:] if line.startswith("  ") else line.strip())
            continue
        if item and item[0] == kind:
            items.append(item[1])
            continue
        if items:
            body.append(_list(kind, items))
            items, kind = [], ""
        if item:
            kind, items = item[0], [item[1]]
        elif line.lstrip().startswith("```"):
            fence = []
        else:
            body.append(_block(line))
    if items:
        body.append(_list(kind, items))
    if fence is not None:
        body.append(f"<pre><code>{escape(chr(10).join(fence))}</code></pre>")
    nav = '<a href="/attention.html">&larr; Attention</a>' + _issue_link(title)
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{CSS}</style></head>"
        f"<body><main><nav>{nav}</nav>\n{''.join(b for b in body if b)}\n</main></body></html>\n"
    )


def _unwrap(lines: List[str]) -> List[str]:
    """Drop a fence that wraps the whole file, which some write-ups have."""
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    if len(lines) > 1 and lines[0].strip() == "```" and lines[-1].strip() == "```":
        return lines[1:-1]
    return lines


def _list_item(line: str) -> Optional[Tuple[str, str]]:
    """The list kind and item text when the line starts a list item."""
    for kind, pattern in (("ol", OL_ITEM), ("ul", UL_ITEM)):
        m = pattern.match(line)
        if m:
            return kind, m.group(1)
    return None


def _list(kind: str, items: List[str]) -> str:
    """Render collected list items."""
    return f"<{kind}>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + f"</{kind}>"


def _block(line: str) -> str:
    """Render one line outside lists and fences."""
    if not line.strip():
        return ""
    if line.startswith("## "):
        return f"<h2>{_inline(line[3:])}</h2>"
    if line.startswith("# "):
        return f"<h1>{_inline(line[2:])}</h1>"
    if line.strip() == "---":
        return "<hr>"
    m = KEY.match(line)
    if not m:
        return f"<p>{_inline(line)}</p>"
    key, value = m.group(1), (m.group(2) or "").strip()
    if not value:
        return f'<h2 class="label">{escape(key.replace("_", " "))}</h2>'
    label = f'<span class="label">{escape(key.replace("_", " "))}</span>'
    if key == "outcome":
        text, tone = OUTCOMES.get(value, (value, "muted"))
        return f'<p class="kv">{label}<span class="badge {tone}">{escape(text)}</span></p>'
    return f'<p class="kv">{label}{_inline(value)}</p>'


def _inline(text: str) -> str:
    """Escape text, then mark up inline code, bold and URLs outside code."""
    parts = CODE.split(text)
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append(f"<code>{escape(part)}</code>")
            continue
        part = URL.sub(lambda m: f'<a href="{m.group(0)}" target="_blank" rel="noopener">{m.group(0)}</a>', escape(part))
        out.append(BOLD.sub(r"<strong>\1</strong>", part))
    return "".join(out)


def _issue_link(title: str) -> str:
    """A GitHub link for the `owner/repo#n` (owner defaults to music-assistant) at the start of the title."""
    m = REF.match(title)
    if not m:
        return ""
    owner, repo, n = m.group(1) or DEFAULT_OWNER, m.group(2), m.group(3)
    url = f"https://github.com/{owner}/{repo}/issues/{n}"
    return f'<a href="{url}" target="_blank" rel="noopener">{escape(f"{owner}/{repo}#{n}")} on GitHub</a>'
