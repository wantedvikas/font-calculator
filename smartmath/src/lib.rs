use harfbuzz_wasm::{Font, Glyph, GlyphBuffer};

// USD_INR, EUR_INR: written by build_all.py from the latest ECB rates (a font cannot go online)
include!("rates.rs");

fn factorial(n: u64) -> u64 { (1..=n).product() }

fn words_to_numbers(text: &str) -> String {
    let mut out = Vec::new();
    let (mut cur, mut tot, mut active) = (0i64, 0i64, false);
    for raw in text.split_whitespace() {
        let w = raw.trim_matches(|c: char| !c.is_alphanumeric());
        let val = match w {
            "zero"=>Some(0),"one"=>Some(1),"two"=>Some(2),"three"=>Some(3),"four"=>Some(4),
            "five"=>Some(5),"six"=>Some(6),"seven"=>Some(7),"eight"=>Some(8),"nine"=>Some(9),
            "ten"=>Some(10),"eleven"=>Some(11),"twelve"=>Some(12),"thirteen"=>Some(13),
            "fourteen"=>Some(14),"fifteen"=>Some(15),"sixteen"=>Some(16),"seventeen"=>Some(17),
            "eighteen"=>Some(18),"nineteen"=>Some(19),"twenty"=>Some(20),"thirty"=>Some(30),
            "forty"=>Some(40),"fifty"=>Some(50),"sixty"=>Some(60),"seventy"=>Some(70),
            "eighty"=>Some(80),"ninety"=>Some(90), _=>None
        };
        if let Some(v) = val { cur += v; active = true; }
        else if w == "hundred" && active { cur = if cur == 0 { 100 } else { cur * 100 }; }
        else if w == "thousand" && active { tot += if cur == 0 { 1000 } else { cur * 1000 }; cur = 0; }
        else if w == "million" && active { tot += if cur == 0 { 1_000_000 } else { cur * 1_000_000 }; cur = 0; }
        else {
            if active { out.push((tot + cur).to_string()); tot = 0; cur = 0; active = false; }
            out.push(raw.to_string());
        }
    }
    if active { out.push((tot + cur).to_string()); }
    out.join(" ")
}

fn norm_unit(u: &str) -> &str {
    match u.trim() {
        "km"|"kilometer"|"kilometers" => "km", "mi"|"mile"|"miles" => "mi",
        "m"|"meter"|"meters" => "m", "ft"|"foot"|"feet" => "ft",
        "cm"|"centimeter"|"centimeters" => "cm", "in"|"inch"|"inches" => "in",
        "kg"|"kilogram"|"kilograms"|"kilo" => "kg", "lb"|"lbs"|"pound"|"pounds" => "lbs",
        "g"|"gram"|"grams" => "g", "oz"|"ounce"|"ounces" => "oz",
        "c"|"celsius" => "c", "f"|"fahrenheit" => "f", "k"|"kelvin" => "k",
        "tb"|"terabyte"|"terabytes" => "tb", "gb"|"gigabyte"|"gigabytes" => "gb",
        "mb"|"megabyte"|"megabytes" => "mb", "kb"|"kilobyte"|"kilobytes" => "kb",
        "day"|"days" => "days", "hr"|"hrs"|"hour"|"hours" => "hr",
        "min"|"mins"|"minute"|"minutes" => "min", "sec"|"secs"|"second"|"seconds" => "sec",
        "usd"|"dollar"|"dollars"|"$" => "usd", "eur"|"euro"|"euros"|"€" => "eur",
        "inr"|"rupee"|"rupees"|"rs"|"₹" => "inr", other => other
    }
}

