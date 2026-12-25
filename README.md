<p align="center">
  <img src="docs/banner.svg" alt="25+17=42, drawn by the font" width="100%">
</p>

<h1 align="center">Fonts that do maths</h1>

<p align="center">
  Type <code>25+17=</code> and the font draws <code>42</code>. The text never contains the answer.
</p>

<p align="center">
  <a href="https://wantedvikas.github.io/font-calculator/"><img alt="Live demo" src="https://img.shields.io/badge/demo-live-0b7a55?style=for-the-badge"></a>
  <a href="hisaab/test.py"><img alt="140,034 tests passing" src="https://img.shields.io/badge/tests-140%2C034%20passing-0b7a55?style=for-the-badge"></a>
  <a href="LICENSE"><img alt="Code: MIT" src="https://img.shields.io/badge/code-MIT-16140f?style=for-the-badge"></a>
  <a href="OFL.txt"><img alt="Fonts: OFL 1.1" src="https://img.shields.io/badge/fonts-OFL%201.1-16140f?style=for-the-badge"></a>
</p>
<p align="center">
  <img alt="OpenType" src="https://img.shields.io/badge/OpenType-GSUB%20calt-4b5563">
  <img alt="fontTools" src="https://img.shields.io/badge/built%20with-fontTools-3776ab?logo=python&logoColor=white">
  <img alt="Rust" src="https://img.shields.io/badge/Rust-WebAssembly-b7410e?logo=rust&logoColor=white">
  <img alt="HarfBuzz" src="https://img.shields.io/badge/HarfBuzz-Wasm%20shaper-6d28d9">
  <a href="https://x.com/vikasfrontend"><img alt="Follow @vikasfrontend on X" src="https://img.shields.io/badge/follow-%40vikasfrontend-000000?logo=x&logoColor=white"></a>
  <a href="https://www.instagram.com/vikasghodke_ai/"><img alt="Instagram @vikasghodke_ai" src="https://img.shields.io/badge/instagram-%40vikasghodke__ai-e1306c?logo=instagram&logoColor=white"></a>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="The same text in Helvetica, Hisaab and SmartMath" width="760">
</p>

Two fonts, two very different tricks:

- **Hisaab** does real digit-by-digit arithmetic with nothing but OpenType substitution rules. It works offline in Chrome and in Mac apps, with no JavaScript.
- **SmartMath** carries a whole Rust program, compiled to WebAssembly, inside the font file. It understands English, units, currencies and trigonometry, but it needs a text engine that can run a font's Wasm, which today's browsers don't do.

