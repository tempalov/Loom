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
def old():
    global s
    s=open(p).read()
    exec(BODY, globals())
BODY='s=s.replace("import ImageIO\\n","#if canImport(ImageIO)\\nimport ImageIO\\n#endif\\n")\ns=s.replace("    static let surfaces = NSMapTable<LoomRuntime, Screen>(keyOptions: [.weakMemory, .objectPointerPersonality], valueOptions: .weakMemory)\\n","""    final class Table {\n        final class Kept { weak var screen: Screen?; init(_ s: Screen) { screen = s } }\n        var all = [ObjectIdentifier: Kept]()\n        func setObject(_ s: Screen, forKey r: LoomRuntime) { all[ObjectIdentifier(r)] = Kept(s) }\n        func object(forKey r: LoomRuntime) -> Screen? { all[ObjectIdentifier(r)]?.screen }\n    }\n    static let surfaces = Table()\n""")\ns=s.replace(\'UUID().uuidString + ".png"\',\'UUID().uuidString + ".raw"\')\ni=s.index("              let source = CGImageSourceCreateWithURL"); j=s.index("        let (width, height) = (size.width * CGFloat(scale)")\ns=s[:i]+"""              let raw = try? Data(contentsOf: file), raw.count > 8 else { throw LoomToolError("missing RGBA8 capture") }\n        func at(_ i: Int) -> Int { (0..<4).reduce(0) { $0 | Int(raw[raw.startIndex + i + $1]) << (8 * $1) } }\n        struct Taken { let width, height: Int; var bytesPerRow: Int { width * 4 } }\n        let image = Taken(width: at(0), height: at(4)), bytes = Data(raw.dropFirst(8))\n"""+s[j:]\nopen(p,\'w\').write(s)\n'
p=r+'rust/runtime-proof/swift/PixelCapture.swift'
if '              let source = CGImageSourceCreateWithURL' in open(p).read(): old()
p=r+'rust/runtime-proof/pixels.py'; s=open(p).read()
s=s.replace('"unrecorded host call ", "UnboundFunction(")','"unrecorded host call ", "UnboundFunction(", "Unsupported(")'); open(p,'w').write(s)
