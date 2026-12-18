#!/usr/bin/env python3
"""
build.py – Parse data/team/ and data/projects/ directories, generate HTML
sections, and inject them into index.html between marker comments.

Each person has their own file under data/team/<name>.md.
Each project has its own file under data/projects/<name>.md.
Each news item has its own file under data/news/YYYY-MM-DD-<slug>.md. Its
`author:` field takes one name or several, separated by commas.
Files are processed in alphabetical order; prefix with numbers (01-, 02-, …)
to control display order. Ongoing projects are listed before completed ones.

Projects are placed on the strategy matrix (expertise × domain) through their
`domain:` and `expertise:` fields. The allowed values are defined in DOMAINS and
EXPERTISE below; an unknown value stops the build with a helpful message.

Markers expected in index.html:
    <!-- BEGIN:matrix -->         strategy matrix (table rows)
    <!-- BEGIN:projects -->       project list
    <!-- BEGIN:collaborators -->  team grid
    <!-- BEGIN:alumni -->         alumni line
    <!-- BEGIN:news -->           latest news on the home page

News also produces news/index.html, news/<slug>.html (one per post with a body)
and news/feed.xml (RSS). The news/ directory is fully generated: do not edit it.

Usage:
    python build.py                   # reads data/, writes index.html in-place
    python build.py --check           # dry-run: print generated HTML, no write
    python build.py --data other/dir  # override data directory
    python build.py --fetch-photos    # first download missing portraits from hevs.ch

Team photos, in order of preference:
    1. `picture:` field (path or URL)
    2. assets/team/<first-last>.jpg (or .png/.webp), e.g. assets/team/gregory-mermoud.jpg
    3. Gravatar of `email:`
    4. initials
With --fetch-photos, anyone with a `hevs:` profile URL and no photo of type 1 or 2
gets the portrait from their hevs.ch staff page saved as assets/team/<first-last>.jpg.
"""

from __future__ import annotations

import argparse
import email.utils
import hashlib
import html
import re
import sys
import unicodedata
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SITE_URL = "https://simlab-vs.ch"


# ── Strategy axes ────────────────────────────────────────────────────────────
# Expertise: key → (label, one-line description). Domains: key → label, with an
# icon in assets/icons/<key>.svg. The order here is the order on the site.

EXPERTISE: dict[str, tuple[str, str]] = {
    "hybrid-ml":       ("AI × Science & Engineering",
                        "Advanced data and AI methods for science & engineering."),
    "uq":              ("Uncertainty quantification",
                        "Making models know what they don't know."),
    "xai":             ("Explainable AI",
                        "Models that humans understand."),
    "computer-vision": ("Multimodal AI",
                        "Predict and decide from data produced by any kind of sensors."),
    "llm":             ("Language models & agents",
                        "Agentic systems that can be trusted."),
}

DOMAINS: dict[str, str] = {
    "energy":        "Energy & Hydropower",
    "environment":   "Environment & Natural hazards",
    "life-sciences": "Life sciences & Chemistry",
    "manufacturing": "Manufacturing & Industry",
    "digital":       "Cybersecurity & Defense",
}
ICON_DIR = Path("assets/icons")


# ── Data models ──────────────────────────────────────────────────────────────

@dataclass
class Project:
    title: str
    short: str = ""
    funding: str = ""
    period: str = ""
    partners: str = ""
    website: str = ""
    github: str = ""
    status: str = ""
    sector: str = ""
    domains: list[str] = field(default_factory=list)
    expertise: list[str] = field(default_factory=list)
    description: str = ""

    @property
    def name(self) -> str:
        """Acronym part of 'ACRONYM – Subtitle' titles, else the whole title."""
        return re.split(r"\s+[–—-]\s+", self.title, maxsplit=1)[0]

    @property
    def subtitle(self) -> str:
        parts = re.split(r"\s+[–—-]\s+", self.title, maxsplit=1)
        return parts[1] if len(parts) > 1 else ""

    @property
    def label(self) -> str:
        """Short label used on the strategy matrix."""
        return self.short or self.name

    @property
    def completed(self) -> bool:
        return self.status.lower() == "completed"


