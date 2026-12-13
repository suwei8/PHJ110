#!/usr/bin/env python3
"""Extract partitions from an Android A/B OTA payload.bin (full-OTA REPLACE ops).

Usage:
  python scripts/ozip_extract.py list  <payload.bin>
  python scripts/ozip_extract.py extract <payload.bin> <partition> <out.img>

Supports op types: REPLACE(0), REPLACE_BZ(1), ZERO(6), REPLACE_XZ(8).
Block size is fixed at 4096 (update_engine).
"""
import bz2
import lzma
import struct
import sys

BLOCK = 4096


def read_varint(buf, pos):
    shift = 0
    res = 0
    while True:
        b = buf[pos]
        pos += 1
        res |= (b & 0x7F) << shift
        if not (b & 0x80):
            return res, pos
        shift += 7


def parse_msg(buf):
    """Return dict field_number -> list of values (bytes for wire 2, int otherwise)."""
    out = {}
    pos = 0
    n = len(buf)
    while pos < n:
        tag, pos = read_varint(buf, pos)
        fnum, wire = tag >> 3, tag & 7
        if wire == 0:
            val, pos = read_varint(buf, pos)
        elif wire == 2:
            ln, pos = read_varint(buf, pos)
            val = buf[pos:pos + ln]
            pos += ln
        elif wire == 5:
            val = buf[pos:pos + 4]
            pos += 4
        elif wire == 1:
            val = buf[pos:pos + 8]
            pos += 8
        else:
            raise ValueError("bad wire type %d" % wire)
        out.setdefault(fnum, []).append(val)
    return out


def load_header(f):
    f.seek(0)
    hdr = f.read(24)
    if hdr[:4] != b"CrAU":
        raise ValueError("not a payload (magic %r)" % hdr[:4])
    version, = struct.unpack(">Q", hdr[4:12])
    manifest_size, = struct.unpack(">Q", hdr[12:20])
    meta_sig_size = 0
    if version >= 2:
        meta_sig_size, = struct.unpack(">I", hdr[20:24])
    manifest = f.read(manifest_size)
    data_start = 24 + manifest_size + meta_sig_size
    return version, manifest, data_start


def get_partitions(manifest):
    m = parse_msg(manifest)
    parts = []
    for raw in m.get(13, []):
        p = parse_msg(raw)
        name = p[1][0].decode()
        size = 0
        if 7 in p:
            info = parse_msg(p[7][0])
            if 1 in info:
                size = info[1][0]
        ops = []
        for opraw in p.get(8, []):
            op = parse_msg(opraw)
            dst = [(parse_msg(e)[1][0], parse_msg(e)[2][0]) for e in op.get(6, [])]
            dst_length = op.get(7, [0])[0]
            if not dst_length:
                dst_length = sum(n for _, n in dst) * BLOCK
            ops.append({
                "type": op[1][0],
                "data_offset": op.get(2, [0])[0],
                "data_length": op.get(3, [0])[0],
                "dst": dst,
                "dst_length": dst_length,
            })
        parts.append({"name": name, "size": size, "ops": ops})
    return parts


def extract(f, part, data_start, out_path):
    with open(out_path, "wb") as out:
        f.seek(data_start)
        for op in part["ops"]:
            t = op["type"]
            if t == 6:  # ZERO
                data = b"\0" * op["dst_length"]
            else:
                f.seek(data_start + op["data_offset"])
                raw = f.read(op["data_length"])
                if t == 0:
                    data = raw
                elif t == 1:
                    data = bz2.decompress(raw)
                elif t == 8:
                    data = lzma.decompress(raw)
                else:
                    raise ValueError("unsupported op type %d" % t)
            if len(data) != op["dst_length"]:
                raise ValueError("size mismatch %d != %d" % (len(data), op["dst_length"]))
            pos = 0
            for start_block, num_blocks in op["dst"]:
                size = num_blocks * BLOCK
                out.seek(start_block * BLOCK)
                out.write(data[pos:pos + size])
                pos += size


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(1)
    cmd = sys.argv[1]
    path = sys.argv[2]
    with open(path, "rb") as f:
        version, manifest, data_start = load_header(f)
        parts = get_partitions(manifest)
        if cmd == "list":
            print("payload version %d, partitions %d" % (version, len(parts)))
            for p in parts:
                types = sorted({op["type"] for op in p["ops"]})
                print("%-16s size=%-12d ops=%-4d types=%s" % (p["name"], p["size"], len(p["ops"]), types))
        elif cmd == "extract":
            name, out = sys.argv[3], sys.argv[4]
            part = next((p for p in parts if p["name"] == name), None)
            if not part:
                raise SystemExit("no such partition: " + name)
            extract(f, part, data_start, out)
            print("extracted %s -> %s (%d bytes)" % (name, out, part["size"]))
        else:
            raise SystemExit("unknown command " + cmd)


if __name__ == "__main__":
    main()
