# -*- coding: utf-8 -*-
"""Real icons for the apps, made from the icon inside the user's own IPA (the game's icon is never shipped with this project).

build_from_ipa.py extracts it to <build>/ipa/icon.png; prepare() then makes, in <build>/icon/, a rounded 512 px PNG, a Windows .ico and a small .bmp
(window icon of the launcher), and puts a shortcut with the game's icon next to the launcher: FTL.lnk on Windows, FTL.desktop on Linux.
android_build.py uses android_icon() for the APK. Everything here is optional: no icon, no Pillow or no write access just means the plain icons stay."""
import os, shutil, subprocess, sys

import bootstrap

SIZES = (16, 24, 32, 48, 64, 128, 256)


def _pil():
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        sys.path.insert(0, bootstrap.pylibs())
        from PIL import Image, ImageDraw
    return Image, ImageDraw


def _rounded(path, size):
    """The IPA icon is a plain square (iOS rounds it itself): rounded corners like on the iPad."""
    Image, ImageDraw = _pil()
    big = Image.open(path).convert("RGBA").resize((size * 2, size * 2), Image.LANCZOS)
    mask = Image.new("L", big.size, 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, big.size[0] - 1, big.size[1] - 1), int(big.size[0] * 0.2237), fill=255)
    big.putalpha(mask)
    return big.resize((size, size), Image.LANCZOS)


def android_icon(icon, dst, size=192):
    """Writes the launcher icon of the APK; False if there is no icon or no Pillow (the plain icon is used then)."""
    try:
        if not os.path.isfile(icon): return False
        _rounded(icon, size).save(dst); return True
    except Exception as e:
        print("[icon] no real icon for the APK (%s)" % e, flush=True); return False


def prepare(out, root, log=print):
    """out: the build folder (icon in out/ipa/icon.png); root: the install folder, where the launcher is. Returns the icon folder or None."""
    src = os.path.join(out, "ipa", "icon.png")
    if not os.path.isfile(src): return None
    try:
        Image, _ = _pil()
        d = os.path.join(out, "icon"); os.makedirs(d, exist_ok=True)
        png = os.path.join(d, "ftl_512.png"); ico = os.path.join(d, "ftl.ico"); bmp = os.path.join(d, "ftl_64.bmp")
        _rounded(src, 512).save(png)
        _rounded(src, 256).save(ico, sizes=[(s, s) for s in SIZES])
        Image.open(src).convert("RGB").resize((64, 64), Image.LANCZOS).save(bmp)   # window icon of the launcher (SDL_LoadBMP reads it; square: no alpha in a BMP)
        game = os.path.join(out, "game")                                 # the game reads ftl.ico (Windows) / ftl_icon.bmp (Linux) from its own folder for its window
        if os.path.isdir(game):
            shutil.copyfile(ico, os.path.join(game, "ftl.ico")); shutil.copyfile(bmp, os.path.join(game, "ftl_icon.bmp"))
            if sys.platform == "win32": set_exe_icon(os.path.join(game, "ftl_pc.exe"), ico, log)
        if os.environ.get("RECOMPLAUNCHER") != "1": _shortcut(root, ico, png, log)   # under RecompLauncher the launcher shows the icon and starts the game: nothing extra in its folder
        log("[icon] icons made from the IPA: %s" % d)
        return d
    except Exception as e:
        log("[icon] skipped (%s)" % e)
        return None


def set_exe_icon(exe, ico, log=print):
    """Windows: puts the icon inside a program built on this machine (resources of the .exe, through the system's own UpdateResource). False if not possible."""
    if sys.platform != "win32" or not os.path.isfile(exe): return False
    import ctypes, struct
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]; k.BeginUpdateResourceW.restype = wintypes.HANDLE
    k.UpdateResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p, wintypes.DWORD]; k.UpdateResourceW.restype = wintypes.BOOL
    k.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]; k.EndUpdateResourceW.restype = wintypes.BOOL
    data = open(ico, "rb").read()
    _, _, n = struct.unpack_from("<HHH", data, 0)
    h = k.BeginUpdateResourceW(exe, False)
    if not h: log("[icon] cannot open %s for its icon (error %d)" % (os.path.basename(exe), ctypes.get_last_error())); return False
    ok = True; grp = struct.pack("<HHH", 0, 1, n)
    for i in range(n):
        w, hh, cc, res, planes, bits, size, off = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        img = data[off:off + size]; buf = ctypes.create_string_buffer(img, len(img))
        ok = bool(k.UpdateResourceW(h, 3, i + 1, 0, buf, len(img))) and ok                      # RT_ICON
        grp += struct.pack("<BBBBHHIH", w, hh, cc, res, planes, bits, size, i + 1)
    gbuf = ctypes.create_string_buffer(grp, len(grp))
    ok = bool(k.UpdateResourceW(h, 14, 1, 0, gbuf, len(grp))) and ok                             # RT_GROUP_ICON
    if not k.EndUpdateResourceW(h, not ok): ok = False
    if not ok: log("[icon] the icon of %s was not set" % os.path.basename(exe))
    return ok


def _shortcut(root, ico, png, log):
    if sys.platform == "win32":
        stub = os.path.join(root, "FTL-Recomp.exe")
        if os.path.isfile(stub):                                         # FTL.exe: the same small launcher, with the game's icon (the published .exe cannot carry it)
            try:
                shutil.copyfile(stub, os.path.join(root, "FTL.exe"))
                if set_exe_icon(os.path.join(root, "FTL.exe"), ico, log): return
            except OSError as e: log("[icon] no FTL.exe (%s)" % e)
        target = next((os.path.join(root, n) for n in ("FTL-Recomp.exe", "play.bat") if os.path.isfile(os.path.join(root, n))), None)
        if not target: return
        # paths go through environment variables: no quoting problem with folders that have spaces
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:FTL_LNK);$s.TargetPath=$env:FTL_TARGET;$s.WorkingDirectory=$env:FTL_DIR;"
              "$s.IconLocation=$env:FTL_ICO;$s.Description='FTL';$s.Save()")
        env = dict(os.environ, FTL_LNK=os.path.join(root, "FTL.lnk"), FTL_TARGET=target, FTL_DIR=root, FTL_ICO=ico + ",0")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        if r.returncode: log("[icon] no shortcut (%s)" % r.stderr.decode("utf-8", "replace").strip()[:200])
    else:
        play = os.path.join(root, "play.sh")
        if not os.path.isfile(play): return
        q = lambda p: '"' + p.replace("\\", "\\\\").replace('"', '\\"') + '"'
        path = os.path.join(root, "FTL.desktop")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("[Desktop Entry]\nType=Application\nName=FTL\nComment=FTL: Faster Than Light (native port)\nExec=%s\nPath=%s\nIcon=%s\nTerminal=false\nCategories=Game;\n" % (q(play), root, png))
        os.chmod(path, 0o755)