@dataclass
class Collaborator:
    name: str
    role: str = ""
    title: str = ""
    affiliation: str = ""
    website: str = ""
    portfolio: str = ""
    email: str = ""
    picture: str = ""
    interests: str = ""
    hevs: str = ""
    bio: str = ""

    @property
    def slug(self) -> str:
        ascii_name = unicodedata.normalize("NFKD", self.name).encode("ascii", "ignore").decode()
        return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


# ── Parser ───────────────────────────────────────────────────────────────────

_KNOWN_FIELDS = {
    "funding", "period", "partners", "website", "github", "status",
    "short", "domain", "expertise", "sector", "hevs",
    "role", "title", "affiliation", "email", "picture", "interests", "portfolio",
}

def _parse_entries(text: str) -> list[dict]:
    """
    Split markdown into entries starting at each ## heading.
    Each entry is a dict with 'heading', recognised key:value fields,
    and 'body' (remaining lines joined).
    Comment lines (<!-- ... -->) are stripped.
    """
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
    entries: list[dict] = []
    current: dict | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            if current is not None:
                entries.append(current)
            current = {"heading": line[3:].strip(), "_body_lines": []}
            continue
        if current is None:
            continue  # skip lines before first entry (e.g. # title, comments)

        # Try key: value field
        m = re.match(r'^([a-zA-Z_]+)\s*:\s*(.*)$', line)
        if m and m.group(1).lower() in _KNOWN_FIELDS:
            current[m.group(1).lower()] = m.group(2).strip().strip("<>")
        else:
            current["_body_lines"].append(raw_line)

    if current is not None:
        entries.append(current)

    for e in entries:
        e["body"] = "\n".join(e.pop("_body_lines")).strip()
    return entries


def _parse_md_files(dir_path: Path) -> list[dict]:
    """Read all *.md files from a directory (sorted by name) and parse entries."""
    entries = []
    for f in sorted(dir_path.glob("*.md")):
        entries.extend(_parse_entries(f.read_text()))
    return entries


def _split_keys(value: str, allowed: dict, field_name: str, project: str) -> list[str]:
    keys = [k.strip().lower() for k in value.split(",") if k.strip()]
    for k in keys:
        if k not in allowed:
            sys.exit(
                f"[build] Error in project '{project}': unknown {field_name} '{k}'.\n"
                f"        Allowed values: {', '.join(allowed)}"
            )
    return keys


def parse_projects(source: Path) -> list[Project]:
    entries = _parse_md_files(source) if source.is_dir() else _parse_entries(source.read_text())
    projects = [
        Project(
            title=e["heading"],
            short=e.get("short", ""),
            funding=e.get("funding", ""),
            period=e.get("period", ""),
            partners=e.get("partners", ""),
            website=e.get("website", ""),
            github=e.get("github", ""),
            status=e.get("status", ""),
            sector=e.get("sector", ""),
            domains=_split_keys(e.get("domain", ""), DOMAINS, "domain", e["heading"]),
            expertise=_split_keys(e.get("expertise", ""), EXPERTISE, "expertise", e["heading"]),
            description=" ".join(e.get("body", "").split()),
        )
        for e in entries
    ]
    # Stable sort: ongoing first, completed last, file order otherwise
    return sorted(projects, key=lambda p: p.completed)


def parse_collaborators(source: Path) -> list[Collaborator]:
    entries = _parse_md_files(source) if source.is_dir() else _parse_entries(source.read_text())
    return [
        Collaborator(
            name=e["heading"],
            role=e.get("role", ""),
            title=e.get("title", ""),
            affiliation=e.get("affiliation", ""),
            website=e.get("website", ""),
            portfolio=e.get("portfolio", ""),
            email=e.get("email", ""),
            picture=e.get("picture", ""),
            interests=e.get("interests", ""),
            hevs=e.get("hevs", ""),
            bio=e.get("body", ""),
        )
        for e in entries
    ]


