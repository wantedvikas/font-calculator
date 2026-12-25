// Shapes each stdin line with CoreText (the shaper inside Safari, TextEdit, Pages, Notes)
// and prints the glyph names it draws. Run: swift coretext.swift Hisaab.ttf < lines.txt
import CoreText
import Foundation

let url = URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL
let desc = (CTFontManagerCreateFontDescriptorsFromURL(url) as! [CTFontDescriptor])[0]
let font = CTFontCreateWithFontDescriptor(desc, 40, nil)
let cg = CTFontCopyGraphicsFont(font, nil)

while let line = readLine() {
    let attr = NSAttributedString(string: line, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font])
    let ctLine = CTLineCreateWithAttributedString(attr)
    var names: [String] = []
    for run in CTLineGetGlyphRuns(ctLine) as! [CTRun] {
        var glyphs = [CGGlyph](repeating: 0, count: CTRunGetGlyphCount(run))
        CTRunGetGlyphs(run, CFRange(location: 0, length: 0), &glyphs)
        for g in glyphs { names.append((cg.name(for: g) as String?) ?? "?") }
    }
    print(names.joined(separator: " "))
}