fn try_convert(expr: &str) -> Option<String> {
    let s = words_to_numbers(&expr.to_lowercase().replace("?", ""))
        .replace("convert ", "").replace("what is ", "").replace(" into ", " to ").replace(" in ", " to ");
    let (lhs, rhs) = s.split_once(" to ")?;
    let to_u = norm_unit(rhs);
    let idx = lhs.trim().rfind(' ')?;
    let val = meval::eval_str(&preprocess(&lhs.trim()[..idx])).ok()?;
    let from_u = norm_unit(&lhs.trim()[idx + 1..]);
    let res = match (from_u, to_u) {
        ("km","mi")=>Some(val*0.621371), ("mi","km")=>Some(val*1.60934),
        ("m","ft")=>Some(val*3.28084), ("ft","m")=>Some(val*0.3048),
        ("cm","in")=>Some(val*0.393701), ("in","cm")=>Some(val*2.54),
        ("km","m")=>Some(val*1000.0), ("m","km")=>Some(val/1000.0),
        ("kg","lbs")=>Some(val*2.20462), ("lbs","kg")=>Some(val*0.453592),
        ("kg","g")=>Some(val*1000.0), ("g","kg")=>Some(val/1000.0),
        ("c","f")=>Some(val*1.8+32.0), ("f","c")=>Some((val-32.0)/1.8),
        ("c","k")=>Some(val+273.15), ("k","c")=>Some(val-273.15),
        ("tb","gb")=>Some(val*1024.0), ("gb","tb")=>Some(val/1024.0),
        ("gb","mb")=>Some(val*1024.0), ("mb","gb")=>Some(val/1024.0),
        ("days","hr")=>Some(val*24.0), ("hr","days")=>Some(val/24.0),
        ("hr","min")=>Some(val*60.0), ("min","hr")=>Some(val/60.0),
        ("min","sec")=>Some(val*60.0), ("sec","min")=>Some(val/60.0),
        ("usd","inr")=>Some(val*USD_INR), ("inr","usd")=>Some(val/USD_INR),
        ("eur","inr")=>Some(val*EUR_INR), ("inr","eur")=>Some(val/EUR_INR),
        ("usd","eur")=>Some(val*(USD_INR/EUR_INR)), ("eur","usd")=>Some(val*(EUR_INR/USD_INR)),
        _ => None
    }?;
    Some(format!("{} {}", (res * 100.0).round() / 100.0, to_u))
}

// "twenty-one" -> "twenty one"; a minus between numbers (10-3, -5) stays a minus
fn word_hyphens(s: &str) -> String {
    let c: Vec<char> = s.chars().collect();
    c.iter().enumerate().map(|(i, &ch)| {
        let word = |j: Option<usize>| j.and_then(|j| c.get(j)).map_or(false, |x| x.is_alphabetic());
        if ch == '-' && word(i.checked_sub(1)) && word(Some(i + 1)) { ' ' } else { ch }
    }).collect()
}

// "add 2 and 3" -> "2 + 3", "subtract 3 from 10" -> "10 - 3"
fn sentence_forms(s: &str) -> String {
    let t = s.trim();
    if let Some(r) = t.strip_prefix("add ") { if let Some((a, b)) = r.split_once(" and ") { return format!("{} + {}", a, b); } }
    if let Some(r) = t.strip_prefix("subtract ") { if let Some((a, b)) = r.split_once(" from ") { return format!("{} - {}", b, a); } }
    t.to_string()
}

// "60 degrees", "60 deg", "60°" -> "(60*pi/180)", because sin/cos/tan work in radians
fn degrees(s: &str) -> String {
    let s = s.replace('°', " degrees ");
    let mut out = String::new();
    let mut rest = s.as_str();
    while let Some(p) = rest.find("deg") {
        let (before, after) = rest.split_at(p);
        let word_len = ["degrees", "degree", "deg"].iter().find(|w| after.starts_with(**w)).map_or(3, |w| w.len());
        let ends_word = after[word_len..].chars().next().map_or(true, |c| !c.is_alphanumeric());
        let num_end = before.trim_end().len();
        let num_start = before[..num_end].rfind(|c: char| !(c.is_ascii_digit() || c == '.')).map_or(0, |i| i + 1);
        if ends_word && num_start < num_end {
            out.push_str(&before[..num_start]);
            out.push_str(&format!("({}*pi/180)", &before[num_start..num_end]));
        } else {
            out.push_str(&rest[..p + word_len]);  // not "number degrees": keep as it is
        }
        rest = &after[word_len..];
    }
    out.push_str(rest);
    out
}