# ── HTML helpers ──────────────────────────────────────────────────────────────

esc = html.escape


def _render_inline(text: str) -> str:
    """Render inline markdown (links, bold) within an already-plaintext string."""
    result = ""
    last_end = 0
    for m in re.finditer(r'\[([^\]]*)\]\(([^)]*)\)', text):
        result += re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', esc(text[last_end:m.start()]))
        result += f'<a href="{esc(m.group(2))}" target="_blank" rel="noopener">{esc(m.group(1))}</a>'
        last_end = m.end()
    result += re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', esc(text[last_end:]))
    return result


def _render_bio(text: str) -> str:
    """Convert plain text / simple markdown (bullets, links, bold) to HTML."""
    if not text.strip():
        return ""
    parts: list[str] = []
    in_list = False
    para_lines: list[str] = []

    def flush_para() -> None:
        if para_lines:
            parts.append(f'<p>{_render_inline(" ".join(para_lines))}</p>')
            para_lines.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("- ", "* ")):
            flush_para()
            if not in_list:
                parts.append("<ul>")
                in_list = True
            parts.append(f"<li>{_render_inline(stripped[2:])}</li>")
        else:
            if in_list:
                parts.append("</ul>")
                in_list = False
            if stripped:
                para_lines.append(stripped)
            else:
                flush_para()
    if in_list:
        parts.append("</ul>")
    flush_para()
    return "".join(parts)


# ── Renderers ─────────────────────────────────────────────────────────────────

def inline_icon(key: str) -> str:
    svg = (ICON_DIR / f"{key}.svg").read_text(encoding="utf-8")
    svg = svg.replace("<svg ", '<svg aria-hidden="true" focusable="false" ', 1)
    return " ".join(svg.split())


def render_matrix(projects: list[Project]) -> str:
    head = ['<th scope="col"><span class="axis">Expertise ↓ · Domain →</span></th>']
    for dk, name in DOMAINS.items():
        head.append(
            f'<th scope="col"><button class="hd" type="button" data-d="{dk}" data-label="{esc(name)}">'
            f'{inline_icon(dk)}{esc(name)}</button></th>'
        )
    rows = []
    for xk, (xname, xdesc) in EXPERTISE.items():
        cells = [
            f'<th scope="row"><button class="hd" type="button" data-x="{xk}" data-label="{esc(xname)}">'
            f'<b>{esc(xname)}</b><span>{esc(xdesc)}</span></button></th>'
        ]
        for dk, dname in DOMAINS.items():
            here = [p for p in projects if xk in p.expertise and dk in p.domains]
            if not here:
                cells.append(f'<td class="empty" data-x="{xk}" data-d="{dk}" title="Open to new collaborations"></td>')
                continue
            pills = "".join(
                f'<span class="pill{" done" if p.completed else ""}" data-p="{esc(p.label)}">{esc(p.label)}</span>'
                for p in here
            )
            aria = f'{xname} in {dname}: {", ".join(p.label for p in here)}'
            cells.append(f'<td tabindex="0" data-x="{xk}" data-d="{dk}" aria-label="{esc(aria)}">{pills}</td>')
        rows.append("        <tr>" + "".join(cells) + "</tr>")
    return (
        '      <table class="matrix" id="matrix">\n'
        f'        <thead><tr>{"".join(head)}</tr></thead>\n'
        '        <tbody>\n' + "\n".join(rows) + '\n        </tbody>\n'
        '      </table>'
    )


