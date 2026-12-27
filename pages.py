"""Prepare named Telegram pages, replay them, compare every pixel and keep the pictures that differ."""
import argparse, json, os, struct, subprocess, sys, zlib
from collections import Counter
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("loom", type=Path); ap.add_argument("telegram", type=Path); ap.add_argument("base", type=Path)
ap.add_argument("swift", type=Path); ap.add_argument("session", type=Path); ap.add_argument("native", type=Path)
ap.add_argument("pages"); ap.add_argument("--catalog"); ap.add_argument("--stage", default="all"); ap.add_argument("--keep", type=int, default=6)
ap.add_argument("--dump", default="")
ap.add_argument("--timeout", default="1500")
args = ap.parse_args()
for n in ("loom", "telegram", "base", "swift", "session", "native"): setattr(args, n, getattr(args, n).resolve())
os.environ.update(TZ="UTC", LC_ALL="C")
proof = args.loom / "rust/runtime-proof"; sys.path.insert(0, str(proof))
import corpus, pixels
variant = os.environ.get("PAGES_VARIANT", "")
FRAMES = "loom proof frames"
def shown(bundle, env):
    """Yield the event and the display of every checkpoint of the recorded script."""
    from theme_names import packet
    import io
    hosts = bundle / "explore-hosts"; hosts.write_bytes(b"")
    done = subprocess.run([args.swift, "project", bundle, hosts], capture_output=True, timeout=240, env=env, check=True)
    hosts.unlink(); stream = io.BytesIO(done.stdout)
    while stream.tell() < len(done.stdout):
        core = packet(stream); size = struct.unpack("<I", core[1:5])[0]
        yield core[5:5 + size].decode(), packet(stream)
def vary(path, bundle, env):
    import base64
    file = bundle / "script.json"; plan = json.loads(file.read_text()); tests = bundle / "page.test.loom"
    points = shown(bundle, env); scripts = []
    waits = lambda *at: [dict(op="fixture", index=i, source=FRAMES) for i in at]
    text = tests.read_text() if tests.is_file() else ""
    text += '\ntest "%s" {\n    advance(30)\n    advance(90)\n    advance(200)\n    advance(500)\n}\n' % FRAMES
    known = set()
    for script in plan["scripts"]:
        events = [next(points) for _ in range(1 + len(script["steps"]))]
        if variant == "anim":
            steps = waits(1)
            for step, (event, _) in zip(script["steps"], events[1:]):
                if event == "observe": continue
                steps.append(step)
                if event not in ("advance", "frame", "idle"): steps += waits(0, 1, 2)
            if len(steps) > 1: scripts.append(dict(script, steps=steps))
        elif script["name"] == script["scenario"]:
            mocks = [s for s in script["steps"] if s["op"] in ("mock", "update")]
            fields = {}
            for line in events[len(mocks)][1].splitlines():
                cell = line.split(b"\t", 3)
                if len(cell) == 4: fields.setdefault(cell[1], {})[cell[2]] = cell[3]
            ids = {}
            for one in fields.values():
                try: name = base64.b64decode(one.get(b"id", b"s")[1:]).decode()
                except ValueError: continue
                if name and one.get(b"hidden") != b"t" and name.isascii() and name.isprintable() and not set(name) & set('"\\'):
                    ids.setdefault(name, []).append(b"access.role" in one)
            order = sorted((n for n in ids if len(ids[n]) == 1 and n not in known), key=lambda n: not ids[n][0])
            for name in order[:8 if not known else 5]:
                known.add(name); text += 'test "tap %s" {\n    tap("%s")\n}\n' % (name, name)
                tap = dict(op="fixture", index=0, source="tap " + name)
                scripts.append(dict(name=script["name"] + " tap " + name, scenario=script["scenario"], steps=mocks + [tap] + waits(0, 1, 2, 3) + [tap] + waits(1, 3)))
    total = 0; kept = []
    for script in scripts:
        total += 1 + len(script["steps"])
        if total > 1600: break
        kept.append(script)
    if not kept: raise ValueError("nothing to do")
    plan["scripts"] = kept; tests.write_text(text); file.write_text(json.dumps(plan))
    (bundle / "steps").write_text(str(sum(1 + len(s["steps"]) for s in kept)))
