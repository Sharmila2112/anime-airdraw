import shutil, os
src = r"c:\Users\sharm\Downloads\anime-effect-engine.html"
dst1 = os.path.join(os.path.dirname(__file__), "anime_effect_engine.html")
dst2 = os.path.join(os.path.dirname(__file__), "static", "anime.html")
shutil.copy2(src, dst1)
shutil.copy2(src, dst2)
print(f"Copied to {dst1}")
print(f"Copied to {dst2}")
