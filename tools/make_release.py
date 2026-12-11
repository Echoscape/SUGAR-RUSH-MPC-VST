#!/usr/bin/env python3
"""Packs a release zip: MPC folder (from the SDK build), Windows VST3 bundle, Linux CLAP, art, audio, docs.
   python3 tools/make_release.py <repo> <sdk plugin build dir> "<Name>" <slug> <version> <mpc folder name>"""
import os, shutil, sys, zipfile
repo, mpc_build, name, slug, ver = sys.argv[1:6]
mpc_dir = os.path.join(mpc_build, "ECHOSCAPE - VST - " + name)
safe = name.replace(" ", "_")
stage = os.path.join(repo, "dist", "stage"); shutil.rmtree(stage, ignore_errors=True)
def put(src, dst):
    dst = os.path.join(stage, dst); os.makedirs(os.path.dirname(dst), exist_ok=True)
    (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
put(mpc_dir, "MPC/ECHOSCAPE - VST - " + name)
put(os.path.join(repo, "dist/windows-vst3", name + ".vst3"), "Windows VST3/" + name + ".vst3")
put(os.path.join(repo, "dist/linux-clap", name + ".clap"), "Linux CLAP/" + name + ".clap")
put(os.path.join(repo, "docs/audio", slug + "-demo.mp3"), "Audio/" + slug + "-demo.mp3")
for src, dst in [("art/social-preview.png", "social-preview-1280x640.png"), ("art/tile.png", "mpc-browser-tile-270x110.png"),
                 ("art/banner.png", "banner.png"), ("art/gui_preview.png", "plugin-manager-screenshot-1280x628.png")]:
    put(os.path.join(repo, src), "Images/" + dst)
put(os.path.join(repo, "LICENSE"), "LICENSE")
if os.path.exists(os.path.join(repo, "PRESETS.md")): put(os.path.join(repo, "PRESETS.md"), "PRESETS.md")
put(os.path.join(repo, "docs/README.txt"), "README.txt")
out = os.path.join(repo, "releases", "%s_%s.zip" % (safe, ver)); os.makedirs(os.path.dirname(out), exist_ok=True)
if os.path.exists(out): os.remove(out)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(stage):
        for f in sorted(files):
            p = os.path.join(root, f); z.write(p, os.path.relpath(p, stage))
shutil.rmtree(stage)
print(out, os.path.getsize(out) // 1024, "KB")
