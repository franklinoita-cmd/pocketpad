import shutil
from pathlib import Path

root = Path(__file__).parent
www = root / "www"
www.mkdir(exist_ok=True)
for name in ("index.html", "app-config.js"):
    shutil.copy(root.parent / name, www / name)
print("Copied the web files into mobile/www")