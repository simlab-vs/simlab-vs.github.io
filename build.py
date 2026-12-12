#!/usr/bin/env python3
"""
build.py – Parse data/team/ and data/projects/ directories, generate HTML
sections, and inject them into index.html between marker comments.

Each person has their own file under data/team/<name>.md.
Each project has its own file under data/projects/<name>.md.
Files are processed in alphabetical order; prefix with numbers (01-, 02-, …)
to control display order. Ongoing projects are listed before completed ones.

Projects are placed on the strategy matrix (expertise × domain) through their
`domain:` and `expertise:` fields. The allowed values are defined in DOMAINS and
EXPERTISE below; an unknown value stops the build with a helpful message.

Markers expected in index.html:
    <!-- BEGIN:stats -->          key figures in the hero
    <!-- BEGIN:matrix -->         strategy matrix (table rows)
    <!-- BEGIN:projects -->       project list
    <!-- BEGIN:collaborators -->  team grid
    <!-- BEGIN:alumni -->         alumni line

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
import hashlib
import html
import re
import sys
import unicodedata
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path


# ── Strategy axes ────────────────────────────────────────────────────────────
# key → (label, one-line description). The order here is the order on the site.

EXPERTISE: dict[str, tuple[str, str]] = {
    "hybrid-ml":       ("Hybrid & scientific ML",
                        "Differentiable physical and process models, coupled with learnable components."),
    "uq":              ("Uncertainty quantification",
                        "Bayesian calibration and probabilistic forecasts that say how much to trust them."),
    "xai":             ("Explainable AI",
                        "Models whose behaviour can be inspected and linked to known mechanisms."),
    "computer-vision": ("Computer vision",
                        "Measurement and inspection from images and 3D data."),
    "llm":             ("Language models & agents",
                        "LLM assistants and agentic systems that run on partners’ own infrastructure."),
}

DOMAINS: dict[str, tuple[str, str]] = {
    "energy":        ("Energy", "hydropower, buildings"),
    "environment":   ("Ecology & environment", "forests, water, hazards"),
    "life-sciences": ("Life sciences", "biochemistry, bioanalytics"),
    "manufacturing": ("Manufacturing", "precision industry"),
    "digital":       ("Cybersecurity & software", "digital sovereignty"),
}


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

def _funder_key(funding: str) -> str:
    return funding.lower().split()[0] if funding else ""


def render_stats(projects: list[Project], team: list[Collaborator]) -> str:
    active = sum(not p.completed for p in projects)
    funders = len({_funder_key(p.funding) for p in projects if p.funding})
    return f"""\
      <div><b>{active}</b><span>active research projects</span></div>
      <div><b>{funders}</b><span>funding bodies, from Horizon Europe to the Canton du Valais</span></div>
      <div><b>{len(team)}</b><span>researchers and engineers</span></div>
      <div><b>Sion</b><span>School of Engineering, Institute of Informatics</span></div>"""


def render_matrix(projects: list[Project]) -> str:
    head = ['<th scope="col"><span class="axis">Expertise ↓ · Domain →</span></th>']
    for dk, (name, sub) in DOMAINS.items():
        head.append(
            f'<th scope="col"><button class="hd" type="button" data-d="{dk}" data-label="{esc(name)}">'
            f'{esc(name)}<small>{esc(sub)}</small></button></th>'
        )
    rows = []
    for xk, (xname, xdesc) in EXPERTISE.items():
        cells = [
            f'<th scope="row"><button class="hd" type="button" data-x="{xk}" data-label="{esc(xname)}">'
            f'<b>{esc(xname)}</b><span>{esc(xdesc)}</span></button></th>'
        ]
        for dk, (dname, _) in DOMAINS.items():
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
        sector = p.sector or (DOMAINS[p.domains[0]][0] if p.domains else "")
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
        for label, value in (("Funding", p.funding), ("Partner", p.partners), ("Period", p.period)):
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
        detail = []
        if c.interests:
            detail.append(f'<p class="int">{esc(", ".join(t.strip().rstrip(".") for t in c.interests.split(",") if t.strip()))}</p>')
        bio = _render_bio(c.bio)
        if bio:
            detail.append(f'<div class="bio">{bio}</div>')
        links = []
        if c.website:
            links.append(f'<a href="{esc(c.website)}" target="_blank" rel="noopener">Website</a>')
        if c.portfolio:
            links.append(f'<a href="{esc(c.portfolio)}" target="_blank" rel="noopener">Publications</a>')
        if c.hevs:
            links.append(f'<a href="{esc(c.hevs)}" target="_blank" rel="noopener">HES-SO profile</a>')
        if links:
            detail.append(f'<p class="lnk">{" · ".join(links)}</p>')
        more = (
            f'\n        <details><summary>About</summary>{"".join(detail)}</details>' if detail else ""
        )
        out.append(f"""\
      <div class="person">
        {_avatar(c)}
        <h3>{name_html}</h3>
        <p>{esc(c.role)}</p>{more}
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
    alumni = [c for c in people if c.role.lower() == "alumni"]
    team = [c for c in people if c.role.lower() != "alumni"]

    if args.fetch_photos:
        fetch_hevs_photos(team)

    sections = {
        "stats": render_stats(projects, team),
        "matrix": render_matrix(projects),
        "projects": render_projects(projects),
        "collaborators": render_collaborators(team),
        "alumni": render_alumni(alumni),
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

    unplaced = [p.label for p in projects if not (p.domains and p.expertise)]
    print(f"[build] Wrote {len(projects)} project(s), {len(team)} team member(s) and "
          f"{len(alumni)} alumni into {index}")
    if unplaced:
        print(f"[build] Note: not on the strategy matrix (missing domain or expertise): {', '.join(unplaced)}")


if __name__ == "__main__":
    main()
