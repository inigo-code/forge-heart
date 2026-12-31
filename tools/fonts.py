"""Makes the app's fonts from Archivo (OFL) and Phosphor (MIT). Usage: uv run --with fonttools python tools/fonts.py <folder with the downloads>
Archivo comes as one variable font; Android needs a file per cut. Phosphor is cut down to the icons the app uses, all in one file."""
import re, sys
from pathlib import Path
from fontTools import subset
from fontTools.merge import Merger
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

SRC, OUT = Path(sys.argv[1]), Path(__file__).resolve().parent.parent / "app" / "assets" / "fonts"
CUTS = {"Archivo-Text": (430, 100), "Archivo-Medium": (560, 100), "Archivo-Semi": (640, 100), "Archivo-Head": (650, 107), "Archivo-Title": (670, 112)}
REGULAR = """arrow-left arrow-right x check caret-down caret-right caret-up caret-left hammer images cube desktop-tower queue swatches clipboard-text
arrows-out-simple arrow-u-up-left arrow-u-up-right asterisk minus plus paint-brush eraser selection-inverse image magnifying-glass sliders-horizontal
arrow-counter-clockwise frame-corners share-network trash copy qr-code backspace lock lock-open download-simple camera pencil-simple warning-circle info
dice-five gear-six power moon sun device-mobile pause stop skip-forward eye eye-slash plug wifi-slash arrows-clockwise arrows-left-right heart star
folder-simple text-aa globe-simple clock check-circle cloud-slash stack palette mask-happy drop hand-pointing hourglass-medium sparkle link-simple
dots-three-vertical funnel-simple sort-ascending keyboard cursor-text file-image tag note-pencil arrows-out hand upload-simple list-bullets image-square
squares-four grid-nine""".split()
FILL = "hammer images cube desktop-tower lock stop paint-brush eraser check-circle warning-circle star heart".split()

def cut(name, wght, wdth):
    f = instancer.instantiateVariableFont(TTFont(SRC / "archivo.ttf"), {"wght": wght, "wdth": wdth})
    o = subset.Options(); o.layout_features = ["*"]; o.name_IDs = ["*"]; o.notdef_outline = True
    s = subset.Subsetter(o); s.populate(unicodes=[*range(0x20, 0x250), *range(0x2010, 0x2040), 0x20AC, 0x2122, 0x2190, 0x2192, 0x2212, 0x00D7, 0x2264, 0x2265]); s.subset(f)
    for r in f["name"].names:
        if r.nameID in (1, 4, 6, 16): r.string = name
        elif r.nameID in (2, 17): r.string = "Regular"
    f.save(OUT / f"{name}.ttf"); print(name, (OUT / f"{name}.ttf").stat().st_size // 1024, "KB")

def codes(style):
    return {m[1]: int(m[2], 16) for m in re.finditer(r"\.ph-([a-z0-9-]+):before\s*\{\s*content:\s*\"\\([0-9a-f]+)\"", (SRC / f"{style}.css").read_text())}

def icons():
    glyphs, parts = {}, []
    for style, names, base in (("regular", REGULAR, 0xE000), ("fill", FILL, 0xE200)):
        have = codes(style); f = TTFont(SRC / f"{style}.ttf")
        for n in names:
            if n not in have: raise SystemExit(f"no icon called {n}")
        o = subset.Options(); o.layout_features = []; o.notdef_outline = True; o.glyph_names = False
        s = subset.Subsetter(o); s.populate(unicodes=[have[n] for n in names]); s.subset(f)
        old = f.getBestCmap()
        for t in f["cmap"].tables: t.cmap = {base + i: old[have[n]] for i, n in enumerate(names) if have[n] in old}
        for i, n in enumerate(names): glyphs.setdefault(n, [0, 0])[style == "fill"] = base + i
        p = SRC / f"part-{style}.ttf"; f.save(p); parts.append(str(p))
    f = Merger().merge(parts)
    for r in f["name"].names:
        if r.nameID in (1, 4, 6, 16): r.string = "ForgeIcons"
    f.save(OUT / "ForgeIcons.ttf"); print("ForgeIcons", (OUT / "ForgeIcons.ttf").stat().st_size // 1024, "KB", len(f.getBestCmap()))
    ts = "// Made by tools/fonts.py from Phosphor; don't edit. Each icon: its line glyph, and its filled one (0 when it has none).\nexport const GLYPHS = {\n"
    ts += "".join(f"  '{n}': [0x{a:X}, 0x{b:X}],\n" for n, (a, b) in sorted(glyphs.items())) + "} as const satisfies Record<string, readonly [number, number]>;\n"
    (OUT.parents[1] / "src" / "ui").mkdir(parents=True, exist_ok=True)
    (OUT.parents[1] / "src" / "ui" / "glyphs.ts").write_text(ts, encoding="utf-8")

# The letters are only cut again when Archivo itself was put in the folder; the icons always are.
if (SRC / "archivo.ttf").exists():
    for n, (w, d) in CUTS.items(): cut(n, w, d)
icons()
