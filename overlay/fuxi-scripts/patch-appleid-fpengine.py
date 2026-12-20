#!/usr/bin/env python3
"""Patch Mrioosts build-appleid-userspace.py to add fpengine support (old + 2026-12-20 layout)."""
import sys
path = sys.argv[1]
src = open(path).read()
if '--fpengine-bin' in src:
    print("OK: build-appleid-userspace.py already has fpengine support"); sys.exit(0)

old_arg = """parser.add_argument('--anisetted-bin', type=Path, default=None, help='Prebuilt arm64e fuxi-anisetted executable (Redwood pure C++20 apple-auth)')"""
if "parser.add_argument('--sapd-bin'" in src:
    lines = src.split("\n"); out = []; done = False
    for ln in lines:
        out.append(ln)
        if (not done) and "parser.add_argument('--sapd-bin'" in ln:
            out.append("    parser.add_argument('--fpengine-bin', type=Path, default=None, help='Optional prebuilt arm64 fuxi-fpengine executable (FairPlay/CoreADI signing engine)')")
            done = True
    if not done:
        print("FAIL: cannot locate --sapd-bin argparse"); sys.exit(1)
    src = "\n".join(out)
elif old_arg in src:
    new_arg = old_arg + """
    parser.add_argument('--fpengine-bin', type=Path, default=None, help='Optional prebuilt arm64 fuxi-fpengine executable (FairPlay/CoreADI signing engine)')
    parser.add_argument('--fp-engines-dir', type=Path, default=None, help='Optional directory containing libCoreADI.so / libstoreapi.so / libCoreFP.so / libCoreLSKD.so')"""
    src = src.replace(old_arg, new_arg, 1)
else:
    print("FAIL: cannot locate --anisetted-bin argparse"); sys.exit(1)

# fpengine stage, inserted at end of main() before report = {
fp_stage = """    # FairPlay / CoreADI fpengine stage (injected; owns :6969)
    if getattr(args, 'fpengine_bin', None) is not None:
        fp_src = args.fpengine_bin.expanduser().resolve()
        if not fp_src.is_file():
            raise SystemExit(f'Missing fuxi-fpengine binary: {fp_src}')
        bin_dir = out / 'bin'
        bin_dir.mkdir(parents=True, exist_ok=True)
        fp_dst = bin_dir / 'fuxi-fpengine'
        shutil.copy2(fp_src, fp_dst)
        fp_dst.chmod(0o755)
        fp_ent = out / 'fpengine-entitlements.plist'
        fp_ent.write_bytes(plistlib.dumps({
            'com.apple.private.security.no-container': True,
            'dynamic-codesigning': True,
            'com.apple.security.cs.allow-jit': True,
            'com.apple.security.cs.allow-unsigned-executable-memory': True,
        }))
        subprocess.run([
            'codesign', '--force', '--sign', '-', '--pagesize', '4096',
            '--identifier', 'org.unixnu.fuxi.fpengine',
            '--entitlements', str(fp_ent),
            str(fp_dst),
        ], check=True)
        subprocess.run(['codesign', '--verify', '--strict', str(fp_dst)], check=True)
        cdhashes['fuxi-fpengine'] = cdhash_of(fp_dst)
        directories['wifi-bin'] = 'bin'
        files['bin/fuxi-fpengine'] = hashlib.sha256(fp_dst.read_bytes()).hexdigest()
        daemons_dir = out / 'daemons'
        daemons_dir.mkdir(parents=True, exist_ok=True)
        fp_job = {
            'Label': 'org.unixnu.fuxi.fpengine',
            'ProgramArguments': ['/usr/libexec/fuxi-fpengine', '--lib-dir', '/private/var/ngpu/fp-engines', '--adi-dir', '/private/var/db/fuxi-adi'],
            'RunAtLoad': True,
            'KeepAlive': True,
            'ThrottleInterval': 5,
            'UserName': 'root',
        }
        fp_job_path = daemons_dir / 'org.unixnu.fuxi.fpengine.plist'
        fp_job_path.write_bytes(plistlib.dumps(fp_job))
        directories['daemons'] = 'daemons'
        files['daemons/org.unixnu.fuxi.fpengine.plist'] = hashlib.sha256(fp_job_path.read_bytes()).hexdigest()

"""
anchor = "\n    report = {\n"
assert src.count(anchor) == 1, src.count(anchor)
src = src.replace(anchor, "\n" + fp_stage + "    report = {\n", 1)
open(path, "w").write(src)
print("OK: build-appleid-userspace.py patched with fpengine support")
