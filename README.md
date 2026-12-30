# Holiday Read-Only Mode

[English](README.md) | [中文](README.zh-CN.md)

**Put a small website into read-only or closed mode for a holiday window — generated nginx/Apache snippets, a maintenance page, and a rollback checklist.**

![Overview](docs/overview.png)

More teams now proactively close or freeze sites over holidays instead of staffing them. Doing it by hand at midnight is how configs break. This toolkit generates everything from one JSON config; you review and include the snippet yourself — it never touches your live server.

```mermaid
flowchart LR
  A[config.json window] --> B[generate]
  B --> C[nginx / Apache snippet]
  B --> D[maintenance.html]
  B --> E[ROLLBACK.md]
  C --> F[review, test, reload]
```

## Quick start

```bash
python3 holiday_mode.py generate --config sample/config.json --outdir out
python3 holiday_mode.py check --config sample/config.json --at 2027-01-02T12:00:00+08:00
# INSIDE holiday window (readonly, ...)  -> exit 0; outside -> exit 4
```

## Modes

| Mode | Reads (GET/HEAD) | Writes (POST/PUT/…) | Health path |
|---|---|---|---|
| `readonly` | work normally | 503 + Retry-After | allow-listed |
| `closed` | maintenance page | maintenance page | allow-listed |

## Design choices worth knowing

- **503 + Retry-After, not 200**: search engines retry later instead of indexing your maintenance page.
- **robots.txt stays open**: a blanket disallow during closure can de-index pages; the generated file explains why.
- **Rollback is a checklist, not a hope**: backup, config test, reload (not restart), verify both directions.

## Honest limits

- Snippets assume a `proxy_pass http://127.0.0.1:8080` upstream for allow-listed paths — adjust to your setup.
- Generated, not applied: no SSH, no auto-reload, by design.
- Test on staging first; a wrong `location` order can shadow your app.

Python 3 stdlib only. Tests: `python3 -m unittest discover -s tests` (12 tests).
