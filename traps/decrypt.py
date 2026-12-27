#!/usr/bin/env python3
"""Balikin file .tg_locked  ->  asli.  Pemakaian: python3 decrypt.py <folder> <key_hex>"""
import os, sys

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    key = bytes.fromhex(sys.argv[2])
    n = 0
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith(".tg_locked"):
                continue
            p = os.path.join(d, f)
            b = bytearray(open(p, "rb").read())
            for i in range(len(b)):
                b[i] ^= key[i % len(key)]
            open(p[:-len(".tg_locked")], "wb").write(b)
            os.remove(p)
            n += 1
    print("decrypted", n)

if __name__ == "__main__":
    main()