def labels(bundle):
    result = []
    for script in json.loads((bundle / "script.json").read_text())["scripts"]:
        result += [script["name"] + ": open"] + [f"{script['name']}: {i + 1} {s.get('source') or s['op']} {s.get('index', '')}" for i, s in enumerate(script["steps"])]
    return result
names = args.pages.split(","); base = args.base; manifest = base / "results.jsonl"
if args.stage in ("all", "prepare"):
    base.mkdir(parents=True, exist_ok=True)
    found = corpus.telegram(args.telegram, base / "telegram"); rows = []
    at, of = map(int, os.environ["PAGES_SHARD"].split("/"))
    for i, path in enumerate(found[at::of]):
        name = path.stem
        env = dict(os.environ, LOOM_PROOF_PROFILE=str(base / "telegram/profile")); bundle = base / "bundles" / str(i)
        row = dict(page=str(path), bundle=str(bundle), recorded=False, same=False)
        try:
            corpus.prepare_fixture(args.swift, path, bundle, env, base); vary(path, bundle, env); row["recorded"] = True
        except StopIteration: row["error"] = "short recording"
        except Exception as e:
            row["error"] = str(e) + " " + str(getattr(e, "stderr", ""))[-600:]; print(name, row["error"])
        rows.append(row); print(name, (bundle / "steps").read_text() if row["recorded"] else "not recorded", flush=True)
    manifest.write_text("".join(json.dumps(r) + "\n" for r in rows))
    subprocess.run([sys.executable, "-B", proof / "replay.py", "--manifest", manifest, "--swift", args.swift, "--rust", args.session, "--prepare-only"])
    subprocess.run([sys.executable, "-B", proof / "replay.py", "--manifest", manifest, "--swift", args.swift, "--rust", args.session, "--prepared"])
if args.stage == "prepare": sys.exit(0)

