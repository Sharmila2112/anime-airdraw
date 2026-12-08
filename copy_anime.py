"""Copy an exported anime-effect-engine.html into this project.

Usage: python copy_anime.py <path-to-anime-effect-engine.html>
(defaults to ~/Downloads/anime-effect-engine.html)
"""
import os
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.expanduser("~"), "Downloads", "anime-effect-engine.html"
)
if not os.path.isfile(src):
    sys.exit(f"Not found: {src}")

dst1 = os.path.join(here, "anime_effect_engine.html")
dst2 = os.path.join(here, "static", "anime.html")
os.makedirs(os.path.dirname(dst2), exist_ok=True)
shutil.copy2(src, dst1)
shutil.copy2(src, dst2)
print(f"Copied to {dst1}")
print(f"Copied to {dst2}")
