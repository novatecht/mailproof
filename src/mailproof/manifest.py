# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 NOVA TECHT MUHENDISLIK VE TICARET LIMITED SIRKETI
"""Per-message fingerprints: a raw hash (exact bytes) and a content hash (what a reader sees)."""
import email
import hashlib
import json

HEADERS = ("message-id", "date", "from", "to", "cc", "subject")


def _h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record(folder: str, raw: bytes, flags) -> dict:
    """Fingerprint one message. flags is a sorted Maildir flag string, or None if the store has no flags."""
    msg = email.message_from_bytes(raw)
    parts, warnings = [], []
    for part in msg.walk():
        if part.is_multipart():
            continue
        payload = part.get_payload(decode=True) or b""
        parts.append({"type": part.get_content_type(), "name": part.get_filename(),
                      "size": len(payload), "sha256": _h(payload)})
        if part.get_content_maintype() == "text" and payload:
            cs = part.get_content_charset()
            if cs in (None, "us-ascii") and max(payload) > 127:
                warnings.append("8bit-text-without-charset")
            elif cs:
                try:
                    payload.decode(cs)
                except (LookupError, UnicodeDecodeError):
                    warnings.append(f"not-decodable-as-{cs}")
    heads = {k: " ".join(str(v).split()) for k in HEADERS if (v := msg.get(k)) is not None}
    content = _h(json.dumps([heads, [(p["type"], p["name"], p["sha256"]) for p in parts]],
                            sort_keys=True).encode())
    return {"folder": folder, "message_id": heads.get("message-id", ""),
            "raw": _h(raw.replace(b"\r\n", b"\n")),  # line endings differ per platform/store, not content
            "content": content, "flags": flags, "headers": heads, "parts": parts, "warnings": warnings}
