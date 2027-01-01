"""Génère les bandeaux SVG du profil GitHub d'Anas Benmoumen.

Aucune dépendance à un service extérieur : les SVG produits sont versionnés
dans le dépôt et servis par GitHub lui-même.

    python build_banners.py [dossier_de_sortie]
"""

import base64
import hashlib
import io
import json
import re
import os
import subprocess
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageFont

AVATAR_URL = ("https://avatars.githubusercontent.com/u/171033059"
              "?u=535f3d40910dbc4f2d6a5800ce430d8c448e1f77&v=4&s=460")

USER = "Anasbnm1"
W = 880

# Thème github-dark
BG = "#0d1117"
PANEL = "#010409"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#7d8590"
DIM = "#484f58"
# Échelle de rouges, du vide au plus dense
RED = ["#161b22", "#4c1014", "#8b1d24", "#cf2a33", "#f85149"]
ACCENT = "#f85149"

MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def text(x, y, s, size=13, fill=TEXT, weight="400", anchor="start", opacity=None):
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" '
            f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"{op}>'
            f'{esc(s)}</text>')


def frame(height, title, command):
    """Cadre commun : fond, bordure, barre de titre."""
    out = [
        f'<rect width="{W}" height="{height}" rx="12" fill="{BG}"/>',
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="11.5" '
        f'fill="none" stroke="{BORDER}"/>',
        f'<rect x="22" y="22" width="10" height="10" rx="2" fill="{ACCENT}"/>',
        text(42, 31, title, size=13, fill=TEXT, weight="700"),
        text(W - 22, 31, command, size=12, fill=DIM, anchor="end"),
    ]
    return out


def svg(height, body, width=W):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}" role="img">'
            + "".join(body) + "</svg>")


