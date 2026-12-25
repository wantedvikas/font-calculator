# Builds Hisaab.ttf: Outfit Regular + OpenType rules that write the answer after "=".
#   "+"  : a real digit-by-digit adder with carry, numbers up to L digits (no answers stored)
#   "−"  : a real digit-by-digit subtractor with borrow, same limits; negative answers get a minus
#   "×"  : real long multiplication (each digit times each digit, then add with carry), up to L digits
#   "÷"  : a lookup table for 0-99 (answers stored in the font); ÷ rounds to 2 decimals, ÷0 gives ∞
# Run: .venv/bin/python build.py          (NO_TABLE=1 skips the slow 13-min table for quick tests)
import os, re
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib import builder as otl

# fontTools keeps the smallest subtable form, often one subtable per rule. With ~600 multiplier lookups
# that many subtable records overflow the 64 KB lookup list, so prefer the fewest subtables instead.
_size = otl.ChainContextualBuilder.getCompiledSize_
otl.ChainContextualBuilder.getCompiledSize_ = lambda self, st: len(st) * 10 ** 7 + _size(self, st)

D = "zero one two three four five six seven eight nine".split()
L = int(os.environ.get("L", 12))  # adder: each number up to 12 digits, answer up to 13

# ---------- table for minus, times and divide (0-99) ----------
OPS = {"div": "[divide slash]"}
FN = {"sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
      "div": lambda a, b: "∞" if b == 0 else div2(a, b)}
N = 100  # shortcut: table covers 0-99 only; a digit-wise method like the adder would be needed for more


def div2(a, b):
    # rounded to 2 decimals, trailing zeros dropped: 7/2 -> "3.5", 10/3 -> "3.33"
    q = (a * 100 * 2 + b) // (2 * b)  # half-up rounding in integers
    return f"{q // 100}.{q % 100:02d}".rstrip("0").rstrip(".")


def glyphs(n):
    if isinstance(n, str):
        return [{".": "period", "∞": "infinity"}.get(c) or D[int(c)] for c in n]
    return (["minus"] if n < 0 else []) + [D[int(c)] for c in str(abs(n))]


def table_fea():
    results, two, one = {}, [], []
    for op, cls in OPS.items():
        for a in range(N):
            for b in range(N):
                r = FN[op](a, b)
                if r is None:
                    continue
                name = "R_" + r.replace(".", "p").replace("∞", "inf") if isinstance(r, str) else f"R_{'n' if r < 0 else ''}{abs(r)}"
                results[name] = r
                rule = f"sub {' '.join(glyphs(a))} {cls} {' '.join(glyphs(b))} equal' lookup {name};"
                (two if a >= 10 else one).append(rule)
    out = [f"lookup {k} {{ sub equal by equal {' '.join(glyphs(r))}; }} {k};" for k, r in results.items()]
    out += [
        "lookup CALC {",
        # A has 3+ digits, or follows another operator / decimal point: leave it alone
        "  ignore sub @PRE @D @D @OP @D equal';",
        "  ignore sub @PRE @D @D @OP @D @D equal';",
        "  subtable;", *chunked(two),
        "  ignore sub @PRE @D @OP @D equal';",
        "  ignore sub @PRE @D @OP @D @D equal';",
        "  subtable;", *chunked(one),
        "} CALC;",
    ]
    return out


def chunked(rules, size=800):
    # one subtable must stay under 64 KB of offsets, so break the rule list into small subtables
    for i, r in enumerate(rules):
        yield "  " + r
        if i % size == size - 1:
            yield "  subtable;"
    yield "  subtable;"


# ---------- the adder ----------
# Glyph tags (all look exactly like the base glyph, or are empty):
#   d.a{n} / d.b{n}  : digit n-th from the LEFT of the first / second number (found by a forward scan)
#   d.ap{k} / d.bp{k}: digit k-th from the RIGHT (ones=0, tens=1...) (found by a right-to-left pass)
#   z{k}             : empty answer slot k, written after "="; z{k}.a{a}, z{k}.ab{a}{b}: slot holding digits
#   X.c{v}           : glyph X while a digit value v travels through it to its slot
#   out{d}c{c}       : final answer digit d with carry c for the slot on its left; zblank: trimmed zero
def g(names):
    return "[" + " ".join(names) + "]"