def render_projects(projects: list[Project]) -> str:
    if not projects:
        return "<p>No projects found.</p>"
    out = []
    for p in projects:
        sector = p.sector or (DOMAINS[p.domains[0]] if p.domains else "")
        status = (
            '<span class="status">Completed</span>' if p.completed
            else '<span class="status live">Ongoing</span>' if p.status else ""
        )
        sub = f" <small>{esc(p.subtitle)}</small>" if p.subtitle else ""
        links = []
        if p.website:
            host = re.sub(r"^https?://(www\.)?", "", p.website).rstrip("/")
            links.append(f'<a href="{esc(p.website)}" target="_blank" rel="noopener">{esc(host)} ↗</a>')
        if p.github:
            links.append(f'<a href="{esc(p.github)}" target="_blank" rel="noopener">GitHub ↗</a>')
        links_html = f'\n          <div class="links">{"".join(links)}</div>' if links else ""
        tags = "".join(f"<span>{esc(EXPERTISE[k][0])}</span>" for k in p.expertise)
        tags_html = f'\n          <div class="tags">{tags}</div>' if tags else ""
        meta = []
        for label, value in (("Funding", p.funding), ("Partners" if "," in p.partners else "Partner", p.partners), ("Period", p.period)):
            if value:
                meta.append(f"<dt>{label}</dt><dd>{esc(value)}</dd>")
        desc = f"\n          <p>{esc(p.description)}</p>" if p.description else ""
        out.append(f"""\
      <article class="proj{' done' if p.completed else ''}" data-d="{' '.join(p.domains)}" data-x="{' '.join(p.expertise)}" data-p="{esc(p.label)}">
        <div class="dom">{esc(sector)}{status}</div>
        <div>
          <h3>{esc(p.name)}{sub}</h3>{desc}{links_html}{tags_html}
        </div>
        <dl>{''.join(meta)}</dl>
      </article>""")
    return "\n".join(out)


# ── Team photos ───────────────────────────────────────────────────────────────

PHOTO_DIR = Path("assets/team")
_PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")
_HEVS_PROFILE = re.compile(r"^https://(www\.)?hevs\.ch/[a-z]{2}/collaborateurs/[a-z0-9-]+-\d+/?$")
_HEVS_PORTRAIT = re.compile(r'/media/image/\d+/medium_1_1/[^"\'?\s]+\.(?:jpe?g|png|webp)')


def local_photo(c: Collaborator) -> Path | None:
    for ext in _PHOTO_EXTS:
        f = PHOTO_DIR / f"{c.slug}{ext}"
        if f.exists():
            return f
    return None


def _http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "simlab-site-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def fetch_hevs_photos(people: list[Collaborator]) -> None:
    """Download portraits from hevs.ch staff pages for people without a photo.

    Never fails the build: problems are reported and the person keeps their
    current fallback (Gravatar or initials).
    """
    for c in people:
        if not c.hevs or c.picture or local_photo(c):
            continue
        if not _HEVS_PROFILE.match(c.hevs):
            print(f"[photos] {c.name}: 'hevs' must be a staff page like "
                  f"https://www.hevs.ch/en/collaborateurs/name-123456 (got {c.hevs})")
            continue
        try:
            page = _http_get(c.hevs).decode("utf-8", "replace")
            candidates = sorted(set(_HEVS_PORTRAIT.findall(page)))
            # Prefer files that look like this person's portrait; never the page header
            candidates = [u for u in candidates if "/header-" not in u]
            candidates.sort(key=lambda u: ("portrait" not in u, c.slug.split("-")[-1] not in u))
            if not candidates:
                print(f"[photos] {c.name}: no portrait on {c.hevs}")
                continue
            data = _http_get("https://www.hevs.ch" + candidates[0])
            ext = Path(candidates[0]).suffix.lower().replace(".jpeg", ".jpg")
            if not data or len(data) > 2_000_000:
                print(f"[photos] {c.name}: unexpected image size ({len(data)} bytes), skipped")
                continue
            PHOTO_DIR.mkdir(parents=True, exist_ok=True)
            dest = PHOTO_DIR / f"{c.slug}{ext}"
            dest.write_bytes(data)
            print(f"[photos] {c.name}: saved {dest} ({len(data) // 1024} KB)")
        except Exception as exc:  # network errors, HTTP errors, …
            print(f"[photos] {c.name}: could not fetch from {c.hevs} ({exc})")


