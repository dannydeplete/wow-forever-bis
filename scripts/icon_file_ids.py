"""Resolve numeric Warcraft DB icons from a pinned, integrity-checked WoW listfile."""
import hashlib
import re
import tempfile

VERSION = "202612291935"
URL = f"https://github.com/wowdev/wow-listfile/releases/download/{VERSION}/verified-listfile.csv"
DIGEST = "d3957a2081fc1096693fe653d4f118e1bc639b71dd2bc85433ebe89b16648c73"
SIZE = 73813399
ICON = re.compile(rb"([1-9][0-9]{0,9});interface/icons/([a-z0-9_][a-z0-9_-]{0,127})\.blp", re.I)


def parse(lines):
    mapping = {}
    for line in lines:
        match = ICON.fullmatch(line.strip().replace(b"\\", b"/"))
        if not match and line.startswith((b"458247;", b"463485;")):
            print("Unresolved path:", repr(line[:160]))
        if match:
            key, name = (part.decode("ascii").lower() for part in match.groups())
            if not name.isdigit() and name not in ("temp", "inv_misc_questionmark"):
                if mapping.setdefault(key, name) != name:
                    mapping[key] = None
    return {k: v for k, v in mapping.items() if v}


def verified_chunks(chunks, size=SIZE, digest=DIGEST):
    checksum = hashlib.sha256()
    with tempfile.TemporaryFile() as output:
        for chunk in chunks:
            if output.tell() + len(chunk) > size:
                raise ValueError("Oversized listfile")
            checksum.update(chunk)
            output.write(chunk)
        if output.tell() != size or checksum.hexdigest() != digest:
            raise ValueError("Unexpected listfile digest or size")
        output.seek(0)
        return parse(output)


def download():
    import requests
    try:
        with requests.get(URL, stream=True, timeout=(8, 40)) as response:
            response.raise_for_status()
            return verified_chunks(response.iter_content(262144))
    except (requests.RequestException, ValueError, OSError):
        return {}


class FileIds:
    def __init__(self, registry, fetch, loader=download):
        self.registry, self.fetch, self.loader = registry, fetch, loader
        self.mapping = None
        self.status = "unused"
        self.limited = False
        self.matches = 0

    def initialize(self):
        self.mapping = self.loader()
        self.status = "unavailable" if not self.mapping else "unconfirmed"
        if not self.mapping:
            return
        seen = set()
        for key in ("647", "812", "871", "940", "944", "270125", "272395", "272406"):
            record = self.registry.get(key)
            if not record or record.get("source") != "wowsims":
                continue
            value, self.limited, _ = self.fetch(key, record["name"])
            if self.limited:
                break
            if value in self.mapping and self.mapping[value] == record["icon"]:
                seen.add(value)
            self.matches = len(seen)
            if self.matches >= 3:
                self.status = "confirmed"
                break

    def resolve(self, value):
        if self.mapping is None:
            self.initialize()
        if self.status != "confirmed":
            return "", "file-id-" + self.status
        name = self.mapping.get(value)
        return (name, "candidate") if name else ("", "file-id-unknown")