# Une grasse bien pleine, pour que les lettres tiennent en gros pixels.
# La première disponible gagne : poste Windows, puis runner Linux.
FONTS = [
    "C:/Windows/Fonts/seguibl.ttf",          # Segoe UI Black
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def pick_font():
    for path in FONTS:
        if os.path.exists(path):
            return path
    raise SystemExit("aucune police grasse trouvée parmi : "
                     + ", ".join(FONTS))


def pixel_block(lines, cols, font_path=None):
    """Rend plusieurs lignes en une grille d'intensités large de `cols`.

    Les lignes partagent la même échelle : la plus longue occupe toute la
    largeur, les autres gardent leur proportion réelle.
    """
    size = 64
    font = ImageFont.truetype(font_path or pick_font(), size)
    probe = ImageDraw.Draw(Image.new("L", (10, 10)))
    boxes = [probe.textbbox((0, 0), ln, font=font) for ln in lines]
    width = max(b[2] - b[0] for b in boxes)
    gap = int(size * 0.22)
    heights = [b[3] - b[1] for b in boxes]
    img = Image.new("L", (width + 4, sum(heights) + gap * (len(lines) - 1) + 4), 0)
    draw = ImageDraw.Draw(img)
    y = 2
    for ln, b, h in zip(lines, boxes, heights):
        draw.text((2 - b[0], y - b[1]), ln, fill=255, font=font)
        y += h + gap
    rows = max(1, round(cols * img.height / img.width))
    small = img.resize((cols, rows), Image.LANCZOS)
    px = small.load()
    return [[px[x, y] for x in range(cols)] for y in range(rows)]


def level(v):
    """Intensité 0-255 vers un indice de l'échelle de rouges."""
    if v < 40:
        return 0
    if v < 100:
        return 1
    if v < 160:
        return 2
    if v < 215:
        return 3
    return 4


# --------------------------------------------------------------------------
# 1. Hero : le nom construit en carrés rouges
# --------------------------------------------------------------------------
# Durée d'un cycle complet du hero, en secondes.
CYCLE = 10

# Pour chaque niveau de l'échelle : couleur au repos, couleur vive.
# Les carrés s'allument en vif, retombent au repos, scintillent à mi-course.
GLOW = [None,
        ("#4c1014", "#8b1d24"),
        ("#8b1d24", "#cf2a33"),
        ("#cf2a33", "#f85149"),
        ("#f85149", "#ff9a93")]


def hero_css():
    """Animation en boucle, écrite en CSS plutôt qu'en SMIL.

    GitHub sert les fichiers bruts avec `style-src 'unsafe-inline'`, donc une
    feuille de style interne au SVG est autorisée et s'anime même quand le SVG
    est affiché comme une simple image. Chaque carré porte son propre
    `animation-delay` : c'est ce décalage qui fait la vague.
    """
    rules = [
        f".q{{opacity:0;animation-duration:{CYCLE}s;animation-timing-function:"
        f"linear;animation-iteration-count:infinite}}",
        f".t{{animation:t {CYCLE}s linear infinite}}",
        "@keyframes t{0%,18%{opacity:0}23%{opacity:1}86%{opacity:1}"
        "90%,100%{opacity:0}}",
    ]
    for i in (1, 2, 3, 4):
        rest, hot = GLOW[i]
        rules.append(f".l{i}{{animation-name:k{i}}}")
        rules.append(
            f"@keyframes k{i}{{"
            f"0%,1%{{opacity:0;fill:{hot}}}"
            f"3%{{opacity:1;fill:{hot}}}"
            f"8%{{fill:{rest}}}"
            f"47%{{fill:{rest}}}"
            f"50%{{fill:{hot}}}"
            f"53%{{fill:{rest}}}"
            f"86%{{opacity:1;fill:{rest}}}"
            f"90%,100%{{opacity:0;fill:{rest}}}}}")
    return "<style>" + "".join(rules) + "</style>"


def build_avatar(box_h, disc=140, ring=3, scale=2):
    """Photo de profil ronde sur fond transparent, haute de `box_h`.

    Elle est produite en PNG à part, et non intégrée au SVG : GitHub sert les
    fichiers bruts avec l'en-tête `Content-Security-Policy: default-src 'none'`,
    qui bloque toute image imbriquée dans un SVG, data URI comprise. Calée à la
    même hauteur que le bandeau, elle s'aligne avec lui dans le README.
    """
    s = scale
    with urllib.request.urlopen(AVATAR_URL, timeout=30) as r:
        photo = Image.open(io.BytesIO(r.read())).convert("RGB")
    d = (disc - 2 * ring) * s
    photo = photo.resize((d, d), Image.LANCZOS)

    mask = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    photo.putalpha(mask.resize((d, d), Image.LANCZOS))

    canvas = Image.new("RGBA", (disc * s, box_h * s), (0, 0, 0, 0))
    top = (box_h * s - disc * s) // 2
    rim = Image.new("RGBA", (disc * s * 4, disc * s * 4), (0, 0, 0, 0))
    ImageDraw.Draw(rim).ellipse(
        (ring * s * 2, ring * s * 2, disc * s * 4 - ring * s * 2 - 1,
         disc * s * 4 - ring * s * 2 - 1),
        outline=(248, 81, 73, 230), width=ring * s * 4)
    canvas.alpha_composite(rim.resize((disc * s, disc * s), Image.LANCZOS),
                           (0, top))
    canvas.alpha_composite(photo, (ring * s, top + ring * s))
    return canvas.resize((disc, box_h), Image.LANCZOS)


HERO_W = 652   # photo (140) + hero (652) = 792, sous la largeur de la colonne README


def build_hero():
    pad = 26
    cell, gap = 7, 2
    step = cell + gap

    x0 = pad
    cols = (HERO_W - 2 * pad + gap) // step
    grid_w = cols * step - gap

    grid = pixel_block(["ANAS", "BENMOUMEN"], cols)
    rows = len(grid)
    top = 30
    block_h = rows * step - gap

    # Vague diagonale : le décalage de chaque carré dépend de sa position
    squares = []
    for ry, row in enumerate(grid):
        for rx, v in enumerate(row):
            lv = level(v)
            if lv == 0:
                continue
            t = (rx / cols) * 1.30 + (ry / max(1, rows)) * 0.30
            squares.append(
                f'<rect class="q l{lv}" style="animation-delay:{t:.2f}s" '
                f'x="{x0 + rx * step}" y="{top + ry * step}" '
                f'width="{cell}" height="{cell}" rx="1.5" fill="{RED[lv]}"/>')

    y = top + block_h + 26
    height = y + 56

    body = [
        hero_css(),
        f'<rect width="{HERO_W}" height="{height}" rx="12" fill="{BG}"/>',
        f'<rect x="0.5" y="0.5" width="{HERO_W - 1}" height="{height - 1}" '
        f'rx="11.5" fill="none" stroke="{BORDER}"/>',
    ]
    body += squares

    body.append(
        '<g class="t">'
        f'<line x1="{x0}" y1="{y - 4}" x2="{x0 + grid_w}" y2="{y - 4}" '
        f'stroke="{BORDER}"/>'
        + text(x0, y + 20, "Data Engineer  ·  AI specialisation",
               size=15, fill=TEXT, weight="700")
        + text(x0 + grid_w, y + 20, "Agadir, Morocco",
               size=13, fill=MUTED, anchor="end")
        + text(x0, y + 40, "Universiapolis — final year, AI & Big Data",
               size=12, fill=MUTED)
        + text(x0 + grid_w, y + 40, "Open to a 2027 graduation internship",
               size=12, fill=ACCENT, anchor="end")
        + '</g>')
    return svg(height, body, width=HERO_W), height


# --------------------------------------------------------------------------
# 2. Projets : les dépôts retenus
# --------------------------------------------------------------------------
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Les seuls dépôts affichés. Tout le reste est ignoré, public ou non.
# Pour en ajouter un, écrire son nom ici ; la casse est indifférente.
SHOWN = [
    "mercato",
    "flight-traffic-pipeline",
    "MARSA-VIGIE",
    "DocPlant-InnovX",
    "DocPlant-App-InnovX",
    "iDeliver",
    "EdubeProject",
]

# Descriptions affichées dans le bandeau. Elles passent avant celle que porte
# le dépôt sur GitHub : celle de DocPlant-InnovX y est en français, et le
# README est en anglais. Un dépôt absent d'ici garde sa description GitHub.
BLURBS = {
    "flight-traffic-pipeline": "live air traffic from OpenSky",
    "DocPlant-InnovX": "leaf photo in, plant health diagnosis out",
    "DocPlant-App-InnovX": "the DocPlant mobile app",
    "iDeliver": "delivery application",
    "EdubeProject": "online course platform",
}


def fetch_repos():
    """Les dépôts de SHOWN, privés compris, du plus récemment poussé au plus
    ancien. D'un dépôt privé ne sort que son nom : son contenu reste fermé."""
    raw = subprocess.run(
        ["gh", "repo", "list", USER, "--limit", "100", "--json",
         "name,isPrivate,primaryLanguage,pushedAt,description"],
        capture_output=True, text=True, check=True).stdout
    keep = {n.lower() for n in SHOWN}
    repos = [r for r in json.loads(raw) if r["name"].lower() in keep]
    missing = keep - {r["name"].lower() for r in repos}
    if missing:
        # Mieux vaut échouer que publier un bandeau amputé : un dépôt
        # manquant signale presque toujours un jeton sans accès aux privés.
        raise SystemExit(
            "dépôts de SHOWN introuvables : " + ", ".join(sorted(missing))
            + "\nSi l'un d'eux est privé, le jeton doit pouvoir le lire.")
    repos.sort(key=lambda r: r["pushedAt"], reverse=True)
    return repos


def padlock(x, y, fill):
    """Petit cadenas vectoriel, pour marquer un dépôt privé."""
    return (f'<path d="M{x + 1.5} {y + 3.5}a2.5 2.5 0 0 1 5 0v2" fill="none" '
            f'stroke="{fill}" stroke-width="1.4"/>'
            f'<rect x="{x}" y="{y + 5}" width="8" height="6" rx="1.4" fill="{fill}"/>')


def rows_css(first=0.25, step=0.13, dur=0.55):
    """Apparition en cascade des lignes de projets.

    Une seule passe, `forwards` : la liste se dessine de haut en bas puis
    reste en place. Contrairement au hero, qui est décoratif, c'est du
    contenu — le faire disparaître périodiquement nuirait à la lecture.
    Le décalage de départ laisse au nom du hero le temps de se construire.
    """
    return ("<style>"
            f".r{{opacity:0;animation:rise {dur}s ease-out forwards}}"
            "@keyframes rise{from{opacity:0}to{opacity:1}}"
            "</style>"), first, step


def build_projects():
    repos = fetch_repos()
    top = 60
    line_h = 26
    height = top + len(repos) * line_h + 50
    style, first, step = rows_css()
    body = frame(height, "projects", 'gh repo list')
    body.insert(0, style)

    col_lang, col_desc = 268, 372
    desc_max = int((W - 96 - col_desc) / 6.9)

    y = top
    for i, r in enumerate(repos):
        cy = y + 13
        name, priv = r["name"], r["isPrivate"]
        row = []
        if priv:
            row.append(padlock(24, cy - 9, DIM))
        else:
            row.append(f'<circle cx="28" cy="{cy - 4}" r="4" fill="{ACCENT}"/>')
        row.append(text(46, cy, name, size=12.5,
                        fill=MUTED if priv else TEXT, weight="700"))
        lang = (r["primaryLanguage"] or {}).get("name") or "—"
        row.append(text(col_lang, cy, lang, size=11.5, fill=DIM))

        desc = (BLURBS.get(name) or r["description"] or "").strip()
        desc = " ".join(desc.split())
        if len(desc) > desc_max:
            desc = desc[:desc_max - 1].rstrip(" ,.;:") + "…"
        row.append(text(col_desc, cy, desc, size=11.5, fill=DIM))

        ym = r["pushedAt"][:7]
        row.append(text(W - 22, cy,
                        f"{MONTHS[int(ym[5:7]) - 1]} {ym[:4]}",
                        size=11.5, fill=DIM, anchor="end"))

        body.append(f'<g class="r" style="animation-delay:'
                    f'{first + i * step:.2f}s">' + "".join(row) + "</g>")
        y += line_h

    pub = sum(1 for r in repos if not r["isPrivate"])
    priv = len(repos) - pub
    note = f"{pub} public repositor{'ies' if pub > 1 else 'y'}"
    if priv:
        note += (f", {priv} private — "
                 f"name{'s' if priv > 1 else ''} shown, code closed")
    y += 8
    body.append(
        f'<g class="r" style="animation-delay:'
        f'{first + len(repos) * step:.2f}s">'
        f'<line x1="22" y1="{y}" x2="{W - 22}" y2="{y}" stroke="{BORDER}"/>'
        + text(22, y + 22, note + ".", size=11.5, fill=MUTED) + "</g>")
    return svg(height, body), height


# --------------------------------------------------------------------------
# 3. Stack
# --------------------------------------------------------------------------
# Une stack tournée data. Chaque entrée est (slug Simple Icons, nom affiché
# en infobulle). Le slug None signale une vignette dessinée à la main, faute
# d'icône disponible.
GROUPS = [
    ("processing", [("python", "Python"), ("apachespark", "Apache Spark"),
                    ("pandas", "pandas"), ("numpy", "NumPy")]),
    ("pipelines", [("apachekafka", "Apache Kafka"),
                   ("apacheairflow", "Apache Airflow"), (None, "dbt")]),
    ("storage", [("postgresql", "PostgreSQL"), ("googlebigquery", "BigQuery"),
                 ("apacheparquet", "Apache Parquet"), ("mongodb", "MongoDB")]),
    ("platform", [("docker", "Docker"), ("googlecloud", "Google Cloud"),
                  ("githubactions", "GitHub Actions"), ("linux", "Linux"),
                  ("git", "Git")]),
    ("AI", [("pytorch", "PyTorch"), ("scikitlearn", "scikit-learn"),
            ("tensorflow", "TensorFlow")]),
    ("analysis", [("jupyter", "Jupyter"), ("grafana", "Grafana"),
                  ("plotly", "Plotly")]),
]

ICON_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "icons.json")


