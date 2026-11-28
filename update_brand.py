"""Take radmap.tech's colours and artwork from RadMap's brand.

    python update_brand.py [REF]     (default: master; or a tag, or a commit's full hash)

The brand's master is the private RadMap/brand repository on GitHub.  This fetches REF's
commit with the Git login of whoever runs it, and writes:

- tokens.css: the brand's colours, light and dark, and the tracks' opacity, as the
  custom properties style.css uses.  index.html loads it before style.css, which holds
  everything else and writes no brand colour itself.
- logo.png, logo-light.png, logo-dark.png and radiationtracks.png, the brand's artwork.
- index.html's theme-color, the brand's coral per theme, and the ?v= on its link to
  tokens.css, the brand commit, so browsers fetch a new tokens.css.
- brand-source.txt, the brand commit all this came from.

Then it fails if style.css, index.html or index.js writes a brand colour by hand, or if
a font they name or load differs from the brand's (fonts stay written where they are
used: their fallbacks and Google Fonts' URL are the site's).  Rerunning it with the
commit brand-source.txt names changes nothing; review what changed with git diff, and
commit it.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SITE = Path(__file__).resolve().parent
BRAND_URL = "https://github.com/RadMap/brand.git"
ARTWORK = ("logo.png", "logo-light.png", "logo-dark.png", "radiationtracks.png")
HAND_WRITTEN = ("style.css", "index.html", "index.js")
GENERIC = {"#FFFFFF", "#000000"}       # too common to mean the brand


def fetch(ref):
    """(commit, {name: bytes}) of tokens.json and the artwork at ref."""
    with tempfile.TemporaryDirectory() as tmp:
        git = lambda *a: subprocess.run(["git", "-C", tmp, *a], capture_output=True,
                                        check=True).stdout
        git("init", "--quiet", "--bare")
        try:
            git("fetch", "--quiet", "--depth", "1", BRAND_URL, ref)
        except subprocess.CalledProcessError as e:
            sys.exit(f"Could not fetch {ref} from {BRAND_URL}: "
                     f"{e.stderr.decode(errors='replace').strip()}")
        commit = git("rev-parse", "FETCH_HEAD").decode().strip()
        files = {n: git("show", f"FETCH_HEAD:{p}")
                 for n, p in [("tokens.json", "tokens.json")]
                 + [(a, f"artwork/{a}") for a in ARTWORK]}
    return commit, files


def tokens_css(tokens, commit):
    def block(selector, theme, indent=""):
        props = [f"--{k}: {v};" for k, v in tokens["colours"][theme].items()]
        tracks = tokens["tracks"][theme]
        props += [f"--tracks-opacity: {tracks['opacity']};",
                  f"--tracks-filter: {'invert(1)' if tracks['invert'] else 'none'};"]
        inner = "".join(f"{indent}  {p}\n" for p in props)
        return f"{indent}{selector} {{\n{inner}{indent}}}\n"

    return (f"/* The brand's colours, from RadMap/brand at commit {commit[:12]}.\n"
            "   Written by update_brand.py: do not edit; change the brand and run it. */\n"
            + block(":root", "light")
            + "\n@media (prefers-color-scheme: dark) {\n"
            + block(':root:not([data-theme="light"])', "dark", "  ")
            + "}\n\n"
            + block(':root[data-theme="dark"]', "dark"))


def write(name, data):
    # Bytes, so Windows does not turn the text's line ends into CRLF.
    (SITE / name).write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def update_index(tokens, commit):
    path = SITE / "index.html"
    text = path.read_text(encoding="utf-8")
    for theme in ("light", "dark"):
        text, n = re.subn(r'(<meta name="theme-color" content=")[^"]*'
                          r'(" media="\(prefers-color-scheme: ' + theme + r'\)">)',
                          lambda m: m.group(1) + tokens["colours"][theme]["coral"] + m.group(2),
                          text)
        if n != 1:
            sys.exit(f"index.html: found {n} theme-color tags for {theme}, expected one")
    text, n = re.subn(r'href="\./tokens\.css(\?v=[^"]*)?"', f'href="./tokens.css?v={commit[:12]}"',
                      text)
    if n != 1:
        sys.exit("index.html: no link to ./tokens.css; add one before style.css's")
    write("index.html", text)


def check(tokens):
    problems = []
    colours = {v.upper(): f"{theme} {k}" for theme in ("light", "dark")
               for k, v in tokens["colours"][theme].items() if v.startswith("#")}
    colours[tokens["colours"]["logo-coral"].upper()] = "logo-coral"
    rgba = {re.sub(r"\s+", "", v).lower(): f"{theme} {k}" for theme in ("light", "dark")
            for k, v in tokens["colours"][theme].items() if not v.startswith("#")}
    for name in HAND_WRITTEN:
        text = (SITE / name).read_text(encoding="utf-8")
        if name == "index.html":     # the theme-color tags are this script's
            text = re.sub(r'<meta name="theme-color"[^>]*>', "", text)
        for h in re.findall(r"#[0-9A-Fa-f]{6}\b", text):
            if h.upper() in colours and h.upper() not in GENERIC:
                problems.append(f"{name}: {h} is the brand's {colours[h.upper()]}; use "
                                "its custom property from tokens.css")
        for m in re.findall(r"rgba?\([^)]*\)", text):
            token = rgba.get(re.sub(r"\s+", "", m).lower())
            if token:
                problems.append(f"{name}: {m} is the brand's {token}; use its custom "
                                "property from tokens.css")

    css = (SITE / "style.css").read_text(encoding="utf-8")
    for role, prop in (("body", "font-body"), ("heading", "font-head"), ("mono", "font-mono")):
        family = tokens["fonts"][role]["family"]
        m = re.search(rf"--{prop}:\s*([^;]+);", css)
        first = m and m.group(1).split(",")[0].strip().strip('"')
        if first != family:
            problems.append(f"style.css: --{prop} starts with {first}, the brand's {role} "
                            f"face is {family}")
    html = (SITE / "index.html").read_text(encoding="utf-8")
    loaded = {f.replace("+", " "): sorted(int(w) for w in ws.split(";"))
              for f, ws in re.findall(r"family=([\w+]+):wght@([\d;]+)", html)}
    for role, font in tokens["fonts"].items():
        if loaded.get(font["family"]) != sorted(font["weights"]):
            problems.append(f"index.html: loads {font['family']} in weights "
                            f"{loaded.get(font['family'])}, the brand's are {font['weights']}")
    return problems


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else "master"
    commit, files = fetch(ref)
    tokens = json.loads(files["tokens.json"])
    write("tokens.css", tokens_css(tokens, commit))
    for name in ARTWORK:
        write(name, files[name])
    update_index(tokens, commit)
    write("brand-source.txt", f"RadMap/brand ({BRAND_URL}) at commit {commit}, "
                              "taken by update_brand.py.\n")
    print(f"tokens.css, the artwork and index.html written from brand commit {commit[:12]} ({ref}).")
    problems = check(tokens)
    if problems:
        print("The site writes the brand by hand where it should not:")
        for p in problems:
            print(f"  {p}")
        sys.exit(1)
    print("No brand colour is written by hand, and the fonts are the brand's.")


if __name__ == "__main__":
    main()