// "cos 60" -> "cos(60)" (meval needs the brackets); "cos (..)" and "cos(..)" stay as they are
fn wrap_arg(s: &str, f: &str) -> String {
    let mut out = String::new();
    let mut rest = s;
    while let Some(p) = rest.find(f) {
        let after = &rest[p + f.len()..];
        let arg = after.trim_start();
        let len: usize = arg.chars().take_while(|c| c.is_ascii_digit() || *c == '.').map(|c| c.len_utf8()).sum();
        out.push_str(&rest[..p + f.len()]);
        if len > 0 && arg.len() < after.len() {
            out.push_str(&format!("({})", &arg[..len]));
            rest = &arg[len..];
        } else {
            rest = after;
        }
    }
    out.push_str(rest);
    out
}

fn preprocess(input: &str) -> String {
    let mut s = words_to_numbers(&sentence_forms(&word_hyphens(&input.to_lowercase()).replace("?", "")))
        .replace("what is","").replace("whats","").replace("calculate","").replace("solve","")
        .replace("square root of ","sqrt ").replace("to the power of","^").replace("raised to","^")
        .replace("squared","^2").replace("cubed","^3").replace("percent","%").replace("% of","% *")
        .replace("half of","0.5 *").replace("double","2 *").replace("divided by","/")
        .replace("multiplied by","*").replace("plus","+").replace("add","+").replace("minus","-")
        .replace("subtract","-").replace("times","*").replace("over","/").replace("mod","#")
        .replace("×","*").replace("÷","/").replace("√","sqrt").replace("π","pi");
    s = degrees(&s);
    for f in ["sin", "cos", "tan"] { s = wrap_arg(&s, f); }
    while let Some(i) = s.find("sqrt ") {
        let rest = s[i+5..].trim_start();
        let len: usize = rest.chars().take_while(|c| c.is_ascii_digit() || *c=='.').map(|c| c.len_utf8()).sum();
        if len > 0 { s.replace_range(i..s.len()-rest.len()+len, &format!("sqrt({})", &rest[..len])); } else { break; }
    }
    while let Some(i) = s.find('!') {
        if i > 0 {
            let st = s[..i].rfind(|c: char| !c.is_ascii_digit()).map(|x| x+1).unwrap_or(0);
            if let Ok(n) = s[st..i].parse::<u64>() { if n <= 20 { s.replace_range(st..=i, &factorial(n).to_string()); continue; } }
        }
        break;
    }
    for op in [" + ", " - ", "+", "-"] {
        if let Some(p) = s.rfind(op) {
            let (l, r) = (s[..p].trim(), s[p+op.len()..].trim());
            if let Some(pct) = r.strip_suffix('%') { if !pct.contains('%') { return format!("({}) {} (({})*({})/100)", l, op.trim(), l, pct); } }
        }
    }
    s.replace("%", "/100")
}

fn eval_all(expr: &str) -> String {
    if let Some(c) = try_convert(expr) { return c; }
    for op in ["==", "!=", ">=", "<=", ">", "<"] {
        if let Some((l, r)) = expr.split_once(op) {
            if let (Ok(a), Ok(b)) = (meval::eval_str(&preprocess(l)), meval::eval_str(&preprocess(r))) {
                let ok = match op { "=="=>(a-b).abs()<1e-9, "!="=>(a-b).abs()>=1e-9, ">="=>a>=b, "<="=>a<=b, ">"=>a>b, "<"=>a<b, _=>false };
                return if ok { "true" } else { "false" }.to_string();
            }
        }
    }
    for op in ["<<", ">>", "&", "|"] {
        if let Some((l, r)) = expr.split_once(op) {
            if let (Ok(a), Ok(b)) = (meval::eval_str(&preprocess(l)), meval::eval_str(&preprocess(r))) {
                let (ai, bi) = (a as i64, b as i64);
                return match op { "<<"=>ai.wrapping_shl(bi as u32), ">>"=>ai.wrapping_shr(bi as u32), "&"=>ai&bi, "|"=>ai|bi, _=>0 }.to_string();
            }
        }
    }
    let p = preprocess(expr);
    if let Some(n) = int_eval(&p) { return n.to_string(); }
    match meval::eval_str(&p) {
        Ok(n) => format!("{}", (n * 10000.0).round() / 10000.0),
        Err(_) => "Err".to_string(),
    }
}