def _avatar(c: Collaborator) -> str:
    initials = "".join(w[0].upper() for w in c.name.split()[:2])
    local = local_photo(c)
    if c.picture:
        src = c.picture
    elif local:
        src = local.as_posix()
    elif c.email:
        digest = hashlib.md5(c.email.strip().lower().encode()).hexdigest()
        src = f"https://www.gravatar.com/avatar/{digest}?s=400&d=mp"
    else:
        return f'<div class="ph" aria-hidden="true">{esc(initials)}</div>'
    return f'<img src="{esc(src)}" alt="" loading="lazy" />'


def render_collaborators(team: list[Collaborator]) -> str:
    if not team:
        return "<p>No team members found.</p>"
    out = []
    for c in team:
        display = f"{c.title} {c.name}".strip()
        link = c.website or c.portfolio
        name_html = (
            f'<a href="{esc(link)}" target="_blank" rel="noopener">{esc(display)}</a>' if link else esc(display)
        )
        side = []
        if c.interests:
            interests = ", ".join(t.strip().rstrip(".") for t in c.interests.split(",") if t.strip())
            side.append(f'<p class="int">{esc(interests)}</p>')
        links = []
        if c.website:
            links.append(f'<li><a href="{esc(c.website)}" target="_blank" rel="noopener">Website</a></li>')
        if c.portfolio:
            links.append(f'<li><a href="{esc(c.portfolio)}" target="_blank" rel="noopener">Publications</a></li>')
        if c.hevs:
            links.append(f'<li><a href="{esc(c.hevs)}" target="_blank" rel="noopener">HES-SO profile</a></li>')
        if links:
            side.append(f'<ul class="lnk">{"".join(links)}</ul>')
        bio = _render_bio(c.bio)
        if not (side or bio):
            out.append(f"""\
      <div class="person">
        {_avatar(c)}
        <h3>{name_html}</h3>
        <p>{esc(c.role)}</p>
      </div>""")
            continue
        panel_id = f"bio-{c.slug}"
        out.append(f"""\
      <div class="person">
        <button type="button" class="pic" aria-expanded="false" aria-controls="{panel_id}" aria-label="About {esc(c.name)}">{_avatar(c)}</button>
        <h3>{name_html}</h3>
        <p>{esc(c.role)}</p>
      </div>
      <div class="person-bio" id="{panel_id}" hidden>
        <div class="side"><h4>{esc(display)}</h4>{"".join(side)}</div>
        <div class="bio">{bio}</div>
      </div>""")
    return "\n".join(out)


def render_alumni(alumni: list[Collaborator]) -> str:
    if not alumni:
        return ""
    names = [
        f'<a href="{esc(a.website)}" target="_blank" rel="noopener">{esc(a.name)}</a>' if a.website else esc(a.name)
        for a in alumni
    ]
    return f'    <p class="alumni">Alumni: {", ".join(names)}</p>'


# ── News ──────────────────────────────────────────────────────────────────────

NEWS_DIR = Path("news")
_NEWS_FIELDS = {"date", "author", "tags", "image", "summary", "link", "source", "lang"}
_LANG_NOTE = {"fr": "in French", "de": "in German", "it": "in Italian"}


@dataclass
class NewsItem:
    slug: str
    title: str
    date: str
    authors: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    image: str = ""
    summary: str = ""
    link: str = ""
    source: str = ""
    lang: str = ""
    body: str = ""

    @property
    def external(self) -> bool:
        return bool(self.link)

    @property
    def path(self) -> str:
        """Address relative to the site root (or the external link)."""
        return self.link or f"news/{self.slug}.html"

    @property
    def byline(self) -> str:
        """'A', 'A and B', 'A, B and C'."""
        if len(self.authors) < 2:
            return "".join(self.authors)
        return ", ".join(self.authors[:-1]) + " and " + self.authors[-1]

    @property
    def nice_date(self) -> str:
        d = datetime.strptime(self.date, "%Y-%m-%d")
        return f"{d.day} {d.strftime('%B %Y')}"


