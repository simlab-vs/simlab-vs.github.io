# SIMLab Website

The website at [simlab-vs.github.io](https://simlab-vs.github.io) showcases SIMLab's
research projects and team. It is built from plain Markdown files — no web skills needed
to keep it up to date.

## What you can do

- **Add or update a project** — edit a file in `data/projects/`
- **Add or update a team member** — edit a file in `data/team/`
- **Change the site layout or style** — edit `index.html` and `build.py`

All content lives in the `data/` directory as simple text files. If you can write an
email, you can edit this website.

## How it works

```
data/projects/*.md  ─┐
data/team/*.md      ─┤──► build.py ──► index.html ──► GitHub Pages
index.html          ─┘
```

`build.py` parses the Markdown files and injects the generated HTML into `index.html`.
GitHub Pages then serves `index.html` directly from the `main` branch.

---

## Editing content

### Projects — `data/projects/`

Each file in `data/projects/` describes one project. Create a new `.md` file or edit an
existing one. The format is a `## Title` heading, optional `key: value` fields, and a
free-form description:

```markdown
## ACRONYM – Short Subtitle
short:     Label          # optional: label on the strategy matrix (default: ACRONYM)
funding:   Innosuisse     # e.g. Horizon Europe | SNSF | Innosuisse | HES-SO | Canton du Valais
period:    2024–2027
partners:  Company SA
website:   https://example.com
github:    https://github.com/simlab-vs/my-project
status:    ongoing        # ongoing | completed (completed projects are listed last)
domain:    energy         # one or more, comma-separated (see below)
expertise: hybrid-ml, uq  # one or more, comma-separated (see below)
sector:    Hydropower     # optional: label shown next to the project (default: domain name)

One or more sentences describing the project. Wrap long lines freely —
the script joins them into a single paragraph.
```

Only the `## Title` is required. A title of the form `ACRONYM – Subtitle` is shown
as a bold acronym followed by the subtitle.

**The strategy matrix.** The site shows a matrix of our expertise (rows) against
application domains (columns). Each project appears in every cell where one of its
`expertise` values meets one of its `domain` values. Allowed values:

| `domain`        | Column                   |
|-----------------|--------------------------|
| `energy`        | Energy                   |
| `environment`   | Ecology & environment    |
| `life-sciences` | Life sciences            |
| `manufacturing` | Manufacturing            |
| `digital`       | Cybersecurity & software |

| `expertise`       | Row                        |
|-------------------|----------------------------|
| `hybrid-ml`       | Hybrid & scientific ML     |
| `uq`              | Uncertainty quantification |
| `xai`             | Explainable AI             |
| `computer-vision` | Computer vision            |
| `llm`             | Language models & agents   |

A misspelled value stops the build with a message listing the allowed values. To add
or rename a row or column, edit `EXPERTISE` or `DOMAINS` at the top of `build.py`.

The key figures at the top of the page (active projects, funding bodies, team size)
are computed from these files too.

---

### Team members — `data/team/`

Each file in `data/team/` describes one person. Name files with a numeric prefix to
control the display order (e.g. `01-jane-doe.md`):

```markdown
## Full Name
role:        Director
title:       Prof. Dr.
affiliation: HES-SO
website:     https://example.com
email:       name@example.com   # used for Gravatar avatar, not shown publicly
hevs:        https://www.hevs.ch/en/collaborateurs/doe-123456   # HES-SO staff page
interests:   Machine Learning, Control Systems

One or two sentences of bio.
```

**Photo.** The first of these that exists is used:

1. `picture:` — a path (e.g. `assets/team/jane.jpg`) or URL.
2. `assets/team/<first-last>.jpg` (or `.png`/`.webp`), e.g. `assets/team/jane-doe.jpg`.
3. The [Gravatar](https://gravatar.com) of `email:`.
4. The person's initials.

**Portraits from hevs.ch.** Add the address of your staff page on
[hevs.ch](https://www.hevs.ch) as `hevs:` (it looks like
`https://www.hevs.ch/en/collaborateurs/<name>-<number>`). When your pull request is built, CI downloads the portrait from that page
into `assets/team/<first-last>.jpg` and commits it, but only if you have no photo yet.
To replace it, delete the file or set `picture:`. Locally: `uv run build.py --fetch-photos`.
The `hevs:` page is also linked as "HES-SO profile" under "About".

The name links to `website` (or `portfolio` if there is no website). Interests, bio
and links are shown when a visitor opens "About" under the person's photo.

**Alumni** — set `role: Alumni` to move someone out of the Team grid and into the
simple "Alumni" line below it (just their name, linked to `website` if set).

---

## Publishing your changes

You don't need to build anything locally. Just edit the files, open a pull request, and
CI will rebuild `index.html` automatically.

**Step-by-step:**

1. Edit or create files under `data/`.
2. Commit and push your branch.
3. Open a pull request — CI rebuilds `index.html` and commits it to your branch.
4. Check the preview of your branch (see below), then merge.

```bash
# Example: add yourself to the team
git checkout -b add-jane-doe
# … edit data/team/08-jane-doe.md …
git add data/team/08-jane-doe.md
git commit -m "feat(team): add Jane Doe"
git push origin add-jane-doe
# then open a pull request on GitHub
```

---

## Previewing a branch

Every push to a branch other than `main` is built and published to a separate preview
site, without touching the live site:

    https://simlab-vs.ch/simlab-preview/<branch-name>/

Previews carry a yellow "Preview of branch …" banner and are hidden from search
engines. The workflow is `.github/workflows/preview.yml`; the link is also shown in
the summary of each workflow run under the repository's Actions tab.

**One-time setup** (repository admins):

1. Create the repository `simlab-vs/simlab-preview` (public, initialised with a README)
   and enable GitHub Pages on it: *Settings → Pages → Deploy from a branch → `main` / root*.
2. Create a key pair: `ssh-keygen -t ed25519 -N "" -f preview_key -C "simlab preview"`.
3. In `simlab-vs/simlab-preview`: *Settings → Deploy keys → Add deploy key*, paste
   `preview_key.pub` and tick **Allow write access**.
4. In this repository: *Settings → Secrets and variables → Actions → New repository
   secret*, name `PREVIEW_DEPLOY_KEY`, value: the contents of `preview_key`.
   Then delete both key files from your computer.

Until the secret exists, the workflow builds the site and skips publishing.

---

## Rebuilding locally (optional)

Requires [uv](https://docs.astral.sh/uv/). No other dependencies.

```bash
# First time: create the virtual environment
uv sync

# Rebuild index.html in-place
uv run build.py

# Preview without touching index.html
uv run build.py --check
```

---

## Adding a new section to the site

1. Create a `data/mysection/` directory with `.md` files using the same format.
2. Add `<!-- BEGIN:mysection -->` / `<!-- END:mysection -->` markers in `index.html`,
   inside the section's static wrapper (heading, container).
3. Add CSS for the new section directly in `index.html`.
4. Add a `parse_mysection` / `render_mysection` pair in `build.py` following the
   existing pattern, and add `"mysection": render_mysection(...)` to `sections` in
   `main()`.