def tag(t):
    return [f"{d}.{t}" for d in D]


AP = {k: tag(f"ap{k}") for k in range(L)}
BP = {k: tag(f"bp{k}") for k in range(L)}
SLOTS = [f"z{k}" for k in range(L + 1)]
OPV = ["plus.v", "hyphen.v", "minus.v"]  # the operator, once found
OPM = ["multiply.v", "asterisk.v", "x.v"]
M = 2 * L  # multiplication answer slots m0..m23; m{k}.r{d} holds running digit d
MR = {k: [f"m{k}.r{d}" for d in range(10)] for k in range(M)}
MR_ALL = sum(MR.values(), [])
CARRY_BASE = sum(AP.values(), []) + sum(BP.values(), []) + OPV + OPM + ["equal.done"] + SLOTS + MR_ALL
OUT = [f"out{d}c{c}" for c in (0, 1) for d in range(10)]
# subtraction: outs{d}b{b} digit with borrow; outn{d} digit of a negative answer before it is flipped;
# outf{d}z / outf{d}s flipped digit, z = only zeros so far from the right, s = a non-zero was seen
OUTS = [f"outs{d}b{b}" for b in (0, 1) for d in range(10)]
OUTN = [f"outn{d}" for d in range(10)]
OUTF_Z = [f"outf{d}z" for d in range(10)]
OUTF_S = [f"outf{d}s" for d in range(10)]


def car(names, v):
    return [f"{x}.c{v}" for x in names]


def new_glyphs():
    """name -> glyph it copies (None = empty, zero width)"""
    new = {}
    for n in range(1, L + 1):
        for d in D:
            new[f"{d}.a{n}"] = new[f"{d}.b{n}"] = new[f"{d}.s{n}"] = new[f"{d}.t{n}"] = d
    for k in range(L):
        for d in D:
            new[f"{d}.ap{k}"] = new[f"{d}.bp{k}"] = d
    new.update({"plus.v": "plus", "hyphen.v": "hyphen", "minus.v": "minus", "equal.v": "equal",
                "equal.vs": "equal", "equal.vm": "equal", "multiply.v": "multiply", "asterisk.v": "asterisk",
                "x.v": "x", "equal.done": "equal", "zblank": None, "zsub": None, "zneg": "minus"})
    for s in SLOTS:
        new[s] = None
    for k in range(L):
        for a in range(10):
            new[f"z{k}.a{a}"] = None
            for b in range(10):
                new[f"z{k}.ab{a}{b}"] = None
    for k in range(M):
        for d in range(10):
            new[f"m{k}.r{d}"] = D[d]
            for x in range(1, 10):
                new[f"m{k}.r{d}.i{x}"] = None  # digit d with x arriving
            for c in (0, 1):
                new[f"m{k}.o{d}c{c}"] = None   # added: digit d, carry c
    for v in range(10):  # value-major order keeps each carry class one glyph range (small coverage tables)
        for x in CARRY_BASE:
            new[f"{x}.c{v}"] = new[x]
    for c in (0, 1):
        for d in range(10):
            new[f"out{d}c{c}"] = new[f"outs{d}b{c}"] = D[d]
    for d in range(10):
        new[f"outn{d}"] = new[f"outf{d}z"] = new[f"outf{d}s"] = D[d]
    return new


