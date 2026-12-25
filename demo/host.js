// Runs the shaper stored inside a font's "Wasm" table without a Wasm-enabled HarfBuzz.
// This file plays HarfBuzz's part (the glyph buffer and glyph lookups); the maths is the font's own code.
// shortcut: "ot" shaping here is only cmap + advance widths (no ligatures or kerning); use harfbuzzjs if those matter.

const HEAP = 4 * 65536; // scratch memory we reserve inside the module for buffer copies

function readCmap(dv, off) {
  const map = new Map();
  const n = dv.getUint16(off + 2);
  let best = null;
  for (let i = 0; i < n; i++) {
    const r = off + 4 + 8 * i, pid = dv.getUint16(r), eid = dv.getUint16(r + 2), sub = off + dv.getUint32(r + 4);
    const fmt = dv.getUint16(sub);
    if (fmt === 12 && (pid === 3 || pid === 0)) { best = sub; break; }
    if (fmt === 4 && (pid === 3 || pid === 0) && best === null) best = sub;
  }
  if (best === null) return map;
  if (dv.getUint16(best) === 12) {
    const groups = dv.getUint32(best + 12);
    for (let i = 0; i < groups; i++) {
      const g = best + 16 + 12 * i, s = dv.getUint32(g), e = dv.getUint32(g + 4), id = dv.getUint32(g + 8);
      for (let c = s; c <= e; c++) map.set(c, id + c - s);
    }
  } else {
    const seg = dv.getUint16(best + 6) / 2, ends = best + 14, starts = ends + 2 * seg + 2;
    const deltas = starts + 2 * seg, ranges = deltas + 2 * seg;
    for (let i = 0; i < seg; i++) {
      const e = dv.getUint16(ends + 2 * i), s = dv.getUint16(starts + 2 * i);
      const d = dv.getInt16(deltas + 2 * i), ro = dv.getUint16(ranges + 2 * i);
      for (let c = s; c <= e && c !== 0xffff; c++) {
        let g;
        if (ro === 0) g = (c + d) & 0xffff;
        else { g = dv.getUint16(ranges + 2 * i + ro + 2 * (c - s)); if (g) g = (g + d) & 0xffff; }
        if (g) map.set(c, g);
      }
    }
  }
  return map;
}

export async function loadWasmFont(bytes) {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const tables = {};
  for (let i = 0, n = dv.getUint16(4); i < n; i++) {
    const r = 12 + 16 * i;
    tables[String.fromCharCode(...bytes.subarray(r, r + 4))] = { off: dv.getUint32(r + 8), len: dv.getUint32(r + 12) };
  }
  if (!tables.Wasm) throw new Error("This font has no Wasm table");
  const cmap = readCmap(dv, tables.cmap.off);
  const numH = dv.getUint16(tables.hhea.off + 34);
  const adv = g => dv.getUint16(tables.hmtx.off + 4 * Math.min(g, numH - 1));
  const charOf = new Map();
  for (const [u, g] of cmap) if (!charOf.has(g)) charOf.set(g, u);

  let mem, heapStart, heapTop, buf = [];
  const view = () => new DataView(mem.buffer);
  const alloc = n => {
    const p = heapTop; heapTop += (n + 7) & ~7;
    if (heapTop > heapStart + HEAP) throw new Error("line too long");
    return p;
  };
  const env = {
    buffer_copy_contents(_b, c) {
      const d = view(), len = buf.length;
      let info = d.getUint32(c + 4, true), pos = d.getUint32(c + 8, true);
      if (len > d.getUint32(c, true)) { info = alloc(len * 20); pos = alloc(len * 20); }
      buf.forEach((g, i) => {
        const a = info + 20 * i, p = pos + 20 * i;
        d.setUint32(a, g.cp, true); d.setUint32(a + 4, 0, true); d.setUint32(a + 8, g.cluster, true);
        d.setUint32(a + 12, 0, true); d.setUint32(a + 16, 0, true);
        d.setInt32(p, g.xa, true); for (let k = 4; k < 20; k += 4) d.setInt32(p + k, 0, true);
      });
      d.setUint32(c, len, true); d.setUint32(c + 4, info, true); d.setUint32(c + 8, pos, true);
      return 1;
    },
    buffer_set_contents(_b, c) {
      const d = view(), len = d.getUint32(c, true), info = d.getUint32(c + 4, true), pos = d.getUint32(c + 8, true);
      buf = [];
      for (let i = 0; i < len; i++)
        buf.push({ cp: d.getUint32(info + 20 * i, true), cluster: d.getUint32(info + 20 * i + 8, true), xa: d.getInt32(pos + 20 * i, true) });
      return 1;
    },
    buffer_contents_free(c) { const d = view(); d.setUint32(c, 0, true); d.setUint32(c + 4, 0, true); d.setUint32(c + 8, 0, true); },
    shape_with() { buf = buf.map(g => { const gid = cmap.get(g.cp) || 0; return { cp: gid, cluster: g.cluster, xa: adv(gid) }; }); return 1; },
    font_get_glyph: (_f, u) => cmap.get(u) || 0,
    font_get_glyph_h_advance: (_f, g) => adv(g),
  };
  const wasmBytes = bytes.subarray(tables.Wasm.off, tables.Wasm.off + tables.Wasm.len);
  const { instance } = await WebAssembly.instantiate(wasmBytes, { env });
  mem = instance.exports.memory;
  heapStart = mem.grow(HEAP / 65536) * 65536;

  return {
    wasmSize: tables.Wasm.len,
    // shape one line; returns the drawn text and how many of its characters the font added
    shape(text) {
      const chars = [...text];
      buf = chars.map((ch, i) => ({ cp: ch.codePointAt(0), cluster: i, xa: 0 }));
      heapTop = heapStart;
      try { instance.exports.shape(0, 1, 2, 0, 0); }
      catch (e) { return { text, added: "", glyphs: chars.length, error: String(e) }; }
      const out = buf.map(g => String.fromCodePoint(charOf.get(g.cp) ?? 0xfffd));
      return { text: out.slice(0, chars.length).join(""), added: out.slice(chars.length).join(""), glyphs: buf.length };
    },
  };
}
