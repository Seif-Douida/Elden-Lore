# Operating Elden Path

The API, the vector database and Postgres run on one Oracle Cloud A1 VM (arm64, Always Free),
shared with another project. The website is on Vercel. Everything on the VM comes from this
directory, except one secrets file that never leaves the VM.

| Piece | Where | Notes |
| --- | --- | --- |
| Website | Vercel project `elden-path` | `eldenpath.seifdouida.me`, `elden-path.vercel.app` |
| HTTPS + reverse proxy | Caddy (`compose.yaml`) | `api.eldenpath.seifdouida.me`, Let's Encrypt, the only public ports (80, 443) |
| API | `ghcr.io/seif-douida/elden-path-api:sha-<commit>` | built by `.github/workflows/image.yml` (arm64) |
| Corpus | Qdrant 1.16.1, collection `elden_ring` | loaded from a snapshot (`corpus.json`); host-only port 6333; from the M4b rollout on, served through the alias `elden_ring_live` |
| Conversations + daily budget | Postgres 16 | not published |
| Secrets | `/opt/elden-path/.env` (mode 600) | template: `env.example` |
| Backups | OCI Object Storage `elden-path-backups` | `pg/` nightly, `corpus/` per corpus version; no keys on the VM |
| Watchers | GitHub Actions | `uptime.yml` (05:43 + 17:43 UTC), `canary.yml` (13:17 UTC), issues labelled `uptime` / `canary` / `models` (a configured LLM retired); GitHub runs schedules best effort (late or skipped under load) |

Layout on the VM: `/opt/elden-path/{repo/, .env, backups/, last-good}`. Memory caps keep the stack
under ~3.5 GB; all host scripts print a PASS/FAIL summary and exit non-zero on failure.

## Deploy, roll back, switch off

```bash
cd /opt/elden-path/repo
deploy/host/deploy.sh <commit-sha-on-main>         # image for that commit must exist (CI, ~10 min)
deploy/host/deploy.sh "$(cat /opt/elden-path/last-good)"   # roll back to the previous deploy
```

`deploy.sh` pulls the image first (an unbuilt commit fails without touching the running stack),
checks out `deploy/` at the same commit, runs `docker compose up --wait`, then calls `/health`
through Caddy. **Rolling back across a database migration:** first run `alembic downgrade <rev>`
with the *newer* image (`docker compose run --rm migrate /app/.venv/bin/alembic downgrade <rev>`),
then deploy the older commit.

**Kill switch** (every question gets "The archive is closed for now"): set `CHAT_ENABLED=false`
in `/opt/elden-path/.env`, then `deploy/host/deploy.sh <current sha>`. The daily question budget
(`DAILY_QUESTION_BUDGET`) and per-IP limits work the same way.

**Reranker switch** (answers keep coming, in the order production used before M7a): set
`RERANK_ENABLED=0` in `/opt/elden-path/.env`, then `deploy/host/deploy.sh <current sha>`. With it
on (the default), the decision model (`gemini-decision-1`, on `GOOGLE_API_KEY`) orders the 80
candidate passages of each question. It has 2 s (`RERANK_TIMEOUT_MS`) and an estimated 40,000
tokens a minute (`RERANK_TPM`; about 2 questions a minute in gate 5).

**Backup reranker** (M7b): when the first model is over its budget, paused after a failure, retired
or fails fast, `gemini-decision-2` (`RERANK_BACKUP_MODEL`) ranks the question instead. Google's free
limits are per model, so it has its own `RERANK_TPM` tokens a minute. Both share the 2 s, and the
backup is asked only if 1 s is left. When neither can rank, or the first model times out or gives a
bad answer, the question keeps the boost order and the API logs `rerank.fallback`. `rerank.done`
names the model that ranked, and `backup_for` says why the first one didn't (for `error`, the
`rerank.error` line just before it has the details). To turn the backup off, set
`RERANK_BACKUP_MODEL=` (empty) and run `deploy.sh` again.

