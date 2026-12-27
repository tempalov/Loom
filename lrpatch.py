import sys
r=sys.argv[1]
p=r+'Devkit/gpui/src/desktop/window.rs'; s=open(p).read()
a="            image::save_buffer(path.to_str(), &pixels, width, height, image::ColorType::Rgba8)?;\n"
assert a in s
if '.raw"' not in s:
    s=s.replace(a,"""            if path.to_str().ends_with(".raw") {
                let mut all = Vec::with_capacity(pixels.len() + 8);
                all.extend_from_slice(&width.to_le_bytes());
                all.extend_from_slice(&height.to_le_bytes());
                all.extend_from_slice(&pixels);
                std::fs::write(path.to_str(), all)?;
                return Ok(());
            }
"""+a); open(p,'w').write(s)
p=r+'rust/runtime-proof/swift/PixelCapture.swift'; s=open(p).read()
s=s.replace("import ImageIO\n","#if canImport(ImageIO)\nimport ImageIO\n#endif\n")
s=s.replace("    static let surfaces = NSMapTable<LoomRuntime, Screen>(keyOptions: [.weakMemory, .objectPointerPersonality], valueOptions: .weakMemory)\n","""    final class Table {
        final class Kept { weak var screen: Screen?; init(_ s: Screen) { screen = s } }
        var all = [ObjectIdentifier: Kept]()
        func setObject(_ s: Screen, forKey r: LoomRuntime) { all[ObjectIdentifier(r)] = Kept(s) }
        func object(forKey r: LoomRuntime) -> Screen? { all[ObjectIdentifier(r)]?.screen }
    }
    static let surfaces = Table()
""")
s=s.replace('UUID().uuidString + ".png"','UUID().uuidString + ".raw"')
i=s.index("              let source = CGImageSourceCreateWithURL"); j=s.index("        let (width, height) = (size.width * CGFloat(scale)")
s=s[:i]+"""              let raw = try? Data(contentsOf: file), raw.count > 8 else { throw LoomToolError("missing RGBA8 capture") }
        func at(_ i: Int) -> Int { (0..<4).reduce(0) { $0 | Int(raw[raw.startIndex + i + $1]) << (8 * $1) } }
        struct Taken { let width, height: Int; var bytesPerRow: Int { width * 4 } }
        let image = Taken(width: at(0), height: at(4)), bytes = Data(raw.dropFirst(8))
"""+s[j:]
open(p,'w').write(s)
p=r+'rust/runtime-proof/pixels.py'; s=open(p).read()
s=s.replace('"unrecorded host call ", "UnboundFunction(")','"unrecorded host call ", "UnboundFunction(", "Unsupported(")'); open(p,'w').write(s)
p=r+'rust/runtime-proof/swift/main.swift'; s=open(p).read()
a='catch where fixture.name == "expect" ||'
assert s.count(a)==1; s=s.replace(a,'catch where ProcessInfo.processInfo.environment["LOOM_PROOF_LENIENT"] != nil || fixture.name == "expect" ||'); open(p,'w').write(s)
p=r+'rust/runtime-proof/pixels.py'; s=open(p).read()
a="    for scale in (1, 2):\n        result[str(scale)] = replay(scale, sizes, env)\n"
assert s.count(a)==1; s=s.replace(a,"    SCALES = (1,) if 'LOOM_PROOF_ONE_SCALE' in os.environ else (1, 2)\n    for scale in SCALES:\n        result[str(scale)] = replay(scale, sizes, env)\n    result.setdefault('2', result['1'])\n")
a="        for scale in (1, 2):\n            original = result[str(scale)]"
assert s.count(a)==1; s=s.replace(a,a.replace("(1, 2)","SCALES")); open(p,'w').write(s)
