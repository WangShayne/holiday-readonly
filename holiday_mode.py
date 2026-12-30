#!/usr/bin/env python3
"""Holiday read-only / closed-mode toolkit for small websites.

Stdlib only. Given a JSON config (site name, time window, mode), generates:
nginx and Apache snippets, a static maintenance page, robots.txt guidance
and a rollback checklist. It never edits your live server config — you
review the snippets and include them yourself.

Modes:
  readonly  GET/HEAD keep working; write methods get 503 + Retry-After.
  closed    everything except allowed_paths gets the maintenance page.
"""
import argparse
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

MODES = ("readonly", "closed")


def load_config(path):
    cfg = json.loads(Path(path).read_text())
    errors = validate_config(cfg)
    if errors:
        raise ValueError("; ".join(errors))
    cfg.setdefault("allowed_paths", ["/healthz"])
    cfg.setdefault("contact", "")
    cfg.setdefault("message", "We are taking a short holiday break.")
    return cfg


def validate_config(cfg):
    errors = []
    for field in ("site_name", "start", "end", "mode"):
        if not cfg.get(field):
            errors.append(f"missing required field: {field}")
    if cfg.get("mode") not in MODES:
        errors.append(f"mode must be one of {MODES}")
    try:
        start, end = parse_time(cfg["start"]), parse_time(cfg["end"])
        if end <= start:
            errors.append("end must be after start")
    except (KeyError, ValueError) as exc:
        errors.append(f"bad start/end time: {exc}")
    for p in cfg.get("allowed_paths", []):
        if not str(p).startswith("/"):
            errors.append(f"allowed_path must start with /: {p}")
    return errors


def parse_time(text):
    """ISO 8601 with offset, e.g. 2027-01-01T00:00:00+08:00 (Z allowed)."""
    dt = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def in_window(cfg, at=None):
    at = at or datetime.now(timezone.utc)
    return parse_time(cfg["start"]) <= at < parse_time(cfg["end"])


def retry_after_seconds(cfg, at=None):
    at = at or datetime.now(timezone.utc)
    return max(0, int((parse_time(cfg["end"]) - at).total_seconds()))


def nginx_snippet(cfg):
    allowed = "\n".join(
        f"    location = {p} {{ proxy_pass http://127.0.0.1:8080; }}"
        for p in cfg["allowed_paths"])
    if cfg["mode"] == "readonly":
        rule = """    # Read-only: block write methods, keep reads working.
    if ($request_method !~ ^(GET|HEAD|OPTIONS)$) {
        return 503;
    }"""
    else:
        rule = """    # Closed: maintenance page for everything not allow-listed.
    location / {
        return 503;
    }"""
    return f"""# {cfg['site_name']} holiday {cfg['mode']} mode
# Window: {cfg['start']} .. {cfg['end']}
# Include inside your server {{ }} block, review first, then: nginx -t && reload
{allowed}
{rule}
    error_page 503 /maintenance.html;
    location = /maintenance.html {{
        internal;
        root /var/www/maintenance;
        add_header Retry-After {retry_after_seconds(cfg)} always;
        add_header Cache-Control "no-store" always;
        add_header X-Holiday-Gate "{cfg['mode']}" always;
    }}
"""


def apache_snippet(cfg):
    allowed = "|".join(p.lstrip("/") for p in cfg["allowed_paths"]) or "healthz"
    if cfg["mode"] == "readonly":
        cond = "RewriteCond %{REQUEST_METHOD} !^(GET|HEAD|OPTIONS)$"
    else:
        cond = f"RewriteCond %{{REQUEST_URI}} !^/({allowed})$"
    return f"""# {cfg['site_name']} holiday {cfg['mode']} mode
# Window: {cfg['start']} .. {cfg['end']}
# Put in .htaccess or vhost, review first.
RewriteEngine On
{cond}
RewriteCond %{{REQUEST_URI}} !^/maintenance\\.html$
RewriteRule ^.*$ /maintenance.html [R=503,L]
ErrorDocument 503 /maintenance.html
Header always set X-Holiday-Gate "{cfg['mode']}"
Header always set Retry-After "{retry_after_seconds(cfg)}"
"""


def maintenance_page(cfg):
    name = html.escape(cfg["site_name"])
    msg = html.escape(cfg["message"])
    contact = (f"<p>{html.escape(cfg['contact'])}</p>" if cfg["contact"] else "")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{name} — holiday break</title>
<style>body{{font-family:system-ui,sans-serif;max-width:34rem;margin:12vh auto;
padding:0 1rem;line-height:1.6;color:#222}}</style></head>
<body><h1>{name}</h1><p>{msg}</p>
<p>Back at <strong>{html.escape(cfg['end'])}</strong>.</p>{contact}
</body></html>
"""


def robots_txt(cfg):
    # Do NOT disallow everything: a 503 + Retry-After already tells crawlers
    # to come back later; a blanket Disallow can drop indexed pages.
    return ("# Holiday mode: keep robots.txt as-is. The 503 + Retry-After\n"
            "# response tells search engines to retry after the window;\n"
            "# a blanket disallow-all here can de-index pages instead.\n"
            "User-agent: *\n")


def rollback_checklist(cfg):
    return f"""# Rollback checklist — {cfg['site_name']}

Window: {cfg['start']} .. {cfg['end']} ({cfg['mode']} mode)

## Before enabling
- [ ] Back up the current nginx/Apache config (copy, with date in the name)
- [ ] Put maintenance.html where the snippet expects it
- [ ] Test on a staging vhost or with a hosts-file override first
- [ ] Confirm {', '.join(cfg['allowed_paths'])} still answers (health checks)

## Enable
- [ ] Include the snippet, run config test (`nginx -t` / `apachectl configtest`)
- [ ] Reload (not restart) the server
- [ ] curl -I the homepage: expect 503 + Retry-After
- [ ] curl a write request (readonly mode): expect 503; a GET: expect 200

## Roll back (at {cfg['end']} or any time)
- [ ] Remove/comment the include line
- [ ] Config test, then reload
- [ ] curl -I homepage: expect 200; submit a test write: expect success
- [ ] Remove maintenance.html or leave it unlinked (harmless)
- [ ] Check error logs for the window; note anything that retried badly
"""


def generate(cfg, outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "nginx-holiday.conf": nginx_snippet(cfg),
        "apache-holiday.conf": apache_snippet(cfg),
        "maintenance.html": maintenance_page(cfg),
        "robots.txt": robots_txt(cfg),
        "ROLLBACK.md": rollback_checklist(cfg),
    }
    for name, content in files.items():
        (out / name).write_text(content)
    return sorted(files)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--config", required=True)
    g.add_argument("--outdir", required=True)
    c = sub.add_parser("check", help="is a given time inside the window?")
    c.add_argument("--config", required=True)
    c.add_argument("--at", help="ISO time; default now")
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 1
    if args.cmd == "generate":
        for name in generate(cfg, args.outdir):
            print(f"wrote {Path(args.outdir) / name}")
        return 0
    at = parse_time(args.at) if args.at else None
    inside = in_window(cfg, at)
    print(f"{'INSIDE' if inside else 'outside'} holiday window "
          f"({cfg['mode']}, {cfg['start']} .. {cfg['end']})")
    return 0 if inside else 4


if __name__ == "__main__":
    sys.exit(main())