// Exact maths for whole numbers with + - * mod and brackets (floats lose digits after ~16).
// Returns None for anything else (decimals, /, ^, sqrt...) so meval handles it.
fn int_eval(s: &str) -> Option<i128> {
    let t: Vec<char> = s.chars().filter(|c| !c.is_whitespace()).collect();
    if t.is_empty() || t.iter().any(|c| !(c.is_ascii_digit() || "+-*#()".contains(*c))) { return None; }
    let mut i = 0;
    let v = int_sum(&t, &mut i)?;
    if i == t.len() { Some(v) } else { None }
}
fn int_sum(t: &[char], i: &mut usize) -> Option<i128> {
    let mut v = int_prod(t, i)?;
    while *i < t.len() && (t[*i] == '+' || t[*i] == '-') {
        let op = t[*i]; *i += 1;
        let r = int_prod(t, i)?;
        v = if op == '+' { v.checked_add(r)? } else { v.checked_sub(r)? };
    }
    Some(v)
}
fn int_prod(t: &[char], i: &mut usize) -> Option<i128> {
    let mut v = int_unary(t, i)?;
    while *i < t.len() && (t[*i] == '*' || t[*i] == '#') {
        let op = t[*i]; *i += 1;
        let r = int_unary(t, i)?;
        v = if op == '*' { v.checked_mul(r)? } else { v.checked_rem_euclid(r)? };
    }
    Some(v)
}
fn int_unary(t: &[char], i: &mut usize) -> Option<i128> {
    match t.get(*i)? {
        '-' => { *i += 1; int_unary(t, i)?.checked_neg() }
        '+' => { *i += 1; int_unary(t, i) }
        '(' => { *i += 1; let v = int_sum(t, i)?; if t.get(*i) == Some(&')') { *i += 1; Some(v) } else { None } }
        _ => {
            let st = *i;
            while *i < t.len() && t[*i].is_ascii_digit() { *i += 1; }
            if *i == st { None } else { t[st..*i].iter().collect::<String>().parse().ok() }
        }
    }
}

#[no_mangle]
pub extern "C" fn shape(_sp: u32, font_ref: u32, buf_ref: u32, _f: u32, _nf: u32) -> i32 {
    let font = Font::from_ref(font_ref);
    // read the typed text (dropping the buffer writes it back unchanged)
    let text: String = GlyphBuffer::from_ref(buf_ref).glyphs.iter().filter_map(|g| char::from_u32(g.codepoint)).collect();
    // normal shaping first, so every line looks like plain text (the old code skipped this)
    font.shape_with(buf_ref, "ot");
    let mut buffer = GlyphBuffer::from_ref(buf_ref);
    if let Some(expr) = text.strip_suffix('=') {
        let res = eval_all(expr);
        if res == "Err" || res == "NaN" { return 1; }  // not a sum: show nothing extra
        // the answer belongs to the "=" so the cursor and selection treat it as part of it
        let cluster = buffer.glyphs.last().map_or(0, |g| g.cluster);
        for ch in res.chars() {
            let gid = font.get_glyph(ch as u32, 0);
            buffer.glyphs.push(Glyph { codepoint: gid, x_advance: font.get_glyph_h_advance(gid), y_advance: 0, x_offset: 0, y_offset: 0, flags: 0, cluster });
        }
    }
    1
}
