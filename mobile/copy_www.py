import shutil
from pathlib import Path

root = Path(__file__).parent
www = root / "www"
www.mkdir(exist_ok=True)
for name in ("index.html", "app-config.js"):
    shutil.copy(root.parent / name, www / name)

# the QR reader library (installed by npm install)
qr = root / "node_modules" / "jsqr" / "dist" / "jsQR.js"
if qr.exists():
    shutil.copy(qr, www / "jsQR.js")
else:
    print("Warning: jsQR.js not found. Run npm install first.")
print("Copied the web files into mobile/www")