def adder_fea():
    A = {n: tag(f"a{n}") for n in range(1, L + 1)}
    B = {n: tag(f"b{n}") for n in range(1, L + 1)}
    S = {n: tag(f"s{n}") for n in range(1, L + 1)}  # second number after a minus
    T = {n: tag(f"t{n}") for n in range(1, L + 1)}  # second number after a times
    A_any, B_any, S_any, T_any = (sum(X.values(), []) for X in (A, B, S, T))
    out = []
    lk = lambda name, body: out.append(f"lookup {name} {{ {body} }} {name};")
    # helper single substitutions, called from the contextual passes
    for n in range(1, L + 1):
        lk(f"to_a{n}", f"sub @D by {g(A[n])};")
        lk(f"to_b{n}", f"sub @D by {g(B[n])};")
        lk(f"to_s{n}", f"sub @D by {g(S[n])};")
        lk(f"to_t{n}", f"sub @D by {g(T[n])};")
    lk("to_plusv", "sub plus by plus.v;")
    lk("to_eqv", "sub equal by equal.v;")
    lk("to_hyphenv", "sub hyphen by hyphen.v;")
    lk("to_minusv", "sub minus by minus.v;")
    lk("to_eqvs", "sub equal by equal.vs;")
    lk("to_eqvm", "sub equal by equal.vm;")
    lk("to_mulv", "sub [multiply asterisk x] by [multiply.v asterisk.v x.v];")
    ZEROS = ["out0c0", "out0c1", "outs0b0", "outs0b1", "outf0z", "outf0s"]
    lk("to_blank", f"sub {g(ZEROS)} by {g(['zblank'] * len(ZEROS))};")
    lk("to_n", f"sub {g(OUTS)} by {g(OUTN * 2)};")
    for v in range(10):
        lk(f"to_c{v}", f"sub {g(CARRY_BASE)} by {g(car(CARRY_BASE, v))};")
    for k in range(L):
        for v in range(10):
            lk(f"setA{k}_{v}", f"sub z{k} by z{k}.a{v};")
            lk(f"setB{k}_{v}", f"sub {g([f'z{k}'] + [f'z{k}.a{a}' for a in range(10)])} by "
                               f"{g([f'z{k}.ab0{v}'] + [f'z{k}.ab{a}{v}' for a in range(10)])};")
    all_car = sum((car(CARRY_BASE, v) for v in range(10)), [])
    clean = f"sub {g(all_car)} by {g(CARRY_BASE * 10)};"

    # pass 1, left to right: find "number + number =" and count digits from the left
    body = [f"sub {g(A[n])} @D' lookup to_a{n + 1};" for n in range(1, L)]
    body += [f"ignore sub {g(A[L])} @D';",
             f"sub {g(A_any)} plus' lookup to_plusv;",
             f"sub {g(A_any)} hyphen' lookup to_hyphenv;",
             f"sub {g(A_any)} minus' lookup to_minusv;",
             "sub plus.v @D' lookup to_b1;",
             f"sub {g(A_any)} [multiply asterisk x]' lookup to_mulv;",
             "sub [hyphen.v minus.v] @D' lookup to_s1;",
             f"sub {g(OPM)} @D' lookup to_t1;"]
    body += [f"sub {g(T[n])} @D' lookup to_t{n + 1};" for n in range(1, L)]
    body += [f"ignore sub {g(T[L])} @D';",
             f"sub {g(T_any)} equal' lookup to_eqvm;"]
    body += [f"sub {g(S[n])} @D' lookup to_s{n + 1};" for n in range(1, L)]
    body += [f"ignore sub {g(S[L])} @D';",
             f"sub {g(S_any)} equal' lookup to_eqvs;"]
    body += [f"sub {g(B[n])} @D' lookup to_b{n + 1};" for n in range(1, L)]
    body += [f"ignore sub {g(B[L])} @D';",
             f"sub {g(B_any)} equal' lookup to_eqv;",
             "ignore sub [@PRE equal.v equal.vs equal.vm] @D';",  # digit after another number, operator or decimal point
             "sub @D' lookup to_a1;"]
    feats = ["ADD_SCAN"]
    out.append("lookup ADD_SCAN {\n  " + "\n  ".join(body) + "\n} ADD_SCAN;")
    # pass 2: "=" opens L+1 empty answer slots after itself
    feats.append("ADD_SLOTS")
    # a minus sum also gets the empty marker zsub at the end, so the right-to-left pass knows to subtract
    lk("ADD_SLOTS", f"sub equal.v by equal.done {' '.join(reversed(SLOTS))}; sub equal.vs by equal.done {' '.join(reversed(SLOTS))} zsub; sub equal.vm by equal.done {' '.join(MR[k][0] for k in reversed(range(M)))};")
    # pass 3, right to left: number each digit by its place (ones, tens, ...)
    B_any = B_any + S_any + T_any
    body = [f"rsub {g(B_any)}' equal.done by {g(BP[0] * 3 * L)};",
            f"rsub {g(A_any)}' {g(OPV + OPM)} by {g(AP[0] * L)};"]
    for k in range(L - 1):
        body += [f"rsub {g(B_any)}' {g(BP[k])} by {g(BP[k + 1] * 3 * L)};",
                 f"rsub {g(A_any)}' {g(AP[k])} by {g(AP[k + 1] * L)};"]
    feats.append("ADD_PLACE")
    out.append("lookup ADD_PLACE {\n  " + "\n  ".join(body) + "\n} ADD_PLACE;")
    # passes 4..: for each place k, carry the first number's digit, then the second's, to slot k
    for k in range(L):
        for side, src, path, absorb in (
                ("A", AP, sum((AP[j] for j in range(k)), []) + OPV + sum(BP.values(), []),
                 lambda v: f"sub {g(car(CARRY_BASE, v))} z{k}' lookup setA{k}_{v};"),
                ("B", BP, sum((BP[j] for j in range(k)), []),
                 lambda v: f"sub {g(car(CARRY_BASE, v))} {g([f'z{k}'] + [f'z{k}.a{a}' for a in range(10)])}' lookup setB{k}_{v};")):
            path = g(path + ["equal.done"] + SLOTS[k + 1:])
            body = []
            for v in range(10):
                body += [absorb(v),
                         f"sub {src[k][v]} {path}' lookup to_c{v};",
                         f"sub {g(car(CARRY_BASE, v))} {path}' lookup to_c{v};"]
            name = f"ADD_{side}{k}"
            feats += [name, f"CLEAN_{side}{k}"]
            out.append(f"lookup {name} {{\n  " + "\n  ".join(body) + f"\n}} {name};")
            lk(f"CLEAN_{side}{k}", clean)
    # last passes: right to left add each slot with the carry from its right, then trim leading zeros
    full = [(f"z{k}.a{a}", a, 0) for k in range(L) for a in range(10)] + \
           [(f"z{k}.ab{a}{b}", a, b) for k in range(L) for a in range(10) for b in range(10)]
    res = lambda c: g([f"out{(a + b + c) % 10}c{int(a + b + c >= 10)}" for _, a, b in full])
    src = g([n for n, _, _ in full])
    sres = lambda c: g([f"outs{(a - b - c) % 10}b{int(a - b - c < 0)}" for _, a, b in full])
    body = [f"rsub {src}' zsub by {sres(0)};",  # subtraction comes first: its slots end in zsub / outs
            f"rsub {src}' {g(OUTS[10:])} by {sres(1)};",
            f"rsub {src}' {g(OUTS[:10])} by {sres(0)};",
            f"rsub {g(SLOTS[1:])}' {g(OUTS[10:])} by {g(['zneg'] * L)};",  # borrow left over: answer is negative
            f"rsub {src}' {g(OUT[10:])} by {res(1)};",
            f"rsub {src}' {g(OUT[:10])} by {res(0)};",
            f"rsub {src}' by {res(0)};",
            f"rsub {g(SLOTS[1:])}' {g(OUT[10:])} by {g(['out1c0'] * L)};"]
    feats.append("ADD_SUM")
    out.append("lookup ADD_SUM {\n  " + "\n  ".join(body) + "\n} ADD_SUM;")
    # negative answer: the digits hold 10^m - |answer|, so flip them (ten's complement), right to left
    feats.append("SUB_NEG")
    lk("SUB_NEG", f"sub [zneg {' '.join(OUTN)}] {g(OUTS)}' lookup to_n;")
    flip_first = g([f"outf{(10 - d) % 10}{'z' if d == 0 else 's'}" for d in range(10)])
    body = [f"rsub {g(OUTN)}' zsub by {flip_first};",
            f"rsub {g(OUTN)}' {g(OUTF_Z)} by {flip_first};",
            f"rsub {g(OUTN)}' {g(OUTF_S)} by {g([f'outf{9 - d}s' for d in range(10)])};"]
    feats.append("SUB_FLIP")
    out.append("lookup SUB_FLIP {\n  " + "\n  ".join(body) + "\n} SUB_FLIP;")
    feats.append("ADD_TRIM")
    lk("ADD_TRIM", f"sub {g(['equal.done', 'zblank', 'zneg'] + SLOTS)} {g(ZEROS)}' lookup to_blank {g(OUT + OUTS + OUTF_Z + OUTF_S)};")
    o, f = mul_fea(clean)
    return out + o, feats + f