def png(path, w, h, rgba):
    raw = b"".join(b"\0" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

def compare(left, right, steps, scale, sizes, signature=b"LPX1"):
    varied, unbound, first, seen, kept = 0, set(), None, [], 0
    for step in range(steps):
        frames, slots = [], []
        for side, stream in (("Swift", left), ("Rust", right)):
            absent, header = pixels.frame_header(stream, side, step)
            w, h = pixels.dimensions(header, signature, step, scale, side)
            frames.append((w, h, pixels.read(stream, w * h * 4, side, step))); slots.append(absent)
        (w, h, a), (rw, rh, b) = frames
        if scale == 1: sizes.append((w, h))
        if slots[0] != slots[1]:
            print(f"  {scale}x step {step}: hosted slots Swift-Rust {dict(slots[0] - slots[1])} Rust-Swift {dict(slots[1] - slots[0])}", flush=True)
        unbound.update(slots[0])
        if (w, h) != (rw, rh):
            first = first or dict(status="different", step=step, swiftSize=(w, h), rustSize=(rw, rh)); continue
        varied += a.count(a[:4]) != w * h
        if args.dump and scale == 1 and int(args.dump.split("-")[0]) <= step <= int(args.dump.split("-")[1]):
            for side, data in (("swift", a), ("rust", b)): png(base / f"pictures/dump-{compare.name}-{scale}x-{step:04}-{side}.png", w, h, data)
        if a == b: continue
        x0, y0, x1, y1, count, most, at = w, h, -1, -1, 0, 0, None
        for y in range(h):
            ra, rb = a[y * w * 4:(y + 1) * w * 4], b[y * w * 4:(y + 1) * w * 4]
            if ra == rb: continue
            for x in range(w):
                p, q = ra[x * 4:x * 4 + 4], rb[x * 4:x * 4 + 4]
                if p != q:
                    count += 1; most = max(most, *(abs(m - n) for m, n in zip(p, q))); at = at or (x, y, list(p), list(q))
                    x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
        seen.append((step, count, most, (x0, y0, x1, y1)))
        if first is None: first = dict(status="different", step=step, x=at[0], y=at[1], swiftRGBA=at[2], rustRGBA=at[3])
        if kept < args.keep and (kept == 0 or count > 1.5 * compare.last):
            kept += 1; compare.last = count
            for side, data in (("swift", a), ("rust", b)): png(base / f"pictures/{compare.name}-{scale}x-{step:04}-{side}.png", w, h, data)
        if len(seen) <= 12: print(f"  {scale}x step {step}: {count} pixels, most {most}, box {x0},{y0}..{x1},{y1}, first {at} | {compare.labels[step]}", flush=True)
    extra = bool(left.read(1) or right.read(1))
    print(f"  {scale}x: {len(seen)} of {steps} steps differ, {sum(s[1] for s in seen)} pixels, extra {extra}, steps {[s[0] for s in seen][:60]}", flush=True)
    (base / f"differences-{compare.name}-{scale}x.json").write_text(json.dumps(seen))
    if first: return first
    result = dict(status="equal", steps=steps, nonuniformFrames=varied)
    if unbound: result["unboundMedia"] = sorted(unbound)
    return result
pixels.compare = compare; (base / "pictures").mkdir(exist_ok=True)
if not args.catalog:
    import theme_names, zlib as z
    catalog = base / "catalog"; wanted = set(theme_names.requested(manifest))
    import gzip, re
    for row in map(json.loads, manifest.read_text().splitlines()):
        p = Path(row["bundle"]); q = p.parent.parent / "projection" / p.name / "steps.gz"
        if q.is_file():
            data = gzip.decompress(q.read_bytes())
            for key in {m.decode() for m in re.findall(rb"(?<![\w-])(p\w+-\w+)-[nd](?![\w-])", data)}: wanted |= {f"avatarPattern:{mode}:300:{key}" for mode in "nd"}
    try:
        import picture_requests
        for row in map(json.loads, manifest.read_text().splitlines()):
            if row["recorded"]:
                asked = picture_requests.page_requests(row, base); wanted |= {r["name"] for r in asked["requests"]}.union(asked["inline"])
    except Exception as e: print("picture_requests:", repr(e), flush=True)
    wanted = sorted(w for w in wanted if len(w.encode()) < 120); print("stand-in pictures:", wanted, flush=True)
    for mode in ("day", "night"):
        (catalog / mode).mkdir(parents=True, exist_ok=True)
        for name in wanted:
            seed = z.crc32((mode + name).encode()); side = 48; data = bytearray()
            for y in range(side):
                for x in range(side):
                    d = ((x - 23.5) ** 2 + (y - 23.5) ** 2) ** .5; a = max(0, min(1, 21.5 - d)) * (1 if d > 9 else .55)
                    c = [(seed >> k & 255) * (.5 + x / 96) for k in (0, 8, 16)]
                    data += bytes([int(v * a) for v in c] + [int(255 * a)])
            (catalog / mode / name.encode().hex()).write_bytes(struct.pack("<4sIId", b"LPIB", side, side, 2.0) + data)
    args.catalog = catalog
if args.catalog: os.environ["LOOM_PROOF_PICTURE_CATALOG"] = str(Path(args.catalog).resolve())
for row in map(json.loads, manifest.read_text().splitlines()):
    compare.name = Path(row["page"]).stem
    if not row["recorded"]: continue
    print(compare.name, flush=True); compare.labels = labels(Path(row["bundle"]))
    result = pixels.page(row, args.swift, args.native, int(args.timeout), base, None)
    print(json.dumps(result, ensure_ascii=False)[:3000], flush=True)
