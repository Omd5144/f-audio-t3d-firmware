#!/usr/bin/env python3
"""Parse F.Audio .npg firmware packages (RFPG / VER2, 128-byte header variant).
Same entry table + CZip format as .pkf (see ../f-audio-pkf/PKF_FORMAT.md),
but header is 128 bytes: count at 0x1C, brand at 0x20, model at 0x60.
Usage: python3 npg_parse.py FILE.npg [--list] [--extract-dir DIR] [--entry NAME]
"""
import argparse, os, struct, sys, zlib

MAGIC = b"RFPG"
CZIP_MAGIC = b"CZip1.00"

def parse_header(d):
    if d[:4] != MAGIC:
        raise ValueError("bad magic %r" % d[:4])
    table_off, total_size, unk_0c = struct.unpack_from("<III", d, 4)
    ver = d[0x10:0x14]
    version = struct.unpack_from("<I", d, 0x14)[0]
    date = struct.unpack_from("<I", d, 0x18)[0]
    count = struct.unpack_from("<I", d, 0x1C)[0]
    brand = d[0x20:0x40].decode("utf-16le", errors="replace").split("\x00")[0]
    model = d[0x60:0x80].decode("utf-16le", errors="replace").split("\x00")[0]
    return {"table_off": table_off, "total_size": total_size, "unk_0c": unk_0c,
            "ver": ver, "version": version, "date": date, "count": count,
            "brand": brand, "model": model}

def parse_entries(d, hdr):
    recs = []
    for i in range(hdr["count"]):
        off = hdr["table_off"] + i * 24
        size, b, c, namelen, nameoff, dataoff = struct.unpack_from("<IIIIII", d, off)
        raw = d[nameoff:nameoff + namelen * 2]
        name = raw.decode("utf-16le", errors="replace").rstrip("\x00")
        recs.append({"i": i, "size": size, "b": b, "c": c, "namelen": namelen,
                     "nameoff": nameoff, "off": dataoff, "name": name})
    return recs

def czip_decompress(blob):
    if blob[:8] != CZIP_MAGIC:
        raise ValueError("not a CZip entry")
    unc_len = struct.unpack_from("<I", blob, 8)[0]
    plain = zlib.decompressobj(-15).decompress(blob[12:-4])
    crc = struct.unpack_from("<I", blob, len(blob)-4)[0]
    ok_crc = (crc == (zlib.crc32(plain) ^ 0xFFFFFFFF))
    return plain, unc_len, ok_crc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--extract-dir")
    ap.add_argument("--entry")
    args = ap.parse_args()
    d = open(args.file, "rb").read()
    hdr = parse_header(d)
    print("header:", hdr, "file len:", len(d))
    recs = parse_entries(d, hdr)
    # monotonicity of data offsets
    offs = [r["off"] for r in recs]
    print("data offsets monotonic increasing:", all(offs[i] < offs[i+1] for i in range(len(offs)-1)))
    # stored size by gap
    srt = sorted(recs, key=lambda r: r["off"])
    gaps = {}
    for j, r in enumerate(srt):
        end = srt[j+1]["off"] if j+1 < len(srt) else len(d)
        gaps[r["i"]] = end - r["off"]
    if args.list:
        for r in recs:
            print(f"{r['i']:3d} {r['name']:28s} field0={r['size']:8d} gap={gaps[r['i']]:8d} off=0x{r['off']:06x} czip={d[r['off']:r['off']+8]==CZIP_MAGIC}")
        return
    if args.extract_dir:
        os.makedirs(args.extract_dir, exist_ok=True)
        n_ok = n_czip = n_raw = 0
        for r in recs:
            blob = d[r["off"]:r["off"]+gaps[r["i"]]]
            out = None
            if blob[:8] == CZIP_MAGIC:
                plain, unc_len, ok_crc = czip_decompress(blob)
                assert len(plain) == unc_len, (r["name"], len(plain), unc_len)
                assert ok_crc, r["name"]
                out = plain; n_czip += 1; n_ok += 1
            else:
                out = blob; n_raw += 1
            fn = r["name"].replace("\\", "_")
            open(os.path.join(args.extract_dir, fn), "wb").write(out)
        print(f"extracted {len(recs)} entries: {n_czip} CZip (all CRC-verified), {n_raw} raw")
        return
    if args.entry:
        for r in recs:
            if r["name"] == args.entry:
                blob = d[r["off"]:r["off"]+gaps[r["i"]]]
                if blob[:8] == CZIP_MAGIC:
                    plain, unc_len, ok_crc = czip_decompress(blob)
                    sys.stdout.buffer.write(plain)
                else:
                    sys.stdout.buffer.write(blob)
                return
        raise SystemExit("entry not found: " + args.entry)

if __name__ == "__main__":
    main()