def mul_fea(clean):
    """Long multiplication. For each digit b_j of the second number, and first the ones then the tens
    of each product: carry a_i to the right, turn it into a_i*b_j when it passes b_j, drop that digit
    into answer slot i+j (+1 for tens), then add all slots right to left with carry."""
    out, feats = [], []
    lk = lambda name, body: out.append(f"lookup {name} {{ {body} }} {name};")
    for k in range(M):
        for x in range(1, 10):
            lk(f"setM{k}_{x}", f"sub {g(MR[k])} by {g([f'm{k}.r{d}.i{x}' for d in range(10)])};")
    inp, o0, o1 = [], [], []
    for k in range(M):
        for d in range(10):
            for x in range(10):
                inp.append(f"m{k}.r{d}" + (f".i{x}" if x else ""))
                o0.append(f"m{k}.o{(d + x) % 10}c{int(d + x >= 10)}")
                o1.append(f"m{k}.o{(d + x + 1) % 10}c{int(d + x + 1 >= 10)}")
    # times{ph}_{a}: b digit v takes the carried a*v (ones or tens); a zero result is not carried on
    allbp = sum(BP.values(), [])
    for ph in (0, 1):
        for a in range(1, 10):
            f = lambda v: (a * v) % 10 if ph == 0 else a * v // 10
            dst = [x if f(int(D.index(x.split(".")[0]))) == 0 else f"{x}.c{f(D.index(x.split('.')[0]))}" for x in allbp]
            lk(f"times{ph}_{a}", f"sub {g(allbp)} by {g(dst)};")
    o_c1 = [f"m{k}.o{d}c1" for k in range(M) for d in range(10)]
    o_all = [f"m{k}.o{d}c{c}" for k in range(M) for c in (0, 1) for d in range(10)]
    r_of_o = [f"m{k}.r{d}" for k in range(M) for c in (0, 1) for d in range(10)]
    for j in range(L):
        for ph in (0, 1):  # 0: ones digit of each product, 1: tens digit (one place higher)
            for i in range(L):
                k = i + j + ph
                raw = sum((AP[q] for q in range(i)), []) + OPM + sum((BP[q] for q in range(j + 1, L)), [])
                prod_next = sum((BP[q] for q in range(j)), []) + ["equal.done"] + sum((MR[q] for q in range(k + 1, M)), [])
                prod = BP[j] + prod_next
                body = []
                for x in range(1, 10):
                    body += [f"sub {g(car(prod, x))} {g(MR[k])}' lookup setM{k}_{x};",
                             f"sub {g(car(prod, x))} {g(prod_next)}' lookup to_c{x};"]
                for a in range(1, 10):
                    body += [f"sub {g(car(raw, a))} {g(BP[j])}' lookup times{ph}_{a};",f"sub {g(car(raw, a))} {g(raw)}' lookup to_c{a};",
                             f"sub {AP[i][a]} {g(raw)}' lookup to_c{a};"]
                name = f"MUL_{j}_{ph}_{i}"
                out.append(f"lookup {name} useExtension {{\n  " + "\n  ".join(body) + f"\n}} {name};")  # 32-bit offsets: these are big
                lk(f"CLEAN_{name}", clean)
                feats += [name, f"CLEAN_{name}"]
            name = f"MUL_SUM_{j}_{ph}"
            out.append(f"lookup {name} useExtension {{\n  rsub {g(inp)}' {g(o_c1)} by {g(o1)};\n  rsub {g(inp)}' by {g(o0)};\n}} {name};")
            lk(f"MUL_FIX_{j}_{ph}", f"sub {g(o_all)} by {g(r_of_o)};")
            feats += [name, f"MUL_FIX_{j}_{ph}"]
    zeros = [MR[k][0] for k in range(M)]
    lk("to_blankm", f"sub {g(zeros)} by {g(['zblank'] * M)};")
    lk("MUL_TRIM", f"sub [equal.done zblank] {g(zeros)}' lookup to_blankm {g(MR_ALL)};")
    feats.append("MUL_TRIM")
    return out, feats


