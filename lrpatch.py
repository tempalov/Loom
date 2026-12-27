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
p=r+'rust/runtime-proof/swift/PixelCapture.swift'; s=open(p).read()
def change(a,b,n=1):
    global s
    assert s.count(a)==n,(a,s.count(a)); s=s.replace(a,b)
change("static var scale = 0, time = 0.0","static var scale = 0, time = 0.0, real = 0.0")
change("        scale = factor\n",'        scale = factor\n        real = ProcessInfo.processInfo.environment["LOOM_PROOF_FRACTION"] == nil ? Double(factor) : factor == 1 ? 1.25 : 1.5\n')
change("* Double(factor), PixelCapture.time","* PixelCapture.real, PixelCapture.time")
change("Float(size.height), Float(scale), {","Float(size.height), Float(real), {")
change("s == Float(PixelCapture.scale)","s == Float(PixelCapture.real)")
change("paintedScale == Float(scale)","paintedScale == Float(real)")
change("size.width * CGFloat(scale), size.height * CGFloat(scale)","size.width * CGFloat(real), size.height * CGFloat(real)")
open(p,'w').write(s)
p=r+'rust/runtime-proof/native/main.rs'; s=open(p).read()
change('.ok_or("invalid scale")?;\n','.ok_or("invalid scale")?;\n    let real = if std::env::var_os("LOOM_PROOF_FRACTION").is_none() { f64::from(scale) } else if scale == 1 { 1.25 } else { 1.5 };\n')
change("Capture::open(1., 1., scale as f32)","Capture::open(1., 1., real as f32)")
change("DesktopMeasurer::new(scale.into())","DesktopMeasurer::new(real)")
change("        scale.into(),\n        &mut measure","        real,\n        &mut measure")
change("size.height as f32, scale as f32, background","size.height as f32, real as f32, background")
change("points * f64::from(scale)","points * real")
open(p,'w').write(s)