def parse_news(source: Path) -> list[NewsItem]:
    """One item per file: '## Title', then key: value fields, then the Markdown body."""
    items: list[NewsItem] = []
    if not source.is_dir():
        return items
    for f in sorted(source.glob("*.md")):
        lines = re.sub(r"<!--.*?-->", "", f.read_text(), flags=re.DOTALL).splitlines()
        i = 0
        while i < len(lines) and not lines[i].startswith("## "):
            i += 1
        if i == len(lines):
            sys.exit(f"[build] Error in {f}: a news file must start with a '## Title' line")
        title = lines[i][3:].strip()
        i += 1
        meta: dict[str, str] = {}
        while i < len(lines):
            line = lines[i].strip()
            m = re.match(r"^([a-zA-Z_]+)\s*:\s*(.*)$", line)
            if m and m.group(1).lower() in _NEWS_FIELDS:
                meta[m.group(1).lower()] = m.group(2).strip().strip("<>")
            elif line:
                break
            i += 1
        body = "\n".join(lines[i:]).strip()

        prefix = re.match(r"^(\d{4}-\d{2}-\d{2})-(.+)$", f.stem)
        date = meta.get("date") or (prefix.group(1) if prefix else "")
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            sys.exit(f"[build] Error in {f}: 'date' must look like 2026-09-09 "
                     f"(or name the file 2026-09-09-my-post.md)")
        slug = prefix.group(2) if prefix else f.stem
        if not re.fullmatch(r"[a-z0-9-]+", slug):
            sys.exit(f"[build] Error in {f}: file names may only use lowercase letters, digits and '-'")
        if not body and not meta.get("link"):
            sys.exit(f"[build] Error in {f}: a news item needs either a text or a 'link:'")
        items.append(NewsItem(
            slug=slug, title=title, date=date,
            authors=[a.strip() for a in meta.get("author", "").split(",") if a.strip()],
            tags=[t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
            image=meta.get("image", ""),
            summary=meta.get("summary", ""),
            link=meta.get("link", ""),
            source=meta.get("source", ""),
            lang=meta.get("lang", "").lower(),
            body=body,
        ))
    seen: set[str] = set()
    for n in items:
        if n.slug in seen:
            sys.exit(f"[build] Error: two news files would both create news/{n.slug}.html")
        seen.add(n.slug)
    return sorted(items, key=lambda n: n.date, reverse=True)


def _relink(fragment: str, root: str) -> str:
    """Make site-relative links in a fragment work from a page `root` levels deep."""
    if not root:
        return fragment
    fragment = re.sub(r'href="#([^"]*)"', lambda m: f'href="{root}index.html#{m.group(1)}"', fragment)
    return re.sub(r'(src|href)="(?!https?:|mailto:|tel:|data:|#|/|\.\./)([^"]+)"',
                  lambda m: f'{m.group(1)}="{root}{m.group(2)}"', fragment)


def _news_meta(n: NewsItem, with_date: bool = True) -> str:
    parts = [esc(n.nice_date)] if with_date else []
    if n.external:
        host = n.source or re.sub(r"^https?://(www\.)?", "", n.link).split("/")[0]
        parts.append(f'<span class="ext">{esc(host)} ↗</span>')
    elif n.byline:
        parts.append(esc(n.byline))
    if n.lang in _LANG_NOTE:
        parts.append(_LANG_NOTE[n.lang])
    return " · ".join(parts)


def _news_link(n: NewsItem, root: str = "") -> str:
    target = ' target="_blank" rel="noopener"' if n.external else ""
    href = n.link if n.external else f"{root}{n.path}"
    return f'<a href="{esc(href)}"{target}>{esc(n.title)}</a>'


def _news_tags(n: NewsItem) -> str:
    if not n.tags:
        return ""
    return '<div class="news-tags">' + "".join(f"<span>{esc(t)}</span>" for t in n.tags) + "</div>"


def render_news_home(items: list[NewsItem]) -> str:
    if not items:
        return '    <p class="news-more">No news yet.</p>'
    cards = []
    for n in items[:3]:
        summary = f"\n        <p>{esc(n.summary)}</p>" if n.summary else ""
        cards.append(f"""\
      <article class="news-card">
        <div class="news-meta">{_news_meta(n)}</div>
        <h3>{_news_link(n)}</h3>{summary}
      </article>""")
    return (
        '    <div class="news-cards">\n' + "\n".join(cards) + "\n    </div>\n"
        '    <p class="news-more"><a href="news/index.html">All news →</a>'
        '<a href="news/feed.xml">RSS feed</a></p>'
    )


def _markdown(text: str, root: str) -> str:
    import markdown  # imported here so the rest of the build works without it
    out = markdown.markdown(text, extensions=["extra", "sane_lists", "smarty"], output_format="html")
    return _relink(out, root)


def _page(index_html: str, title: str, description: str, body: str,
          root: str, canonical: str, image: str = "") -> str:
    nav = re.search(r'<nav class="nav">.*?</nav>', index_html, re.S)
    footer = re.search(r"<footer>.*?</footer>", index_html, re.S)
    if not (nav and footer):
        sys.exit("[build] Error: index.html must contain <nav class=\"nav\"> and <footer> for news pages")
    og_image = f'\n  <meta property="og:image" content="{esc(SITE_URL + "/" + image)}" />' if image else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(canonical)}" />{og_image}
  <link rel="canonical" href="{esc(canonical)}" />
  <link rel="stylesheet" href="{root}assets/site.css" />
  <link rel="alternate" type="application/rss+xml" title="SIMLab news" href="{root}news/feed.xml" />
