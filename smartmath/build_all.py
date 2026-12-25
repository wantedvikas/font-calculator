import subprocess
from fontTools.ttLib import TTFont, newTable


# the shaper source lives in src/lib.rs (edit it there)

# Currency: the font's code cannot reach the internet, so bake in the latest rates on every build.
# Source: Frankfurter (European Central Bank reference rates, updated each working day).
import json, urllib.request
try:
    with urllib.request.urlopen("https://api.frankfurter.dev/v1/latest?base=USD&symbols=INR,EUR", timeout=15) as r:
        data = json.load(r)
    usd_inr = float(data["rates"]["INR"])
    eur_inr = usd_inr / float(data["rates"]["EUR"])
    with open("src/rates.rs", "w") as f:
        f.write(f'// written by build_all.py, ECB rates of {data["date"]}\n'
                f"pub const USD_INR: f64 = {usd_inr};\npub const EUR_INR: f64 = {eur_inr:.4f};\n"
                f'pub const RATES_DATE: &str = "{data["date"]}";\n')
    print(f"Rates of {data['date']}: 1 USD = {usd_inr} INR, 1 EUR = {eur_inr:.2f} INR")
except Exception as e:  # offline: keep the rates from the last good build
    print("Could not fetch rates, keeping the old ones:", e)

subprocess.run(["cargo", "build", "--target", "wasm32-unknown-unknown", "--release"], check=True)

# Base font: Outfit (SIL Open Font License, see Outfit-OFL.txt), free to share; Arial's license does not allow that
font = TTFont("Outfit-Regular.ttf")
name = font["name"]
for rec in list(name.names):
    if rec.nameID in (16, 17, 21, 22, 25):
        name.removeNames(nameID=rec.nameID)
for nid, val in {1: "SmartMath", 2: "Regular", 3: "SmartMath-Regular-1.0", 4: "SmartMath Regular",
                 6: "SmartMath-Regular", 5: "Version 1.0; based on Outfit (OFL)"}.items():
    name.setName(val, nid, 3, 1, 0x409)
    name.setName(val, nid, 1, 0, 0)
with open("target/wasm32-unknown-unknown/release/math_font.wasm", "rb") as f:
    wasm_table = newTable("Wasm")
    wasm_table.data = f.read()
    font["Wasm"] = wasm_table
font.save("SmartMathFont.ttf")
print("Done! SmartMathFont.ttf updated with unit conversions.")