def add_glyphs(font, new):
    order = font.getGlyphOrder()
    font.setGlyphOrder(order + list(new))
    gs, glyf, hmtx = font.getGlyphSet(), font["glyf"], font["hmtx"]
    for name, ref in new.items():
        pen = TTGlyphPen(gs)
        if ref:
            pen.addComponent(ref, (1, 0, 0, 1, 0, 0))
        glyf[name] = pen.glyph()
        hmtx[name] = hmtx[ref] if ref else (0, 0)


def add_infinity(font):
    # Outfit has no ∞, so draw one: the "8" turned 90 degrees, centred on the "+" height
    font.setGlyphOrder(font.getGlyphOrder() + ["infinity"])
    pen = TTGlyphPen(font.getGlyphSet())
    pen.addComponent("eight", (0, -1, 1, 0, 70, 610))
    font["glyf"]["infinity"] = pen.glyph()
    font["hmtx"]["infinity"] = (835, 60)
    for t in font["cmap"].tables:
        if t.isUnicode():
            t.cmap[0x221E] = "infinity"


def build_fea(table=True):
    out = [f"@D = [{' '.join(D)}];",
           "@OP = [plus hyphen minus multiply asterisk x divide slash];",
           "@PRE = [@D @OP period comma equal];"]
    feats = []
    if table:
        out += table_fea()
        feats.append("CALC")
    a, f = adder_fea()
    out += a
    feats += f
    # every lookup gets 32-bit offsets: the 12-digit multiplier is far past the 64 KB a plain lookup list allows
    out = [re.sub(r"^(\s*lookup \w+) \{", r"\1 useExtension {", x, flags=re.M) if "useExtension" not in x else x for x in out]
    out.append("feature calt {\n" + "".join(f"  lookup {x};\n" for x in feats) + "} calt;")
    return "\n".join(out)