</head>
<body>
<!-- Generated by build.py from data/news/ – edit the Markdown files, not this page. -->

{_relink(nav.group(0), root)}

<main>
{body}
</main>

{_relink(footer.group(0), root)}
</body>
</html>
"""


def render_news_index(items: list[NewsItem], index_html: str) -> str:
    rows = []
    for n in items:
        summary = f"<p>{esc(n.summary)}</p>" if n.summary else ""
        rows.append(f"""\
      <li>
        <div class="when">{esc(n.nice_date)}</div>
        <div>
          <div class="news-meta">{_news_meta(n, with_date=False) or "&nbsp;"}</div>
          <h3>{_news_link(n, "../")}</h3>{summary}{_news_tags(n)}
        </div>
      </li>""")
    body = f"""\
<div class="wrap">
  <div class="page-head">
    <div class="eyebrow">News</div>
    <h1>News</h1>
    <p>Results, projects and the lab in the media. <a href="feed.xml">Subscribe via RSS</a>.</p>
  </div>
  <ul class="news-list">
{chr(10).join(rows) if rows else '      <li><div></div><div>No news yet.</div></li>'}
  </ul>
</div>"""
    return _page(index_html, "News – SIMLab", "News from SIMLab, the Scientific & Industrial "
                 "Machine Learning Laboratory at HES-SO Valais-Wallis.", body, "../",
                 f"{SITE_URL}/news/index.html")


def render_news_post(n: NewsItem, index_html: str) -> str:
    meta = esc(n.nice_date) + (f" · {esc(n.byline)}" if n.byline else "")
    lead = f'\n    <p class="lead">{esc(n.summary)}</p>' if n.summary else ""
    cover = (f'\n  <figure class="cover"><img src="../{esc(n.image)}" alt="" /></figure>'
             if n.image else "")
    body = f"""\
<article class="article">
  <a class="back" href="index.html">← All news</a>
  <header>
    <div class="news-meta">{meta}</div>
    <h1>{esc(n.title)}</h1>{lead}
  </header>{cover}
  <div class="prose">
{_markdown(n.body, "../")}
  </div>
  {_news_tags(n)}