**Try it:** [live demo](https://wantedvikas.github.io/font-calculator/) · **Download the fonts:** [`hisaab/Hisaab.ttf`](hisaab/Hisaab.ttf), [`smartmath/SmartMathFont.ttf`](smartmath/SmartMathFont.ttf)

## Contents

- [Hisaab vs SmartMath](#hisaab-vs-smartmath)
- [Install the fonts](#install-the-fonts)
- [Use on a website](#use-on-a-website)
- [How Hisaab works](#how-hisaab-works)
- [How SmartMath works](#how-smartmath-works)
- [Build and test](#build-and-test)
- [Limits](#limits)
- [FAQ](#faq)
- [Project layout](#project-layout)
- [Credits and licenses](#credits-and-licenses)

## Hisaab vs SmartMath

| | **Hisaab** | **SmartMath** |
|---|---|---|
| How it calculates | OpenType GSUB `calt` rules inside the font | A Rust program, compiled to WebAssembly, in the font's `Wasm` table |
| Add, subtract, multiply | Up to 12 digits, exact, negatives too | Exact up to 128-bit integers, decimals too |
| Divide | 0 to 99, two decimals, `x÷0` shows `∞` | Any numbers |
| English | No | `three plus five=`, `add 2 and 3=`, `subtract 3 from 10=`, `twenty-one times four=` |
| More | Operators `+ - − × x * ÷ /` | `%`, `!`, powers, `square root of`, `cos sin tan` (with `degrees`, `deg` or `°`), `mod`, units, `100 usd to inr=` |
| Works in | Chrome (HarfBuzz) and Mac apps (CoreText), offline | Only a HarfBuzz built with its experimental Wasm shaper |
| Font file | 1.5 MB, 10,428 glyphs, 2,269 lookups | 0.3 MB |

Examples that work in SmartMath (all 66 in [`smartmath/tools/questions.txt`](smartmath/tools/questions.txt)):

```
three plus five=8          cos 60 degrees=0.5         square root of 144=12
15% of 2400=360            5!=120                     2 hours to minutes=120 min
37 c to f=98.6 f           10 km to miles=6.21 mi     100 usd to inr=9289 inr
```

## Install the fonts

**Mac**

1. Double-click `Hisaab.ttf` (or `SmartMathFont.ttf`). Font Book opens; click **Install**.
2. In TextEdit, use **Format > Make Rich Text**, then **Format > Font > Show Fonts** and pick **Hisaab**.
3. Type `25+17=` with no spaces.

**Windows**

1. Right-click the `.ttf` file and choose **Install**.
2. Pick **Hisaab** in an app and type `25+17=`.

> Tested by script on HarfBuzz (the engine in Chrome) and CoreText (the engine in Mac apps): 140,034 cases each, no failures. Not tested yet: Windows apps (Word, Notepad use DirectWrite), Firefox, Edge, phones.

SmartMath installs like any font, but in normal apps and browsers it shows plain Outfit letters and no answers, because they skip its `Wasm` table.

## Use on a website

```css
@font-face { font-family: Hisaab; src: url(Hisaab.ttf); }
textarea { font-family: Hisaab; white-space: pre; } /* keep the line from wrapping */
```

Contextual alternates (`calt`) are on by default in browsers, so nothing else is needed. The answer is only drawn: selecting and copying the text gives back what was typed.

## How Hisaab works

The trick is the same one that every Indic font uses. When you type क + ् + ष, the font's rules replace those three glyphs with the single shape क्ष. A rule says "if this glyph comes after that one, show this other glyph". Hisaab has thousands of such rules, written by [`hisaab/build.py`](hisaab/build.py) as feature code for fontTools' feaLib.

When a line ends in `=`:

1. **Tag every digit with its place.** Each digit is swapped for an invisible twin that carries a tag: which number it belongs to and its place (ones, tens, hundreds…). The twins look identical to normal digits.
2. **Make room for the answer.** Empty slot glyphs are inserted after `=`, one per possible answer digit.
3. **Work column by column, right to left.** Reverse-chaining substitutions (`rsub`) fill the slots from the ones column up. Each slot looks at the two tagged digits of its column and the carry glyph left by the column to its right, and becomes the right digit plus a new carry. It is the paper method from school.
4. **Clean up.** Leading zero slots turn into blank glyphs.

The other operations follow the same idea:

- **Subtraction** uses borrows. When the answer is negative, the font computes the ten's complement and draws a minus sign in front.
- **Multiplication** is long multiplication. Each digit of the second number produces a row of partial products in their own slots, and the rows are added with carries.
- **Division** is the exception. Its answers for 0 to 99 come from a table, rounded half-up to two decimals, so it is a lookup and not a calculation. `x÷0` draws `∞`.

No answer for `+`, `−` or `×` is stored anywhere in the font.

Some details that made it fit: every lookup uses `useExtension` (32-bit offsets), and the build patches fontTools so chain-context rules prefer the more compact format-2 class tables.

## How SmartMath works

The font has an extra table named `Wasm` that holds a WebAssembly module. A HarfBuzz built with `-Dwasm=enabled` calls the module's `shape()` function instead of its normal shaper. The module, written in Rust ([`smartmath/src/lib.rs`](smartmath/src/lib.rs)):

1. reads the text of the line from HarfBuzz's buffer,
2. asks HarfBuzz to shape it normally (so the letters look like Outfit),
3. if the line ends in `=`, turns the question into an expression: number words to digits, `plus`/`times`/`divided by` to symbols, `add A and B`, `subtract A from B`, percent, factorial, `degrees` to radians, unit conversions,
4. evaluates it (exact 128-bit integer maths for `+ - * mod`, the `meval` crate for the rest),
5. appends the glyphs of the answer to the buffer.

Currency rates are fixed when the font is built: [`smartmath/build_all.py`](smartmath/build_all.py) downloads the day's ECB reference rates (via frankfurter.dev) into `src/rates.rs`. A font can't reach the internet.

**Why the demo works in a normal browser:** browsers ignore the `Wasm` table. The demo page uses [`demo/host.js`](demo/host.js), a small stand-in for HarfBuzz's Wasm API (about 100 lines) that runs the font's own module in JavaScript. [`smartmath/tools/test-host.mjs`](smartmath/tools/test-host.mjs) checks that it gives the same answers as a real Wasm-enabled HarfBuzz for all 66 test questions.

## Build and test

Everything works on Mac and Windows unless noted.

**Hisaab** (Python 3):

```
cd hisaab
python -m pip install -r requirements.txt
python build.py     # about 10-15 minutes; NO_TABLE=1 skips the ÷ table (about 25 s)
python test.py      # 140,034 cases with HarfBuzz; on a Mac also with CoreText
```

`test.py` checks every pair from 0 to 99 for every operator, 20,000 random additions, subtractions and multiplications up to 12 digits, and edge cases such as `1-2-3=`, `2025-12-25` (a date, no answer) and two answers on two lines.

**SmartMath** (Rust and Python 3):

```
cd smartmath
rustup target add wasm32-unknown-unknown
python -m pip install fonttools
python build_all.py
```

**Wasm HarfBuzz check** (Mac or Linux): build HarfBuzz from source with `meson setup build -Dwasm=enabled` (it needs [WAMR](https://github.com/bytecodealliance/wasm-micro-runtime)), compile [`smartmath/tools/hbtest.c`](smartmath/tools/hbtest.c) against it into `smartmath/tools/hbtest`, then run `node tools/test-host.mjs tools/questions.txt` from `smartmath/`.

**Demo:** serve this folder with any static server (for example `python -m http.server`) and open `/demo/`.

## Limits

- **Hisaab needs no spaces:** `25+17=` works, `25 + 17 =` doesn't.
- **One line:** if the line wraps, each part is shaped on its own and the answer is lost.
- **Division** in Hisaab is limited to 0 to 99.
- **SmartMath** answers appear only in a Wasm-enabled HarfBuzz or in the demo page.
- **Angles:** `cos 60=` is read as radians. Write `cos 60 degrees=` or `cos(60°)=`.
- **Rates** are as of the build day (the shipped font: 24 December 2026).

## FAQ

**Is this a calculator app?** No. There is no app and no script in Hisaab. The font itself decides which shapes to draw.

**Does the answer go into the text?** No. Copy the line and you get only what you typed. The answer is a drawing, like the shape of क्ष.

**Why can't SmartMath work everywhere?** Running code from a font is a security risk, so browsers and operating systems don't do it. HarfBuzz's Wasm shaper is experimental and off by default.

**Can I use the fonts in my project?** Yes. The fonts are under the SIL Open Font License 1.1, so you can use, modify and share them. Keep `OFL.txt` with them.

## Project layout

```
demo/                 the 3-font demo (Helvetica vs Hisaab vs SmartMath) and host.js
docs/                 logo, banner, demo GIF
hisaab/
  build.py            writes the OpenType rules and builds Hisaab.ttf
  test.py             140,034 checks with HarfBuzz and CoreText
  coretext.swift      shapes text with CoreText (Mac)
  Hisaab.ttf
smartmath/
  src/lib.rs          the Rust program that goes inside the font
  harfbuzz-wasm/      HarfBuzz's Rust bindings for the Wasm shaper
  build_all.py        builds the Wasm module and puts it in SmartMathFont.ttf
  tools/              hbtest.c, test-host.mjs, 66 test questions
  SmartMathFont.ttf
```

## Credits and licenses

- **Fonts:** `Hisaab.ttf` and `SmartMathFont.ttf` are built on [Outfit](https://github.com/Outfitio/Outfit-Fonts) (Copyright 2021 The Outfit Project Authors) and released under the SIL Open Font License 1.1. See [`OFL.txt`](OFL.txt).
- **Code:** MIT. See [`LICENSE`](LICENSE).
- **`smartmath/harfbuzz-wasm/`** comes from the [HarfBuzz](https://github.com/harfbuzz/harfbuzz) source tree, under HarfBuzz's "Old MIT" license ([`COPYING`](smartmath/harfbuzz-wasm/COPYING)).
- Built with [fontTools](https://github.com/fonttools/fonttools), [uharfbuzz](https://github.com/harfbuzz/uharfbuzz), [meval](https://crates.io/crates/meval), and exchange rates from the [ECB](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) via [frankfurter.dev](https://frankfurter.dev).

---

<p align="center">
  <img src="docs/logo.svg" alt="" width="64"><br>
  Made by <b>Vikas Ghodke</b> · <a href="https://x.com/vikasfrontend">X @vikasfrontend</a> · <a href="https://www.instagram.com/vikasghodke_ai/">Instagram @vikasghodke_ai</a> · <a href="https://www.vikasghodke.com/font">vikasghodke.com/font</a>
</p>