def lift(hex_colour, floor=0.34):
    """Éclaircit une couleur trop sombre pour le fond github-dark.

    Plusieurs logos sont quasi noirs — Kafka, pandas, NumPy — et
    disparaîtraient. La teinte est conservée, seule la clarté monte.
    """
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum >= floor:
        return hex_colour
    k = (floor - lum) / (1 - lum)
    r, g, b = (c + (1 - c) * k for c in (r, g, b))
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in (r, g, b))


# Icônes utilisées hors de la stack : boutons de contact. LinkedIn n'y est
# pas : Simple Icons a retiré sa marque, et la redessiner serait en faire
# une contrefaçon. Ce bouton porte un pictogramme générique.
EXTRA_ICONS = ["gmail", "github"]


def load_icons():
    """Les tracés Simple Icons, mis en cache dans tools/icons.json.

    Simple Icons est publié sous CC0. Les tracés sont recopiés ici pour que
    le SVG produit ne dépende d'aucun service : GitHub interdit à une image
    d'en charger une autre. Seules les icônes absentes du cache sont
    téléchargées, donc ajouter un outil ne refait pas tout le lot.
    """
    icons = {}
    if os.path.exists(ICON_CACHE):
        with io.open(ICON_CACHE, encoding="utf-8") as f:
            icons = json.load(f)

    wanted = [s for _, items in GROUPS for s, _ in items if s]
    wanted += EXTRA_ICONS
    missing = [s for s in dict.fromkeys(wanted) if s not in icons]
    if not missing:
        return icons

    for slug in missing:
        # Le CDN refuse l'agent par défaut d'urllib.
        req = urllib.request.Request(
            f"https://cdn.simpleicons.org/{slug}",
            headers={"User-Agent": "banner-builder"})
        with urllib.request.urlopen(req, timeout=30) as r:
            doc = r.read().decode("utf-8")
        paths = re.findall(r'<path d="([^"]+)"', doc)
        hexa = re.search(r'fill="(#[0-9A-Fa-f]{6})"', doc)
        icons[slug] = {"d": paths, "fill": hexa.group(1) if hexa else "#ffffff"}
        print(f"icône récupérée : {slug}")
    with io.open(ICON_CACHE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(icons, f, indent=1, sort_keys=True)
    return icons


def draw_icon(icons, slug, name, x, y, size=30):
    """Une icône de la grille 24×24 de Simple Icons, posée en (x, y)."""
    tip = f"<title>{esc(name)}</title>"
    if slug is None:
        # Pas d'icône Simple Icons pour dbt : un lettrage, pas une copie
        # de leur logo.
        return (f'<g>{tip}'
                f'<rect x="{x}" y="{y + 2}" width="{size}" height="{size - 4}" '
                f'rx="5" fill="none" stroke="#ff694a" stroke-width="1.6"/>'
                f'<text x="{x + size / 2}" y="{y + size / 2 + 4}" '
                f'font-family="{MONO}" font-size="11" font-weight="700" '
                f'fill="#ff694a" text-anchor="middle">dbt</text></g>')
    ic = icons[slug]
    s = size / 24
    body = "".join(f'<path d="{d}"/>' for d in ic["d"])
    return (f'<g transform="translate({x},{y}) scale({s:.4f})" '
            f'fill="{lift(ic["fill"])}">{tip}{body}</g>')


CHIP_H = 32          # hauteur d'une vignette
CHIP_R = 9           # arrondi
CHIP_ICON = 17       # côté de l'icône dans la vignette
CHIP_FS = 11.5       # corps du libellé
CHAR_W = 6.95        # largeur d'un caractère du monospace à ce corps


def chip(icons, slug, name, x, y):
    """Une vignette : l'icône, puis le nom."""
    pad = 11
    gap = 8
    w = round(pad + CHIP_ICON + gap + len(name) * CHAR_W + pad)
    ic = icons.get(slug) if slug else None
    tint = lift(ic["fill"]) if ic else "#ff694a"

    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{CHIP_H}" rx="{CHIP_R}" '
        f'fill="{PANEL}" stroke="{BORDER}"/>',
        # Un soupçon de la couleur de l'outil, pour que la vignette ne soit
        # pas un simple rectangle gris.
        f'<rect x="{x}" y="{y}" width="{w}" height="{CHIP_H}" rx="{CHIP_R}" '
        f'fill="{tint}" opacity="0.07"/>',
    ]
    iy = y + (CHIP_H - CHIP_ICON) / 2
    if ic:
        s = CHIP_ICON / 24
        paths = "".join(f'<path d="{d}"/>' for d in ic["d"])
        parts.append(f'<g transform="translate({x + pad},{iy:.1f}) '
                     f'scale({s:.4f})" fill="{tint}">{paths}</g>')
    else:
        # Faute d'icône Simple Icons, une pastille aux couleurs de l'outil
        # plutôt qu'une copie approximative de son logo.
        parts.append(
            f'<rect x="{x + pad}" y="{iy:.1f}" width="{CHIP_ICON}" '
            f'height="{CHIP_ICON}" rx="5" fill="{tint}"/>')
        parts.append(
            f'<circle cx="{x + pad + CHIP_ICON / 2}" cy="{iy + CHIP_ICON / 2:.1f}" '
            f'r="3.4" fill="{PANEL}"/>')
    parts.append(text(x + pad + CHIP_ICON + gap, y + CHIP_H / 2 + 4, name,
                      size=CHIP_FS, fill=TEXT))
    return f'<g><title>{esc(name)}</title>' + "".join(parts) + "</g>", w


