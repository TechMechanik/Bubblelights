"""Private, atomic settings shared with the notification service."""
import json
import os
import tempfile
import tomllib
from pathlib import Path

from bubblelights import color, validate


def read(path):
    raw = path.read_bytes() if path.exists() else b''
    data = tomllib.loads(raw.decode()) if path.exists() else {"base": "#00FF00", "rule": []}
    validate(data)
    return raw, data


def save(path, original, data):
    validate(data)
    lines = [f'base = "#{color(data["base"])}"']
    if not data["rule"]:
        lines.append("rule = []")
    for rule in data["rule"]:
        lines.extend(["", "[[rule]]"])
        for key, value in rule.items():
            lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
    raw = ("\n".join(lines) + "\n").encode()
    validate(tomllib.loads(raw.decode()))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            if (path.read_bytes() if path.exists() else b'') != original:
                raise ValueError("Settings changed elsewhere. Reload before saving.")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return raw
