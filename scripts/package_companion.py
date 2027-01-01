"""Refresh the static download after editing the Lua source."""
from pathlib import Path
import base64, io, re, sys, zipfile

root = Path(__file__).resolve().parents[1]
output = io.BytesIO()
with zipfile.ZipFile(output, "w") as archive:
    for ext in ("toc", "lua"):
        name = "ForeverBiS/ForeverBiS." + ext
        archive.writestr(zipfile.ZipInfo(name), (root / "addon" / name).read_bytes())
page = root / "index.html"
html = page.read_text(encoding="utf-8")
updated, count = re.subn(r'(?<=data:application/zip;base64,)[A-Za-z0-9+/=]+', base64.b64encode(output.getvalue()).decode(), html)
if count != 1:
    raise SystemExit("Companion download missing or duplicated")
if "--check" in sys.argv:
    if html != updated:
        raise SystemExit("Run python scripts/package_companion.py")
else:
    page.write_text(updated, encoding="utf-8")