def build_stack():
    icons = load_icons()
    top = 60
    row_h = 42
    left = 132
    height = top + len(GROUPS) * row_h + 20
    total = sum(len(v) for _, v in GROUPS)
    body = frame(height, "stack", f'ls ~/stack | wc -l   {total}')

    y = top
    for label, items in GROUPS:
        body.append(text(22, y + CHIP_H / 2 + 4, label, size=11.5, fill=DIM))
        x = left
        for slug, name in items:
            markup, w = chip(icons, slug, name, x, y)
            body.append(markup)
            x += w + 8
        y += row_h
    return svg(height, body), height


# --------------------------------------------------------------------------
# 4. Année de contributions
# --------------------------------------------------------------------------
def fetch_calendar():
    q = ('query{user(login:"%s"){contributionsCollection{contributionCalendar{'
         'totalContributions weeks{firstDay contributionDays{contributionCount '
         'weekday date}}}}}}' % USER)
    raw = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(raw)["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def build_year(cal):
    cell, gap = 11, 3
    step = cell + gap
    weeks = cal["weeks"]
    top = 78
    left = 52
    height = top + 7 * step + 62

    body = frame(height, "the year", f'{cal["totalContributions"]} contributions')

    counts = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    peak = max(counts) if counts else 1

    seen, last_wi = set(), -99
    for wi, w in enumerate(weeks):
        m = int(w["firstDay"][5:7])
        # Une étiquette par mois, et jamais deux collées.
        if m not in seen and wi - last_wi >= 3 and wi < len(weeks) - 2:
            seen.add(m)
            last_wi = wi
            body.append(text(left + wi * step, top - 8, MONTHS[m - 1],
                             size=10, fill=DIM))

    for di, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body.append(text(left - 10, top + di * step + cell - 1, lbl,
                         size=10, fill=DIM, anchor="end"))

    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            n = d["contributionCount"]
            if n == 0:
                lv = 0
            else:
                lv = min(4, 1 + int(3 * (n - 1) / max(1, peak - 1)))
            body.append(
                f'<rect x="{left + wi * step}" y="{top + d["weekday"] * step}" '
                f'width="{cell}" height="{cell}" rx="2" fill="{RED[lv]}"/>')

    y = top + 7 * step + 26
    body.append(text(22, y + 4, "mercato is under way — the grid fills up "
                                "week by week.", size=11.5, fill=MUTED))
    x = W - 22 - 5 * (cell + 3) - 62
    body.append(text(x - 8, y + 4, "less", size=10, fill=DIM, anchor="end"))
    for i, c in enumerate(RED):
        body.append(f'<rect x="{x + i * (cell + 3)}" y="{y - 5}" width="{cell}" '
                    f'height="{cell}" rx="2" fill="{c}"/>')
    body.append(text(x + 5 * (cell + 3) + 4, y + 4, "more", size=10, fill=DIM))
    return svg(height, body), height


TARGETS = ("hero", "projects", "stack", "year", "cards", "about", "contact")


def main():
    """    python build_banners.py [dossier] [cible ...]

    Sans cible, tout est reconstruit. La mise à jour planifiée ne demande
    que `year projects`, les deux seuls qui changent d'eux-mêmes.
    """
    args = sys.argv[1:]
    out = args[0] if args else "banners"
    want = [a for a in args[1:] if a in TARGETS] or list(TARGETS)
    unknown = [a for a in args[1:] if a not in TARGETS]
    if unknown:
        raise SystemExit(f"cible inconnue : {', '.join(unknown)} — "
                         f"attendu : {', '.join(TARGETS)}")
    os.makedirs(out, exist_ok=True)

    built = []
    hero_h = None
    if "hero" in want:
        hero, hero_h = build_hero()
        built.append(("hero.svg", hero, hero_h, HERO_W))
    if "projects" in want:
        built.append(("projects.svg", *build_projects(), W))
    if "stack" in want:
        built.append(("stack.svg", *build_stack(), W))
    if "year" in want:
        built.append(("year.svg", *build_year(fetch_calendar()), W))
    if "cards" in want:
        # Un décalage par carte : les trois fichiers se chargent ensemble,
        # c'est ce retard interne qui donne la cascade.
        for i, p in enumerate(FEATURED):
            built.append((p["file"], *build_card(p, base=0.10 + i * 0.16), W))
    if "about" in want:
        built.append(("about.svg", *build_about(), W))
    if "contact" in want:
        icons = load_icons()
        for i, (fname, slug, label, _) in enumerate(CONTACT):
            markup, h, w = build_button(icons, slug, label, base=0.1 + i * 0.09)
            built.append((fname, markup, h, w))

    for name, markup, h, w in built:
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(markup)
        print(f"{name:16} {w}x{h}  {len(markup) / 1024:.1f} Ko")

    # La photo, calée sur la hauteur exacte du hero pour s'aligner avec lui
    if hero_h is not None:
        avatar = build_avatar(hero_h)
        avatar.save(os.path.join(out, "avatar.png"), optimize=True)
        print(f"{'avatar.png':16} {avatar.width}x{avatar.height}  "
              f"{os.path.getsize(os.path.join(out, 'avatar.png')) / 1024:.1f} Ko")

    clean_readme_urls(out)


# --------------------------------------------------------------------------
# Cartes de projet, panneau « about » et boutons de contact.
#
# Ces trois blocs étaient du markdown brut sous les bandeaux, et ça se
# voyait. Sur GitHub, seule une image peut s'animer : ils deviennent donc
# des SVG. Chaque carte et chaque bouton est un fichier distinct, enveloppé
# dans un lien markdown — une image ne peut pas contenir de lien cliquable,
# mais elle peut en être un tout entière.
# --------------------------------------------------------------------------

def wrap(s, px, size):
    """Découpe un texte pour tenir dans `px`, en chasse fixe.

    Une police à chasse fixe rend la largeur prévisible : 0.604 em par
    caractère, mesuré sur la pile MONO. Pas besoin de mesurer la police
    réellement utilisée par le navigateur.
    """
    limit = max(8, int(px / (size * 0.604)))
    lines, cur = [], ""
    for word in s.split():
        nxt = (cur + " " + word).strip()
        if len(nxt) > limit and cur:
            lines.append(cur)
            cur = word
        else:
            cur = nxt
    if cur:
        lines.append(cur)
    return lines


RISE = ("<style>"
        ".e{opacity:0;animation:rise .55s cubic-bezier(.2,.7,.3,1) forwards}"
        "@keyframes rise{from{opacity:0;transform:translateY(8px)}"
        "to{opacity:1;transform:translateY(0)}}"
        ".rail{opacity:0;transform-box:fill-box;transform-origin:top;"
        "animation:grow .7s cubic-bezier(.2,.7,.3,1) forwards}"
        "@keyframes grow{from{opacity:0;transform:scaleY(0)}"
        "to{opacity:1;transform:scaleY(1)}}"
        "</style>")

FEATURED = [
    {
        "file": "card-mercato.svg",
        "repo": "mercato",
        "url": "https://github.com/Anasbnm1/mercato",
        "tech": ["Python", "Kafka", "dbt", "Airflow", "BigQuery"],
        "desc": "An end-to-end data platform. Orders from a PostgreSQL shop are "
                "captured as change data, pushed into Kafka, landed as Parquet, "
                "modelled bronze / silver / gold with dbt and served from BigQuery. "
                "The repository publishes a service contract: freshness under 30 "
                "minutes, completeness above 99.5 %, both checked by dbt tests.",
    },
    {
        "file": "card-flight.svg",
        "repo": "flight-traffic-pipeline",
        "url": "https://github.com/Anasbnm1/flight-traffic-pipeline",
        "tech": ["Kafka", "Spark", "dbt", "Grafana"],
        "desc": "A real-time pipeline over OpenSky data: aircraft positions "
                "ingested, processed in streaming, modelled with dbt, orchestrated "
                "by Airflow and surfaced in Grafana and a Next.js front end.",
    },
    {
        "file": "card-docplant.svg",
        "repo": "DocPlant-InnovX",
        "url": "https://github.com/Anasbnm1/DocPlant-InnovX",
        "tech": ["TypeScript", "Computer vision"],
        "desc": "Diagnosing a plant's health from a photograph of a leaf, to catch "
                "spots and yellowing before a farmer would. First prize at the "
                "DAD-21 x HOSMONY 2026 hackathon.",
    },
]


def build_card(p, base=0.0):
    """Une carte de projet : filet, nom, technologies, description."""
    tx = 34
    lines = wrap(p["desc"], W - tx - 30, 12.5)
    height = 66 + len(lines) * 19 + 8
    body = [
        RISE,
        f'<rect width="{W}" height="{height}" rx="12" fill="{BG}"/>',
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="11.5" '
        f'fill="none" stroke="{BORDER}"/>',
        # Le filet rouge se déplie du haut vers le bas, puis le reste suit.
        f'<rect class="rail" x="16" y="16" width="3" height="{height - 32}" '
        f'rx="1.5" fill="{ACCENT}" style="animation-delay:{base:.2f}s"/>',
        f'<g class="e" style="animation-delay:{base + 0.08:.2f}s">'
        + text(tx, 41, p["repo"], size=15.5, fill=TEXT, weight="700") + "</g>",
        f'<g class="e" style="animation-delay:{base + 0.34:.2f}s">'
        + text(W - 24, 41, "open \u2192", size=11, fill=DIM, anchor="end") + "</g>",
    ]

    cx = tx + len(p["repo"]) * 15.5 * 0.604 + 14
    for i, tech in enumerate(p["tech"]):
        w = len(tech) * 6.34 + 16
        body.append(
            f'<g class="e" style="animation-delay:{base + 0.14 + i * 0.05:.2f}s">'
            f'<rect x="{cx:.1f}" y="28" width="{w:.1f}" height="19" rx="6" '
            f'fill="{PANEL}" stroke="{BORDER}"/>'
            + text(cx + 8, 41.5, tech, size=10.5, fill=MUTED) + "</g>")
        cx += w + 6

    y = 66
    for i, line in enumerate(lines):
        body.append(
            f'<g class="e" style="animation-delay:{base + 0.2 + i * 0.07:.2f}s">'
            + text(tx, y, line, size=12.5, fill=MUTED) + "</g>")
        y += 19
    return svg(height, body), height


ABOUT = [
    "I build the plumbing that carries data from where it is produced to where "
    "someone can act on it: ingestion, modelling, orchestration, and the tests "
    "that say whether any of it can be trusted.",
    "What keeps me here is not the machinery. It is the moment a team stops "
    "waiting on someone else for a number and goes and gets it. Three "
    "internships took me there by degrees: full-stack in Paris, data and "
    "backend in Rabat, then data, AI and automation in Agadir.",
    "Final year at Universiapolis, Agadir, majoring in AI & Big Data. Open to a "
    "graduation internship from March 2027, in Morocco or abroad.",
]


def build_about():
    pad, size, lh, gap = 24, 13, 21, 14
    blocks = [wrap(p, W - 2 * pad - 4, size) for p in ABOUT]

    placed, y = [], 66
    for bi, block in enumerate(blocks):
        for line in block:
            placed.append((y, line, TEXT if bi == len(blocks) - 1 else MUTED))
            y += lh
        y += gap
    height = y - gap - lh + 26

    body = frame(height, "about", "whoami")
    body.insert(0, RISE)
    for i, (ly, line, fill) in enumerate(placed):
        body.append(f'<g class="e" style="animation-delay:{0.12 + i * 0.06:.2f}s">'
                    + text(pad, ly, line, size=size, fill=fill) + "</g>")
    return svg(height, body), height


# Un « ouvrir ailleurs » neutre, pour les marques sans icône libre.
OUTBOUND = ["M14 3h7v7h-2V6.41l-9.29 9.3-1.42-1.42 9.3-9.29H14V3z",
            "M19 19H5V5h5V3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 "
            "2-2v-5h-2v5z"]

CONTACT = [
    ("btn-linkedin.svg", None, "LinkedIn",
     "https://www.linkedin.com/in/anas-benmoumen-3965602aa/"),
    ("btn-email.svg", "gmail", "Email", "mailto:anas.benmoumen@gmail.com"),
    ("btn-github.svg", "github", "GitHub", "https://github.com/Anasbnm1"),
]


def build_button(icons, slug, label, base=0.0):
    """Un bouton de contact : icône de marque, libellé, fond teinté."""
    h, ic, fs, pad, gap = 44, 18, 12.5, 16, 10
    w = round(pad * 2 + ic + gap + len(label) * fs * 0.604)
    if slug is None:
        tint, glyph = "#4a9eff", OUTBOUND   # le bleu de LinkedIn, éclairci
    else:
        tint, glyph = lift(icons[slug]["fill"]), icons[slug]["d"]
    iy = (h - ic) / 2
    scale = ic / 24
    paths = "".join(f'<path d="{d}"/>' for d in glyph)
    body = [
        RISE,
        f'<g class="e" style="animation-delay:{base:.2f}s">',
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" '
        f'fill="{PANEL}" stroke="{BORDER}"/>',
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" '
        f'fill="{tint}" opacity="0.09"/>',
        f'<g transform="translate({pad},{iy:.1f}) scale({scale:.4f})" '
        f'fill="{tint}">{paths}</g>',
        text(pad + ic + gap, h / 2 + 4.5, label, size=fs, fill=TEXT, weight="600"),
        "</g>",
    ]
    return svg(h, body, width=w), h, w


def clean_readme_urls(out, readme="README.md"):
    """Retire les `?v=...` que le README aurait pu garder.

    Tamponner les URL ne sert à rien pour un fichier du dépôt : GitHub
    redirige `/raw/...?v=x` vers raw.githubusercontent.com en supprimant la
    requête, si bien que le navigateur retombe sur l'URL nue. Ce n'est pas
    gênant, le contenu brut n'étant mis en cache que cinq minutes
    (`Cache-Control: max-age=300`) : une modification apparaît d'elle-même.
    La ruse reste nécessaire pour une image servie par un tiers, que le
    proxy de GitHub garde bien plus longtemps.
    """
    if not os.path.exists(readme):
        return
    with io.open(readme, encoding="utf-8") as f:
        src = f.read()
    out_src = re.sub(r'(src="%s/[\w.-]+)\?v=[0-9a-f]+"' % re.escape(out),
                     r'\1"', src)
    if out_src != src:
        print(f"{readme} : URL nettoyées")
        with io.open(readme, "w", encoding="utf-8", newline="\n") as f:
            f.write(out_src)


if __name__ == "__main__":
    main()
