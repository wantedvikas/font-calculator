# Self-check: shape test lines with HarfBuzz (Chrome, Edge, Firefox, Android) and CoreText
# (Safari, TextEdit, Pages, Notes) and compare what is drawn with the right answer.
# Run: .venv/bin/python test.py        (NO_TABLE=1 skips the − × table cases)
import os, random, shutil, subprocess
import uharfbuzz as hb
from fontTools.ttLib import TTFont

PATH = "Hisaab.ttf"
tt = TTFont(PATH)
order = tt.getGlyphOrder()
cmap = {v: chr(k) for k, v in tt.getBestCmap().items()}


def char(name):
    if name == "infinity":
        return "∞"
    if name == "zneg":
        return "−"
    if name.startswith("m") and ".r" in name and ".i" not in name:
        return name[-1]  # multiplication slot m{k}.r{d}
    if name.startswith("out"):
        return next(c for c in name if c.isdigit())
    if name in ("zblank", "zsub") or name.startswith("z") and name[1:2].isdigit():
        return ""  # empty answer slot
    return cmap.get(name.split(".")[0], "?")


face = hb.Face(open(PATH, "rb").read())
font = hb.Font(face)


def shown(text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    # glyph 0 (.notdef, e.g. a newline) is shown as the source character
    return "".join(char(order[g.codepoint]) if g.codepoint else text[g.cluster] for g in buf.glyph_infos)


ans = lambda n: ("−" if n < 0 else "") + str(abs(n))
cases = []
# adder: every pair 0-99, random big numbers of every length up to 12 digits, carry chains
for a in range(100):
    for b in range(100):
        cases.append((f"{a}+{b}=", f"{a}+{b}={a + b}"))
rnd = random.Random(1)
for _ in range(20000):
    a = rnd.randrange(10 ** rnd.randint(1, 12))
    b = rnd.randrange(10 ** rnd.randint(1, 12))
    cases.append((f"{a}+{b}=", f"{a}+{b}={a + b}"))
for _ in range(20000):
    a = rnd.randrange(10 ** rnd.randint(1, 12))
    b = rnd.randrange(10 ** rnd.randint(1, 12))
    sym = rnd.choice("-−")
    cases.append((f"{a}{sym}{b}=", f"{a}{sym}{b}={ans(a - b)}"))
for a in range(100):
    for b in range(100):
        for sym in "-−":
            cases.append((f"{a}{sym}{b}=", f"{a}{sym}{b}={ans(a - b)}"))
for t in ["100000000000-1=", "1-999999999999=", "999999999999-999999999999=", "100-999=", "500-500=", "1000-1=", "10-100="]:
    a, b = map(int, t[:-1].split("-"))
    cases.append((t, f"{t}{ans(a - b)}"))
for _ in range(20000):
    a = rnd.randrange(10 ** rnd.randint(1, 12))
    b = rnd.randrange(10 ** rnd.randint(1, 12))
    sym = rnd.choice("×x*")
    cases.append((f"{a}{sym}{b}=", f"{a}{sym}{b}={a * b}"))
for a in range(100):
    for b in range(100):
        for sym in "×x*":
            cases.append((f"{a}{sym}{b}=", f"{a}{sym}{b}={a * b}"))
for t in ["999999999999×999999999999=", "0×123456789012=", "123456789012×0=", "100×100=", "111111111111×111111111111="]:
    a, b = map(int, t[:-1].split("×"))
    cases.append((t, f"{t}{a * b}"))
for t in ["999999999999+1=", "1+999999999999=", "999999999999+999999999999=", "1250+1=", "500000+500000="]:
    a, b = map(int, t[:-1].split("+"))
    cases.append((t, f"{t}{a + b}"))
if not os.environ.get("NO_TABLE"):
    from decimal import Decimal, ROUND_HALF_UP
    for sym in "÷/":
        for a in range(100):
            for b in range(100):
                r = "∞" if b == 0 else format((Decimal(a) / b).quantize(Decimal("0.01"), ROUND_HALF_UP).normalize(), "f")
                cases.append((f"{a}{sym}{b}=", f"{a}{sym}{b}={r}"))
edge = {
    "chai 15+20=": "chai 15+20=35",
    "bill 120+45+": "bill 120+45+",
    "05+3=": "05+3=8",
    "1234567890123+1=": "1234567890123+1=",  # 13 digits: too long, leave alone
    "1+1234567890123=": "1+1234567890123=",
    "1.5+2=": "1.5+2=",      # decimal: leave alone
    "3*5+2=": "3*5+2=",      # two operators: leave alone
    "1-2-3=": "1-2-3=",
    "1234567890123-1=": "1234567890123-1=",
    "1234567890123×2=": "1234567890123×2=",
    "2×3×4=": "2×3×4=",
    "2025-12-25": "2025-12-25",
    "8÷2+1=": "8÷2+1=",
    "7÷0=": "7÷0=∞",
    "25 + 17 =": "25 + 17 =",  # spaces: not supported
    "2+2=\n10+90=": "2+2=4\n10+90=100",
    "a=b": "a=b",
}
cases += edge.items()


def report(engine, got):
    fails = [(t, g) for (t, want), g in zip(cases, got) if g != want]
    print(engine, "checked", len(cases), "cases, fails:", len(fails))
    for f in fails[:10]:
        print("  ", repr(f))
    return not fails


ok = report("HarfBuzz (Chrome):", [shown(t) for t, _ in cases])
lines = [t for t, _ in cases]
assert not any("\n" in t for t in lines[:-2])
# CoreText takes one line per case; the two-line case is checked line by line
flat = [t for t in lines if "\n" not in t] + "2+2=\n10+90=".split("\n")
if shutil.which("swift"):  # CoreText exists only on a Mac
    out = subprocess.run(["swift", "coretext.swift", PATH], input="\n".join(flat),
                         capture_output=True, text=True, check=True).stdout.splitlines()
    got = dict(zip(flat, ["".join(char(n) for n in line.split()) for line in out]))
    got["2+2=\n10+90="] = got["2+2="] + "\n" + got["10+90="]
    ok &= report("CoreText (Mac apps):", [got[t] for t in lines])
else:
    print("CoreText check skipped (needs macOS with swift)")
assert ok
