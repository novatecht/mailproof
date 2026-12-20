# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 NOVA TECHT MUHENDISLIK VE TICARET LIMITED SIRKETI
"""Mail stores addressed as KIND:PATH — maildir:, mbox:, eml: (a directory tree of .eml files).

shortcut: local stores only (stdlib mailbox); IMAP, PST and JMAP are the funded work.
"""
import email
import mailbox
import os
from pathlib import Path

if os.name == "nt":
    mailbox.Maildir.colon = "!"  # ':' is illegal in Windows file names; '!' is the common Windows maildir choice

KINDS = ("maildir", "mbox", "eml")


def parse(spec: str):
    kind, _, path = spec.partition(":")
    if kind not in KINDS or not path:
        raise SystemExit(f"bad store {spec!r}: use maildir:PATH, mbox:FILE or eml:DIR")
    return kind, path


def _flags(msg):
    return "".join(sorted(mailbox.MaildirMessage(msg).get_flags()))


def read(spec: str):
    """Yield (folder, raw_bytes, message, flags-or-None)."""
    kind, path = parse(spec)
    if kind == "maildir":
        root = mailbox.Maildir(path, factory=None, create=False)
        for folder, box in [("", root)] + [(n, root.get_folder(n)) for n in sorted(root.list_folders())]:
            for key in sorted(box.iterkeys()):
                msg = box.get_message(key)
                yield folder, box.get_bytes(key), msg, _flags(msg)
    elif kind == "mbox":
        if not Path(path).is_file():
            raise SystemExit(f"no such mbox file: {path}")
        box = mailbox.mbox(path, create=False)
        try:
            for key in box.iterkeys():
                msg = box.get_message(key)
                yield "", box.get_bytes(key), msg, _flags(msg)
        finally:
            box.close()
    else:
        root = Path(path)
        if not root.is_dir():
            raise SystemExit(f"no such directory: {path}")
        for f in sorted(root.rglob("*.eml")):
            folder = f.parent.relative_to(root).as_posix()
            data = f.read_bytes()
            yield ("" if folder == "." else folder), data, email.message_from_bytes(data), None


class Writer:
    def __init__(self, spec: str):
        self.kind, path = parse(spec)
        if self.kind == "maildir":
            self.box = mailbox.Maildir(path, create=True)
        elif self.kind == "mbox":
            self.box = mailbox.mbox(path, create=True)
            self.box.lock()
        else:
            self.root = Path(path)
            self.root.mkdir(parents=True, exist_ok=True)
            self.n = sum(1 for _ in self.root.rglob("*.eml"))

    def add(self, folder: str, raw: bytes, msg):
        if self.kind == "maildir":
            box = self.box
            if folder:
                box = (box.get_folder(folder) if folder in box.list_folders() else box.add_folder(folder))
            box.add(mailbox.MaildirMessage(msg))
        elif self.kind == "mbox":
            if folder:
                raise SystemExit("mbox target holds one folder; source has folder " + repr(folder))
            self.box.add(mailbox.mboxMessage(msg))
        else:
            d = self.root / folder
            d.mkdir(parents=True, exist_ok=True)
            # A resumed directory may have gaps in its numbered files.
            while True:
                self.n += 1
                path = d / f"{self.n:06d}.eml"
                try:
                    stream = path.open("xb")
                except FileExistsError:
                    continue
                try:
                    with stream:
                        stream.write(raw)  # raw bytes: nothing re-serialised
                except OSError:
                    # A partial message would be counted as an extra on resume.
                    path.unlink(missing_ok=True)
                    raise
                break

    def close(self):
        if self.kind == "mbox":
            self.box.flush()
            self.box.unlock()
            self.box.close()