</article>"""
    return _page(index_html, f"{n.title} – SIMLab", n.summary or n.title, body, "../",
                 f"{SITE_URL}/{n.path}", n.image)


def render_feed(items: list[NewsItem]) -> str:
    def x(t: str) -> str:
        return html.escape(t, quote=False)
    entries = []
    for n in items[:30]:
        link = n.link or f"{SITE_URL}/{n.path}"
        when = email.utils.format_datetime(
            datetime.strptime(n.date, "%Y-%m-%d").replace(hour=8, tzinfo=timezone.utc))
        entries.append(f"""\
    <item>
      <title>{x(n.title)}</title>
      <link>{x(link)}</link>
      <guid isPermaLink="true">{x(link)}</guid>
      <pubDate>{when}</pubDate>
      <description>{x(n.summary)}</description>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>SIMLab news</title>
    <link>{SITE_URL}/news/index.html</link>
    <description>News from the Scientific &amp; Industrial Machine Learning Laboratory, HES-SO Valais-Wallis</description>
    <language>en</language>
{chr(10).join(entries)}
  </channel>
</rss>
"""


def write_news(items: list[NewsItem], index_html: str) -> None:
    """Regenerate the news/ directory from scratch."""
    NEWS_DIR.mkdir(exist_ok=True)
    for old in list(NEWS_DIR.glob("*.html")) + list(NEWS_DIR.glob("*.xml")):
        old.unlink()
    (NEWS_DIR / "index.html").write_text(render_news_index(items, index_html))
    (NEWS_DIR / "feed.xml").write_text(render_feed(items))
    for n in items:
        if not n.external:
            (NEWS_DIR / f"{n.slug}.html").write_text(render_news_post(n, index_html))


# ── Injection ─────────────────────────────────────────────────────────────────

def inject(html_text: str, key: str, content: str) -> str:
    """Replace everything between <!-- BEGIN:key --> and <!-- END:key -->."""
    pattern = (
        r'(<!-- BEGIN:' + re.escape(key) + r' -->)'
        r'.*?'
        r'(<!-- END:' + re.escape(key) + r' -->)'
    )
    result, n = re.subn(pattern, lambda m: f"{m.group(1)}\n{content}\n    {m.group(2)}",
                        html_text, flags=re.DOTALL)
    if n == 0:
        sys.exit(f"[build] Error: marker <!-- BEGIN:{key} --> not found in index.html")
    return result


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true",
                    help="Print generated HTML without modifying index.html")
    ap.add_argument("--data", default="data",
                    help="Directory containing team/ and projects/ subdirs (default: data/)")
    ap.add_argument("--output", default="index.html",
                    help="HTML file to update in-place (default: index.html)")
    ap.add_argument("--fetch-photos", action="store_true",
                    help="Download missing team portraits from hevs.ch profiles (see `hevs:`)")
    args = ap.parse_args()

    data_dir = Path(args.data)
    team_source = data_dir / "team"
    projects_source = data_dir / "projects"
    for d in (team_source, projects_source):
        if not d.is_dir():
            sys.exit(f"[build] Error: {d} not found")

    people = parse_collaborators(team_source)
    projects = parse_projects(projects_source)
    news = parse_news(data_dir / "news")
    alumni = [c for c in people if c.role.lower() == "alumni"]
    team = [c for c in people if c.role.lower() != "alumni"]

    if args.fetch_photos:
        fetch_hevs_photos(team)

    sections = {
        "matrix": render_matrix(projects),
        "projects": render_projects(projects),
        "collaborators": render_collaborators(team),
        "alumni": render_alumni(alumni),
        "news": render_news_home(news),
    }

    if args.check:
        for key, content in sections.items():
            print(f"── {key} ".ljust(60, "─"))
            print(content)
        return

    index = Path(args.output)
    if not index.exists():
        sys.exit(f"[build] Error: {index} not found")
    text = index.read_text()
    for key, content in sections.items():
        text = inject(text, key, content)
    index.write_text(text)
    write_news(news, text)

    unplaced = [p.label for p in projects if not (p.domains and p.expertise)]
    posts = sum(not n.external for n in news)
    print(f"[build] Wrote {len(projects)} project(s), {len(team)} team member(s) and "
          f"{len(alumni)} alumni into {index}; {len(news)} news item(s), "
          f"{posts} with their own page, into {NEWS_DIR}/")
    if unplaced:
        print(f"[build] Note: not on the strategy matrix (missing domain or expertise): {', '.join(unplaced)}")


if __name__ == "__main__":
    main()
