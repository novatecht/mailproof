# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 NOVA TECHT MUHENDISLIK VE TICARET LIMITED SIRKETI
import mailbox
import sys
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mailproof.cli import copy, main, manifest  # noqa: E402
from mailproof.store import Writer  # noqa: E402
from mailproof.verify import compare, lossless  # noqa: E402


def _msgs():
    a = EmailMessage()
    a["Message-ID"], a["From"], a["To"], a["Subject"] = "<a@x>", "a@x", "b@x", "Fatura"
    a.set_content("Ekte fatura var.")
    a.add_attachment(b"%PDF-1.4 fake" * 50, maintype="application", subtype="pdf", filename="fatura.pdf")
    tr = b"Message-ID: <tr@x>\nSubject: cp1254\nContent-Type: text/plain\n\n" + "Şükrü Öğüt".encode("cp1254") + b"\n"
    frm = b"Message-ID: <from@x>\nSubject: mbox trap\n\nhello\nFrom here on it breaks in mbox\n"
    return [a.as_bytes(), tr, frm]


class RoundTrip(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        box = mailbox.Maildir(self.tmp / "src", create=True)
        raws = _msgs()
        m = mailbox.MaildirMessage(raws[0])
        m.set_flags("FS")
        box.add(m)
        box.add_folder("Archive").add(raws[1])
        box.add(raws[2])
        self.src = f"maildir:{self.tmp / 'src'}"

    def test_maildir_to_maildir_is_identical_with_flags(self):
        dst = f"maildir:{self.tmp / 'dst'}"
        self.assertEqual(copy(self.src, dst), 3)
        res = compare(manifest(self.src), manifest(dst))
        self.assertTrue(lossless(res))
        self.assertEqual(len(res["identical"]), 3)

    def test_resume_copies_nothing_twice(self):
        dst = f"eml:{self.tmp / 'eml'}"
        copy(self.src, dst)
        self.assertEqual(copy(self.src, dst), 0)
        self.assertEqual(main(["verify", self.src, dst]), 0)

    def test_resume_preserves_existing_eml_after_numbering_gap(self):
        src = self.tmp / "input"
        dst = self.tmp / "eml"
        src.mkdir()
        dst.mkdir()
        first, second, third = _msgs()
        for i, raw in enumerate((first, second, third), 1):
            (src / f"{i:06d}.eml").write_bytes(raw)
        (dst / "000002.eml").write_bytes(second)
        self.assertEqual(copy(f"eml:{src}", f"eml:{dst}"), 2)
        self.assertEqual((dst / "000002.eml").read_bytes(), second)
        self.assertCountEqual([p.read_bytes() for p in dst.glob("*.eml")], [first, second, third])
        self.assertEqual(copy(f"eml:{src}", f"eml:{dst}"), 0)

    def test_resume_after_partial_eml_write(self):
        dst = self.tmp / "export"
        writer = Writer(f"eml:{dst}")
        raw = _msgs()[1]
        open_file = Path.open

        def interrupted(path, mode):
            stream = open_file(path, mode)
            stream.write(raw[:10])
            stream.write = Mock(side_effect=OSError("disk full"))
            return stream

        with patch.object(Path, "open", interrupted), self.assertRaisesRegex(OSError, "disk full"):
            writer.add("", raw, None)
        self.assertEqual(list(dst.glob("*.eml")), [])
        src = self.tmp / "input"
        src.mkdir()
        (src / "message.eml").write_bytes(raw)
        self.assertEqual(copy(f"eml:{src}", f"eml:{dst}"), 1)
        self.assertEqual([p.read_bytes() for p in dst.glob("*.eml")], [raw])

    def test_charset_warning(self):
        tr = [r for r in manifest(self.src) if r["message_id"] == "<tr@x>"][0]
        self.assertIn("8bit-text-without-charset", tr["warnings"])

    def test_mbox_from_quoting_is_caught(self):
        src = f"eml:{self.tmp / 'flat'}"
        copy(self.src, f"eml:{self.tmp / 'e'}")
        # flatten folders: mbox holds one folder
        flat = self.tmp / "flat"
        flat.mkdir()
        for i, f in enumerate(sorted((self.tmp / "e").rglob("*.eml"))):
            (flat / f"{i}.eml").write_bytes(f.read_bytes())
        dst = f"mbox:{self.tmp / 'out.mbox'}"
        copy(src, dst)
        res = compare(manifest(src), manifest(dst))
        self.assertEqual([s["message_id"] for s, _ in res["changed"]], ["<from@x>"])
        self.assertFalse(lossless(res))

    def test_corruption_and_loss_detected(self):
        dst = self.tmp / "eml2"
        copy(self.src, f"eml:{dst}")
        files = sorted(dst.rglob("*.eml"))
        files[0].write_bytes(files[0].read_bytes().replace(b"fatura.pdf", b"fatura.pdX"))
        files[-1].unlink()
        res = compare(manifest(self.src), manifest(f"eml:{dst}"))
        self.assertEqual(len(res["changed"]) + len(res["missing"]), 2)
        self.assertEqual(main(["verify", self.src, f"eml:{dst}"]), 1)


if __name__ == "__main__":
    unittest.main()