def rename(font, family="Hisaab"):
    name = font["name"]
    for rec in list(name.names):
        if rec.nameID in (16, 17, 21, 22, 25):
            name.removeNames(nameID=rec.nameID)
    for nid, val in {1: family, 2: "Regular", 3: f"{family}-Regular-1.1", 4: f"{family} Regular",
                     6: f"{family}-Regular", 5: "Version 1.1; based on Outfit (OFL)"}.items():
        name.setName(val, nid, 3, 1, 0x409)
        name.setName(val, nid, 1, 0, 0)


if __name__ == "__main__":
    font = TTFont("Outfit-Regular.ttf")
    # shortcut: Outfit's own GSUB (liga, frac, ss01...) is replaced, not merged; merge lookups if those are ever needed
    del font["GSUB"]
    add_glyphs(font, new_glyphs())
    add_infinity(font)
    fea = build_fea(table=not os.environ.get("NO_TABLE"))
    open("hisaab.fea", "w").write(fea)
    addOpenTypeFeaturesFromString(font, fea, tables={"GSUB"})
    rename(font)
    font.save("Hisaab.ttf")
    print("glyphs", len(font.getGlyphOrder()), "lookups", len(font["GSUB"].table.LookupList.Lookup),
          "size", os.path.getsize("Hisaab.ttf"))
