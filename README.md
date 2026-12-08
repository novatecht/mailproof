<a href="https://novatecht.com"><img src="https://github.com/novatecht.png" alt="Nova Techt" width="64" align="right"></a>

# mailproof

Move e-mail between mail stores **and prove nothing was lost**.

Existing tools (imapsync, mbsync, OfflineIMAP, readpst…) copy mail. None of them can tell you afterwards which
message, attachment or header was damaged on the way. mailproof fingerprints every message on both sides and
reports, message by message, what is identical, what changed, what is missing.

Status: **prototype (0.1.0)**. Local stores only: Maildir, mbox, a directory of `.eml` files.

## Use

```
python -m mailproof copy   maildir:./old  eml:./export      # copy, resume-safe, then verify
python -m mailproof verify maildir:./old  mbox:./all.mbox   # exit code 1 if anything was lost
python -m mailproof manifest maildir:./old > old.jsonl      # one JSON fingerprint per message
```

Each message gets two fingerprints:

- **raw** – SHA-256 of the exact bytes (line endings normalised);
- **content** – SHA-256 of the key headers and of every decoded MIME part (body, each attachment).

`verify` pairs source and destination messages and sorts them into *identical*, *equivalent* (bytes differ,
content the same), *moved* (other folder), *changed* (same Message-ID, different content), *missing*, *extra*
and *flags_lost*. It also warns about text parts whose charset is undeclared or wrong — a common cause of
silently garbled non-English mail.

Example: copying a message whose body contains a line starting with `From ` into mbox is reported as
**changed**, because mbox rewrites it to `>From `. Other tools do this silently.

## Planned (see the funding proposal)

IMAP source/target, PST/OST reading, JMAP, reversible charset repair, folder mapping, large-mailbox performance,
documentation and a public test corpus of difficult messages.

## Test

```
python -m unittest discover -s tests
```

## License

Apache License 2.0 — see `LICENSE` and `NOTICE`.
Copyright 2026 NOVA TECHT MÜHENDİSLİK VE TİCARET LİMİTED ŞİRKETİ.
