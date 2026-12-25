// Check: the JS host gives the same answers as real Wasm-enabled HarfBuzz (tools/hbtest).
// Run (Mac/Linux, after building hbtest): node tools/test-host.mjs tools/questions.txt   (one question per line, each ending in "=")
import { readFileSync } from "fs";
import { execFileSync } from "child_process";
import { fileURLToPath } from "url";
import { loadWasmFont } from "../../demo/host.js";
const font = fileURLToPath(new URL("../SmartMathFont.ttf", import.meta.url));
const qs = readFileSync(process.argv[2], "utf8").split("\n").filter(Boolean);
const host = await loadWasmFont(new Uint8Array(readFileSync(font)));
const hb = execFileSync(fileURLToPath(new URL("hbtest", import.meta.url)), [font], { input: qs.join("\n") + "\n" }).toString().trim().split("\n");
const names = { zero: "0", one: "1", two: "2", three: "3", four: "4", five: "5", six: "6", seven: "7", eight: "8", nine: "9", period: ".", hyphen: "-", space: " ", i: "i", n: "n", f: "f", t: "t", r: "r", u: "u", e: "e", m: "m", s: "s", d: "d", k: "k", c: "c", b: "b", g: "g", l: "l", h: "h", a: "a" };
let bad = 0;
qs.forEach((q, i) => {
  const r = host.shape(q);
  const gl = hb[i].split("\t")[1].trim().split(" ");
  const hbAdded = gl.slice(gl.lastIndexOf("equal") + 1).map(n => names[n] ?? "?" + n).join("");  // after the last "="
  const ok = r.added === hbAdded && r.text === q;
  if (!ok) { bad++; console.log("BAD", q, "host:", r.added, "harfbuzz:", hbAdded, r.error || ""); }
});
console.log(`${qs.length} questions, ${bad} differ from Wasm HarfBuzz`);
process.exit(bad ? 1 : 0);