`/health` → `reranker` is `ready`, `backup` (the first model is out, the backup ranks), `cooling`
(skipped for a while after a 429, 5xx, timeout or lost connection), `gone` (the model answered
404/410), `failed` (didn't load) or `off`.

## Switch the corpus, roll it back

A corpus is never overwritten. Each build is restored into its own collection
(`elden_ring_<build-id>`) beside the served one; the alias `elden_ring_live` (`corpus.json`
`"alias"`) names the collection the API reads.

```bash
cd /opt/elden-path/repo
deploy/host/restore-corpus.sh /opt/elden-path/backups/<file> --collection elden_ring_<build-id>
deploy/host/switch-corpus.sh elden_ring_<build-id>   # prints the previous target
deploy/host/switch-corpus.sh <previous target>       # rollback
```

`restore-corpus.sh` refuses a name that is already a collection or an alias (the name defaults to
`corpus.json`'s `collection`). `switch-corpus.sh` checks that the collection is green, has the
manifest's vector size (and `corpus.json`'s point count when it is that collection), moves the
alias in one request and reads it back; a failed check changes nothing. If the corpus came with
a new image, roll that back too: `deploy/host/deploy.sh "$(cat /opt/elden-path/last-good)"`.

The previous collection is kept until the next milestone. Both fit under Qdrant's 1.5 GB cap: in
the local rehearsal (2026-12-04), two copies of today's corpus showed 304 MiB in `docker stats`,
three 680 MiB (182 MiB of it Qdrant's own memory, the rest file cache the kernel gives back under
the cap). At the next milestone, delete the old one with
`curl -X DELETE http://127.0.0.1:6333/collections/<name>`, after checking
`curl -s http://127.0.0.1:6333/aliases`: never delete the alias's target.

**One-time alias creation** (a step of the M4b rollout, before the M4b deploy):
`deploy/host/switch-corpus.sh elden_ring`. The alias then points at the collection served today,
so the M4b image, which reads `elden_ring_live`, serves the same corpus.

## Backups and the restore drill

- `elden-backup.timer` (12:30 UTC): `pg_dump` → `pg/` offsite, 30 days kept (3 on the VM), with
  the row counts taken at backup time.
- `elden-prune.timer` (12:45 UTC): deletes anonymous conversations idle > `RETENTION_DAYS` (90).
- The corpus only changes with a new build: take its snapshot (`build_corpus.py snapshot`),
  update `corpus.json`, upload it under `corpus/`.
- **Restore drill** — `deploy/host/restore-drill.sh` restores the newest dump and the corpus into
  scratch copies, checks them against live, prints the recovery time, and deletes the copies.

| Date | Where | Result | Recovery time |
| --- | --- | --- | --- |
| 2026-12-01 | local rehearsal (WSL, local directory as offsite) | PASS | 20 s (Postgres 3 s, corpus 15 s) |
| 2026-12-02 | VM, OCI Object Storage | PASS | 70 s (Postgres 3 s, corpus 66 s) |

Check timers and the last runs: `systemctl list-timers 'elden-*'`, `journalctl -u elden-backup -n 50`.
A failed backup only shows there for now (no alert yet).

## First-time setup

Each step prints PASS/FAIL; don't continue past a FAIL.

1. **OCI console** (the VM's compartment):
   - Security list / NSG of the VM's subnet: ingress TCP 80, TCP 443, UDP 443 from `0.0.0.0/0`.
   - Bucket `elden-path-backups` (private, standard tier, in the VM's region); note the
     **Namespace** on its page for `.env`.
   - Dynamic group `elden-path-vm`, matching rule `instance.id = '<the VM's instance OCID>'`.
   - Policy (in the bucket's compartment):

     ```text
     Allow dynamic-group elden-path-vm to read buckets in compartment <compartment> where target.bucket.name = 'elden-path-backups'
     Allow dynamic-group elden-path-vm to manage objects in compartment <compartment> where target.bucket.name = 'elden-path-backups'
     ```

     If the bucket is in the root compartment, write `in tenancy` instead of
     `in compartment <compartment>`. (In an identity domain other than Default, write
     `dynamic-group '<domain>'/'elden-path-vm'`.)
2. **DNS** (Hostinger, zone `seifdouida.me`): `A  api.eldenpath  <VM public IP>`, TTL 300.
   Wait until `nslookup api.eldenpath.seifdouida.me` returns the VM's IP **before** step 5
   (Caddy needs it to get a certificate).
3. **GitHub**: after the first image build on `main`, Packages → `elden-path-api` → Package
   settings → visibility **Public** (packages start private; the VM pulls anonymously). The
   repo variables that switch the watchers on come last (step 10): set earlier, the uptime
   check opens an issue as soon as it runs while the API isn't up yet.
4. **VM**:

   ```bash
   sudo mkdir -p /opt/elden-path && sudo chown "$USER": /opt/elden-path
   git clone https://github.com/Seif-Douida/Elden-Lore.git /opt/elden-path/repo
   cp /opt/elden-path/repo/deploy/env.example /opt/elden-path/.env && chmod 600 /opt/elden-path/.env
   cd /opt/elden-path
   sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 24)/" .env
   read -rsp 'GOOGLE_API_KEY (hidden): ' K; echo; sed -i "s|^GOOGLE_API_KEY=.*|GOOGLE_API_KEY=$K|" .env; unset K
   sed -i "s/^OCI_REGION=.*/OCI_REGION=$(curl -fsS -H 'Authorization: Bearer Oracle' http://169.254.169.254/opc/v2/instance/canonicalRegionName)/" .env
   sed -i "s/^OCI_NAMESPACE=.*/OCI_NAMESPACE=<namespace from the bucket page>/" .env
   sudo /opt/elden-path/repo/deploy/host/bootstrap.sh --dry-run   # what it would change
   sudo /opt/elden-path/repo/deploy/host/bootstrap.sh             # swap, host firewall, dirs, timers
   ```

   The secrets never appear on screen or in the shell history. To check `.env` without
   printing them (48 characters for the password):

   ```bash
   for k in POSTGRES_PASSWORD GOOGLE_API_KEY; do v=$(grep -E "^$k=" .env | cut -d= -f2- | sed 's/ *#.*//'); echo "$k: ${#v} chars"; done
   ```

5. **Deploy**: `deploy/host/deploy.sh <sha>` (empty Qdrant is fine; the warm-up just logs a miss).
6. **Corpus**: copy the snapshot to `/opt/elden-path/backups/` (`scp`; on a slow uplink an
   interrupted copy resumes with `sftp` → `reput <local> <remote>`), then
   `deploy/host/restore-corpus.sh /opt/elden-path/backups/<file>` (checks sha256, points,
   dimension, a search, and waits up to 10 min while Qdrant re-optimizes: status yellow → green),
   then `deploy/host/switch-corpus.sh <collection>` (the alias the API reads; from M4b on),
   then copy it to the bucket, where the restore drill finds it:

   ```bash
   bash -c 'source /opt/elden-path/repo/deploy/host/lib.sh; rclone copy "/backups/<file>" "$(remote)/corpus/" && rclone lsf "$(remote)/corpus/"'
   ```

7. **Check from outside**: `python deploy/checks/canary.py https://api.eldenpath.seifdouida.me`.
8. **Website**: Vercel → `NEXT_PUBLIC_API_URL=https://api.eldenpath.seifdouida.me` (Production),
   add the domain `eldenpath.seifdouida.me` (CNAME at Hostinger as Vercel shows), redeploy.
9. **Backups**: `deploy/host/backup.sh`, then `deploy/host/restore-drill.sh`; record it above.
10. **Watchers**: repo variables `API_URL=https://api.eldenpath.seifdouida.me` and
    `FRONTEND_URL=https://eldenpath.seifdouida.me` (Settings → Secrets and variables → Actions →
    Variables), then run `uptime.yml` and `canary.yml` once by hand (Actions tab).

## Troubleshooting

- **No certificate / `https://api…` unreachable**: DNS must resolve to the VM; port 80 must be
  open end to end (OCI security list **and** host firewall: `sudo iptables -S INPUT`); then
  `docker compose -p elden-path logs caddy`. Let's Encrypt rate-limits repeated failures.
- **API unhealthy**: `docker compose -p elden-path logs --tail 100 api migrate`. A failed `migrate`
  blocks the API on purpose.
- **Answers slow or failing**: `curl -s https://api.eldenpath.seifdouida.me/health` →
  `llm_cooling` lists the models being skipped after a failure, why (`unavailable`, `timeout`,
  `rate_limited`, `quota_day`, `gone`) and the seconds left; `docker compose -p elden-path logs
  api | grep llm.fallback` shows each fallback. To change the model order, set `GEN_TIER_ORDER` /
  `ROUTER_TIER_ORDER` in `/opt/elden-path/.env` (comma-separated model ids), then
  `deploy/host/deploy.sh <current sha>`.
- **Answers worse than usual, `/health` → `reranker` not `ready` or `backup`**: `cooling` passes by itself
  (a 429, 5xx, timeout or lost connection from the decision model); `failed` means it didn't
  load at startup (`docker compose -p elden-path logs api | grep rerank`), usually a missing
  `GOOGLE_API_KEY`; `gone` means Google retired or renamed `gemini-decision-1` (the uptime
  `models` issue lists it as `rerank:gemini-decision-1`; it is re-tried hourly) and the backup is
  out too. Each question still gets the boost order. `RERANK_ENABLED=0` + redeploy turns it off on
  purpose; a new first model needs a code change and a new pre-registered check.
- **`/health` → `reranker` is `backup`**: the first decision model is paused or gone and the backup
  ranks, so answers stay as good. `llm_cooling` and `llm_gone` say which. If it is gone for good, make
  the backup the first model in a PR (`MODEL` in `backend/core/dm_reranker.py`).
- **A `models` issue is open**: Google answered 404/410 for a configured model (retired or
  renamed). The API skips it for the next one and retries it hourly, so the site keeps answering;
  `/health` → `llm_gone` lists it until it answers again or the API restarts. The issue body
  (`deploy/checks/models_report.py`, from `/health/models`) lists the models Google offers that
  aren't configured, and the fix: new `GEN_TIER_ORDER` / `ROUTER_TIER_ORDER` / `DECISION_MODEL` in
  `.env`, redeploy, then the same change to the defaults in `backend/core/llm.py`. It closes on
  the next uptime run where nothing is gone. Detection needs traffic: the daily canary provides
  it.
- **Visitors all share one rate limit**: Caddy's access log must show public client IPs
  (`docker compose -p elden-path logs caddy | grep remote_ip`).
- **Backups fail with an auth error**: the dynamic group / policy (step 1), `OCI_NAMESPACE` and
  `OCI_REGION` in `.env`; rclone runs as a container and reaches OCI's metadata service through the
  host. OCI answers "bucket not found" both when it doesn't exist and when the VM may not read it.
  An upload that fails on `CreateBucket` / `InvalidCompartmentId` means rclone tried to create the
  bucket: `no_check_bucket = true` in `host/rclone.conf` stops that (the bucket is made by hand).
- **A scheduled workflow stopped running**: GitHub disables scheduled workflows after 60 days
  without repository activity. The canary re-enables both daily, but if one shows "disabled" in the
  Actions tab, enable it there.
- **Memory**: `docker stats --no-stream`. Oracle reclaims Always Free VMs idle for 7 days (CPU,
  network and memory all under 20%); this stack keeps memory above that line.

## Rehearsing locally

The same files run on Docker Desktop (WSL2): build the image (`docker build -t
ghcr.io/seif-douida/elden-path-api:sha-abc1234 .`), use an env file with `API_DOMAIN=localhost`, and
run the host scripts with `ELDEN_ROOT=<dir> ELDEN_REPO=<repo> ELDEN_SKIP_CHECKOUT=1
ELDEN_LOCAL_IMAGE=1 BACKUP_TARGET_DIR=<dir>`. Stop the dev Qdrant first (`docker compose stop
qdrant`): both use port 6333.
