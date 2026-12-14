#!/usr/bin/env python3
"""Fake adbd: capture the RSA public key an adb *client* sends during auth.

adb handshake: server sends AUTH TOKEN, client replies AUTH SIGNATURE (which
we reject by answering TOKEN again), client finally sends AUTH RSAPUBLICKEY
whose payload is "<base64-key> <comment>" — the same format adb_keys uses.
"""
import os
import socket
import struct
import sys
import time

A_AUTH = 0x48545541  # MKID('A','U','T','H') -> wire bytes spell "AUTH"
T_TOKEN, T_SIG, T_PUB = 1, 2, 3
OUT = sys.argv[1] if len(sys.argv) > 1 else "adbkey.pub"
LISTEN = ("127.0.0.1", 29000)


def msg(cmd, arg0, arg1, payload):
    csum = sum(payload) & 0xFFFFFFFF
    return struct.pack("<6I", cmd, arg0, arg1, len(payload), csum,
                       cmd ^ 0xFFFFFFFF) + payload


def recv_msg(conn):
    hdr = b""
    while len(hdr) < 24:
        b = conn.recv(24 - len(hdr))
        if not b:
            return None
        hdr += b
    cmd, arg0, arg1, dlen, csum, magic = struct.unpack("<6I", hdr)
    if magic != (cmd ^ 0xFFFFFFFF):
        return None
    payload = b""
    while len(payload) < dlen:
        b = conn.recv(dlen - len(payload))
        if not b:
            return None
        payload += b
    return cmd, arg0, arg1, payload


def main():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(LISTEN)
    srv.listen(8)
    print(f"[*] fake adbd on {LISTEN[0]}:{LISTEN[1]} -> {OUT}", flush=True)
    while True:
        conn, addr = srv.accept()
        print(f"[*] conn from {addr}", flush=True)
        conn.settimeout(15)
        try:
            # adb over TCP: the device (us) must speak first — the client
            # waits for an AUTH TOKEN before it says anything.
            conn.sendall(msg(A_AUTH, T_TOKEN, 0, os.urandom(20)))
            deadline = time.time() + 30
            while time.time() < deadline:
                m = recv_msg(conn)
                if not m:
                    break
                cmd, arg0, _, payload = m
                if cmd != A_AUTH:
                    continue
                if arg0 == T_SIG:
                    conn.sendall(msg(A_AUTH, T_TOKEN, 0, os.urandom(20)))
                elif arg0 == T_PUB:
                    key = payload.rstrip(b"\x00").decode(errors="replace")
                    with open(OUT, "w") as f:
                        f.write(key + "\n")
                    print(f"[+] PUBKEY captured -> {OUT}", flush=True)
                    return
        except socket.timeout:
            print("[-] conn timeout", flush=True)
        finally:
            conn.close()


if __name__ == "__main__":
    main()
