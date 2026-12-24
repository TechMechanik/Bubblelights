"""Read selected BlueBubbles Desktop 2.1.6 ObjectBox records, never message rows."""
import json
import os
import struct
import sys
from collections import defaultdict
from pathlib import Path

CACHE = Path.home() / ".var/app/app.bluebubbles.BlueBubbles/data/bluebubbles/objectbox"


class Record:
    """FlatBuffers access by ObjectBox property ID."""
    def __init__(self, data):
        self.data = data
        self.root = self.number("<I", 0)
        self.table = self.root - self.number("<i", self.root)
        self.length = self.number("<H", self.table)

    def number(self, fmt, pos):
        if pos < 0:
            raise ValueError("Invalid offset")
        return struct.unpack_from(fmt, self.data, pos)[0]

    def field(self, prop):
        slot = 2 + 2 * prop
        if slot >= self.length:
            return None
        offset = self.number("<H", self.table + slot)
        return self.root + offset if offset else None

    def text(self, prop):
        pos = self.field(prop)
        if pos is None:
            return ""
        start = pos + self.number("<I", pos)
        size = self.number("<I", start)
        if start + 4 + size > len(self.data):
            raise ValueError("Invalid string")
        return self.data[start+4:start+4+size].decode().strip()

    def integer(self, prop, fmt="<q"):
        pos = self.field(prop)
        return self.number(fmt, pos) if pos else 0


def records(txn, prefix):
    cursor = txn.cursor()
    if cursor.set_range(prefix):
        while cursor.key().startswith(prefix):
            yield cursor.key()[4:], cursor
            if not cursor.next():
                break


def entities(txn, entity):
    for key, cursor in records(txn, struct.pack(">I", 0x18000000 + 4 * entity)):
        yield int.from_bytes(key, "big"), Record(cursor.value())


def links(txn, relation):
    result = defaultdict(list)
    for key, _ in records(txn, struct.pack(">I", 0x08000000 + 4 * relation)):
        source, target = struct.unpack(">II", key)
        result[source].append(target)
    return result


def group_title(names):
    if len(names) > 4:
        return ", ".join(names[:3]) + f" & {len(names)-3} others"
    if len(names) > 1:
        return ", ".join(names[:-1]) + " & " + names[-1]
    return names[0] if names else ""


def collect(txn):
    contacts = links(txn, 2)
    participants = links(txn, 1)
    people, groups, addresses = set(), set(), set()
    known = {}
    for cid, row in entities(txn, 18):
        native = row.integer(15, "<?")
        full = (row.text(7) + " " + row.text(8)).strip()
        name = row.text(6) or (row.text(2) if native else "") or full or row.text(2)
        if name:
            people.add(name)
            short = (row.text(6) or row.text(7) or name).split()[0]
            for handle in contacts[cid]:
                if native or handle not in known:
                    known[handle] = (name, short)
    handles = {}
    for hid, row in entities(txn, 7):
        address = row.text(3)
        value = address if "@" in address else row.text(9) or address
        if address.startswith("urn:biz"):
            value = "Business"
        handles[hid] = known.get(hid, (value, value))
    if not handles and not people:
        raise ValueError("Unsupported or empty directory")
    for cid, row in entities(txn, 3):
        if row.integer(24):
            continue
        members = [handles[h] for h in participants[cid] if h in handles]
        if row.integer(25) == 43 or len(members) > 1:
            title = row.text(16) or group_title([m[1] for m in members])
            if title:
                groups.add(title)
        elif members and members[0][0]:
            addresses.add(members[0][0])
    return {"person": sorted(people, key=str.casefold) + sorted(addresses - people, key=str.casefold),
            "group": sorted(groups, key=str.casefold)}


def read_cache(path=CACHE):
    import lmdb
    # Do not join or change ObjectBox's lock file. Reject overlapping writes.
    file = path / "data.mdb"
    for _ in range(3):
        before = file.stat()
        with lmdb.open(os.fspath(path), readonly=True, create=False, lock=False,
                       readahead=False, map_size=0) as db:
            with db.begin() as txn:
                result = collect(txn)
        after = file.stat()
        if (before.st_ino, before.st_mtime_ns) == (after.st_ino, after.st_mtime_ns):
            return result
    raise RuntimeError("Cache busy")


if __name__ == "__main__":
    try:
        print(json.dumps(read_cache()))
    except Exception:
        sys.exit("BlueBubbles directory unavailable")
