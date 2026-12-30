# Rollback checklist — Example Shop

Window: 2027-01-01T00:00:00+08:00 .. 2027-01-04T00:00:00+08:00 (readonly mode)

## Before enabling
- [ ] Back up the current nginx/Apache config (copy, with date in the name)
- [ ] Put maintenance.html where the snippet expects it
- [ ] Test on a staging vhost or with a hosts-file override first
- [ ] Confirm /healthz still answers (health checks)

## Enable
- [ ] Include the snippet, run config test (`nginx -t` / `apachectl configtest`)
- [ ] Reload (not restart) the server
- [ ] curl -I the homepage: expect 503 + Retry-After
- [ ] curl a write request (readonly mode): expect 503; a GET: expect 200

## Roll back (at 2027-01-04T00:00:00+08:00 or any time)
- [ ] Remove/comment the include line
- [ ] Config test, then reload
- [ ] curl -I homepage: expect 200; submit a test write: expect success
- [ ] Remove maintenance.html or leave it unlinked (harmless)
- [ ] Check error logs for the window; note anything that retried badly
