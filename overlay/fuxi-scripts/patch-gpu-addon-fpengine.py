#!/usr/bin/env python3
"""Patch Mrioosts build-fuxi-gpu-addon.py to add fpengine support (old + 2026-12-20 layout)."""
import sys
path = sys.argv[1]
src = open(path).read()
if '--fpengine-bin' in src:
    print("OK: build-fuxi-gpu-addon.py already has fpengine support"); sys.exit(0)

old_arg = """parser.add_argument('--anisetted-bin', type=Path, default=None, help='Prebuilt arm64e fuxi-anisetted binary (Redwood pure C++20 apple-auth)')"""
if old_arg in src and "'--fp-engines-dir'" not in src:
    new_arg = old_arg + """
    parser.add_argument('--fpengine-bin', type=Path, default=None, help='Optional prebuilt arm64 fuxi-fpengine binary (FairPlay/CoreADI signing engine)')
    parser.add_argument('--fp-engines-dir', type=Path, default=None, help='Optional directory containing libCoreADI.so / libstoreapi.so / libCoreFP.so / libCoreLSKD.so')"""
    src = src.replace(old_arg, new_arg, 1)
elif "parser.add_argument('--sapd-bin'" in src:
    lines = src.split("\n"); out = []; done = False
    for ln in lines:
        out.append(ln)
        if (not done) and "parser.add_argument('--sapd-bin'" in ln:
            out.append("    parser.add_argument('--fpengine-bin', type=Path, default=None, help='Optional prebuilt arm64 fuxi-fpengine binary (FairPlay/CoreADI signing engine)')")
            done = True
    if not done:
        print("FAIL: cannot locate --sapd-bin argparse"); sys.exit(1)
    src = "\n".join(out)
else:
    print("FAIL: cannot locate anisetted-bin / sapd-bin argparse"); sys.exit(1)

old_cmd = """if args.anisetted_bin is not None:
                appleid_cmd += ['--anisetted-bin', str(args.anisetted_bin)]
            subprocess.run(appleid_cmd, cwd=device, check=True)"""
new_cmd = """if args.anisetted_bin is not None:
                appleid_cmd += ['--anisetted-bin', str(args.anisetted_bin)]
            if args.fpengine_bin is not None:
                appleid_cmd += ['--fpengine-bin', str(args.fpengine_bin)]
            subprocess.run(appleid_cmd, cwd=device, check=True)"""
if old_cmd in src:
    src = src.replace(old_cmd, new_cmd, 1)
else:
    anchor = "subprocess.run(appleid_cmd, cwd=device, check=True)"
    if anchor not in src:
        print("FAIL: cannot locate appleid_cmd subprocess.run block"); sys.exit(1)
    # insert fpengine forwarding right before subprocess.run (inside the same indent level as surrounding ifs)
    idx = src.index(anchor)
    line_start = src.rfind("\n", 0, idx) + 1
    indent = src[line_start:idx]
    ins = (indent + "if args.fpengine_bin is not None:\n" +
           indent + "    appleid_cmd += ['--fpengine-bin', str(args.fpengine_bin)]\n")
    src = src[:line_start] + ins + src[line_start:]
open(path, "w").write(src)
print("OK: build-fuxi-gpu-addon.py patched with fpengine support")
