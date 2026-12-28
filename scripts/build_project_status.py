"""Build the public project status from the deliberately public PROGRESS.md."""
from html import escape
from pathlib import Path
import sys


def render(markdown: str) -> str:
    blocks = []
    in_list = False
    for raw in markdown.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            if not in_list:
                blocks.append("<ul>")
                in_list = True
            blocks.append(f"<li>{escape(line[2:])}</li>")
            continue
        if in_list:
            blocks.append("</ul>")
            in_list = False
        if line.startswith("## "):
            blocks.append(f"<h2>{escape(line[3:])}</h2>")
        elif line.startswith("# "):
            blocks.append(f"<h1>{escape(line[2:])}</h1>")
        elif line:
            blocks.append(f"<p>{escape(line)}</p>")
    if in_list:
        blocks.append("</ul>")
    return """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Projektstatus · WoW Forever BiS</title>
<style>
:root{color-scheme:dark;--bg:#10131a;--panel:#1b202b;--border:#343e50;--accent:#d9ba78;--text:#e9edf4;--muted:#a9b5c7}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 system-ui,sans-serif}
main{width:min(100% - 32px,780px);margin:24px auto 48px;overflow-wrap:anywhere}
nav{display:flex;gap:12px;flex-wrap:wrap;border-bottom:1px solid var(--border);padding-bottom:16px}
a{color:var(--accent);text-decoration:underline;text-underline-offset:3px}a:focus-visible{outline:2px solid var(--accent)}
h1{font-size:clamp(28px,6vw,42px);line-height:1.15;margin:28px 0 8px}h2{font-size:20px;color:var(--accent);margin:28px 0 8px}
p{color:var(--muted);margin:8px 0}ul{list-style:none;padding:0;margin:0;background:var(--panel);border:1px solid var(--border);border-radius:12px}li{padding:10px 14px;border-bottom:1px solid var(--border)}li:last-child{border-bottom:0}
footer{margin-top:24px;color:var(--muted);font-size:14px}
</style>
</head>
<body><main>
<nav aria-label="Projekt-Navigation"><a href="../">BiS Database</a><a href="https://github.com/dannydeplete/wow-forever-bis/blob/main/ROADMAP.md">Roadmap</a><a href="https://github.com/dannydeplete/wow-forever-bis/actions">Deployments</a></nav>
""" + "\n".join(blocks) + """
<footer>Öffentlicher Entwicklungsstand · Keine persönlichen Kontodaten.</footer>
</main></body></html>
"""


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(source.read_text(encoding="utf-8")), encoding="utf-8")
