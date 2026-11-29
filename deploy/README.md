# 🐳 MacroMapper deployment

[Local development](#-local-development) · [Production releases](#-production-releases) · [Verification and recovery](#-verification-and-recovery)

## 🧭 Scope and ownership

MacroMapper owns its local Docker profiles, production services, environment and readiness checks. Infrastructure owns the shared gateway, TLS and release launcher.

<a id="-structure"></a>

| File or folder | Purpose |
| --- | --- |
| [`.env.example`](.env.example) | Local defaults to copy into the private `deploy/.env` file. |
| [`compose.hotswap.yml`](compose.hotswap.yml) | Source mounts and live reload over HTTP. |
| [`compose.yml`](compose.yml) and [`nginx.conf`](nginx.conf) | Locally built images behind an HTTPS proxy. |
| [`production/`](production/) | Production Compose file, app policy and pinned release tools. |
| [`tests/`](tests/) | Release, configuration and database integrity checks. |

## 💻 Local development

Choose hot-swap Docker for editing source or standalone HTTPS for testing built images. Run the commands below from the repository root. Both profiles use `deploy/.env` and bind the same SQLite file with `create_host_path: false`. Initialize missing files before starting either profile. If the database path is a directory, inspect it before continuing.

```powershell
if (-not (Test-Path deploy/.env)) { Copy-Item deploy/.env.example deploy/.env }
if (-not (Test-Path deploy/db.sqlite3)) { New-Item -ItemType File -Path deploy/db.sqlite3 }
if (-not (Test-Path deploy/db.sqlite3 -PathType Leaf)) { throw "deploy/db.sqlite3 must be a file; inspect any directory before continuing." }
```

<a id="local-docker-with-macromapperlocalhost"></a>

### 💻 Local Docker with `macromapper.localhost`

After [preparing the local files](#-local-development), start both services and migrate the database.

```powershell
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml up --build -d
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml exec -T backend python manage.py migrate
```

Open `http://macromapper.localhost:3000`; the backend is
`http://macromapper.localhost:8000`. Both ports bind to localhost. Override them
with `MACROMAPPER_DEV_FRONTEND_PORT` and `MACROMAPPER_DEV_BACKEND_PORT`
in `deploy/.env`. The frontend API URL, CSRF/CORS origins and MCP origin follow
those ports. Vite listens on its container interface with `HOST=0.0.0.0`.

This profile mounts both source trees, runs Uvicorn/Vite autoreload, forces debug
mode and trusts no forwarded proxy headers. It supplies a stable development-only
signing-key fallback when the local key is blank. Production requires its own key.
No certificate, Nginx or shared local ingress is needed.

<a id="standalone-https-and-image-checks"></a>

### 🔐 Standalone HTTPS and image checks

Use the [same local files](#-local-development) for HTTPS. Stop the hot-swap stack before switching profiles.

Set a nonblank private `DJANGO_SECRET_KEY` in `deploy/.env` for stable sessions.
Install `mkcert`; reuse existing certificates or create the first local pair:

```powershell
New-Item -ItemType Directory -Path certs -Force | Out-Null
mkcert -cert-file certs/origin.pem -key-file certs/origin.key "macromapper.localhost" localhost 127.0.0.1 ::1
docker compose --env-file deploy/.env -f deploy/compose.yml up --build -d
docker compose --env-file deploy/.env -f deploy/compose.yml exec -T backend python manage.py migrate
```

Open `https://macromapper.localhost`. Install your local mkcert CA if the browser
does not trust the certificate. Certificates stay in ignored `certs/`.
Compose builds the existing production Dockerfiles from this checkout using
local `:latest` image names. The frontend API build argument is blank for
same-origin requests. Production selects immutable image digests independently.

Only the proxy publishes HTTP 80 and HTTPS 443, both on localhost. Backend and
frontend publish no host ports; direct HTTP access belongs to the development
profile. The frontend shares a network with the proxy. The backend uses an
internal private proxy network and separate outbound network, trusting only the
proxy's exact address `172.30.89.2`. Bind mounts require existing files/directories
and never auto-create a SQLite directory, certificate directory or proxy file.

For a second local stack, set these app-specific values in `deploy/.env`:

```env
MACROMAPPER_HTTP_PORT=8080
MACROMAPPER_HTTPS_PORT=8443
MACROMAPPER_HTTPS_ORIGIN=https://macromapper.localhost:8443
```

Update `HTTPS_ORIGIN` whenever changing the HTTPS port. This origin drives HTTP
redirects, password-reset links, OAuth/MCP metadata and trusted CSRF/CORS origins.
Nginx preserves the browser's Host port and relative slash redirects.
`MACROMAPPER_CERTS_DIR` selects another existing certificate directory; relative
paths resolve from `deploy/`. Private subnets differ per app so all three stacks
can coexist. If another local network conflicts, review this app's subnet,
proxy/backend addresses and exact proxy trust together in Compose.

<a id="routing-and-persistence"></a>

### ⚙️ Configuration and routing

The env example uses localhost origins and console email. Reset messages stay in
local logs unless you explicitly configure a real backend. Keep real credentials
in ignored `.env`; never add them to `.env.example`.

Both profiles override their own URL, database and proxy settings. Direct HTTP
trusts no proxy; HTTPS trusts the exact private Nginx address. Nginx replaces
client-supplied forwarded metadata with its actual TLS scheme/client address and
clears forwarded-host headers. Routes are consistent across apps:

- `/mcp` and `/.well-known/*` reach the backend; MCP streaming is unbuffered.
- `/api/*`, `/auth/*`, `/admin/*` and Django admin/DRF static files reach the backend.
- Frontend pages and deep links reach the frontend image.

API, auth, admin, MCP and discovery responses carry `Cache-Control: no-store`.
The upstream read timeout is 120 seconds. WebSocket upgrade headers are sent only
for actual upgrade requests. Official Nginx startup expands only
`LOCAL_SERVER_NAME` and `LOCAL_HTTPS_ORIGIN`; Nginx request variables remain intact.
Production ingress, Cloudflare, certificates and trust remain Infrastructure-owned.

<a id="local-persistence-and-troubleshooting"></a>

### 🛟 Local persistence and troubleshooting

Both profiles persist SQLite at `deploy/db.sqlite3`. Never replace existing data
with an empty file. If Docker previously created a directory there, stop the
stack and inspect/back up its contents before correcting the bind. Production
uses the approved application database bind and writer checks;
review managed-database adoption before adding backend replicas.

```powershell
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml ps
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml logs --tail 100 backend frontend
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml down
```

Stop the other profile before switching; both mount the same SQLite file. Use
the matching Compose filename for every command. Recreate containers after env
changes with `up -d --force-recreate`; a restart does not reload env files.
If needed, add `127.0.0.1 macromapper.localhost` to your local hosts file.

### 🔑 Local estimation key

Set `MACROMAPPER_OPENAI_API_KEY` in ignored `deploy/.env` to the
`Local · Application · AI Estimate` key from `MacroMapper Development`, then
recreate the backend. Console email and catalog-only work need no provider key.
The example keeps a 45-second local AI budget; the backend allows at most 110
seconds, leaving room inside the 120-second proxy timeout. Production uses a
separate key and private release inputs. See the
[credential guide](../docs/SETUP.md#application-credentials).

<a id="vite-build-interface"></a>

### 🔌 MCP integration

The app-owned connector is opt-in locally. Set `DJANGO_MCP_ENABLED=1` in
`deploy/.env` and recreate development containers or rebuild the HTTPS stack.
Compose applies the same flag to `VITE_MCP_ENABLED`, so the UI and backend agree.
Template supplies sample tools; MacroMapper supplies domain tools.

Both profiles supply matching MCP/backend origins. Direct development serves
ASGI with no trusted proxy. ChatGPT connection testing requires a reachable HTTPS
origin or secure tunnel with consistent issuer, allowed host and CSRF origin;
`.localhost` itself is workstation-only. Keep local test databases and client
registrations separate from production. See the
[MCP framework and app guide](../backend/apps/mcp/README.md).

<a id="development-dependency-reproducibility"></a>

### 📦 Development dependency reproducibility

Both backend Dockerfiles install uv using isolated, binary-only pip with reviewed
SHA-256 hashes from [PyPI's uv 0.13.8 release](https://pypi.org/pypi/uv/0.13.8/json).
The allowlist covers every platform in the pinned Python image: Linux amd64,
arm/v7, arm64/v8, 386 and ppc64le. Unlisted artifacts, altered wheels and source
distributions fail installation. Requirements are passed through stdin; update
the version and all compatible wheel hashes together after artifact verification.

Development images pin reviewed multi-platform Node 26 and Python 3.12
registry digests. Frontend production and development builders use the same
immutable Node 26 digest. Refresh matching tags/digests together after registry
verification and a disposable build/configuration check.

Backend images use the reviewed Python 3.12 base and uv 0.13.8. The project
lockfile supplies production dependencies; development includes the tooling group.
The environment lives at `/opt/venv`, outside the source bind mount. Restart the
backend after changing the lockfile so `uv run --locked` synchronizes dependencies.
Host `.venv/` files are excluded from the image build. Conda is no longer required.
Template and MacroMapper production startup selects Uvicorn when
`DJANGO_MCP_ENABLED=1` and otherwise retains its app-owned Gunicorn profile.
Notoli always uses Uvicorn. Local development uses Uvicorn in all three apps.

Backend production/development Dockerfiles live in `backend/docker/`; frontend
Dockerfiles and Nginx configuration live in `frontend/docker/`. Build contexts
remain `backend/` and `frontend/`; Compose and CI select each Dockerfile explicitly.

Both application contexts keep their Dockerfile-specific ignore files under
`docker/`: `Dockerfile.dockerignore` and `Dockerfile.hotswap.dockerignore`. Docker
selects the file matching the explicitly selected Dockerfile. Patterns remain
relative to `backend/` or `frontend/`, and the frontend Nginx/entrypoint files
remain included. There is no context-root `.dockerignore`.

The frontend starts Vite directly with `npm start`. Source hot reload and the
persistent `frontend_node_modules` volume remain. Dependency changes require a
manual install in the running frontend container, followed by a restart:

```powershell
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml exec -T frontend npm ci
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml restart frontend
```

If the frontend is stopped, use `run --rm --no-deps frontend npm ci` with the same
Compose options, then start it again. Keep one dependency volume per checkout.

## 🚀 Production releases

MacroMapper serves `https://macromapper.judeandrewalaba.com`. Its backend trusts the gateway at `172.20.0.3`. Infrastructure maintains the launcher used by this app. [Pinned release guide](https://github.com/VanillaIceCube/infrastructure/blob/51a48938ab24c11c4fe14a6e8d1becfce9936595/deploy/README.md)

### Release sequence

The [deployment workflow](../.github/workflows/ci-deploy.yml) uploads the app’s Compose file, configuration and environment into a private incoming directory for each attempt.

```mermaid
flowchart TD
    promote["Owner promotes reviewed source to env-prod"] --> build["Verify the shared pin, build images and record digests"]
    build --> upload["Verify the SSH host key and upload the private bundle"]
    upload --> preflight["Validate the bundle, host and networks, then pull images by digest"]
    preflight --> backup["Stop this app and back up its database and existing containers"]
    backup --> migrate["Run Django deployment checks and migrations"]
    migrate --> start{"Do both services start and pass network and readiness checks?"}
    start -->|Yes| accept["Accept the release"]
    start -->|No| stop["Stop both app services and fail the release"]
```

The launcher checks the backend directly and exercises the public routes. A failed startup or exhausted readiness check takes this app offline. The gateway and other apps continue serving.

### Host preparation and activation

Provision the app’s private `DEPLOY_PATH` and `incoming/` directory, owned by the deployment identity with mode 0700. Supply the existing, nonempty SQLite file at `$DEPLOY_PATH/db.sqlite3`. Preserve its ownership and mode. Provision `/var/lib/jude-deploy-locks` (0700) with private `maintenance.lock` and `macromapper.lock` files (0600). The shared gateway and the external networks declared in the Compose file must exist. An app’s first launch can attach its own services to those networks.

The workflow executes this command on the host with its unique incoming bundle.

```sh
python3 "$DEPLOY_PATH/incoming/$RELEASE_ID/release.py" \
  --root "$DEPLOY_PATH" --bundle "$DEPLOY_PATH/incoming/$RELEASE_ID"
```

### Production configuration

[app.json](production/app.json) owns the app's services, container names, domain,
environment, networks, database and readiness policy; [compose.yml](production/compose.yml)
defines its two services. Common release and bundle code has no app-name branches.
The gateway section describes this app's route networks and trusted peers.
`gateway.allowed_networks`, when present, lists all approved gateway attachments;
otherwise only this app's route networks are allowed. Unknown attachments and
missing app routes fail preflight; approved companion routes may be absent.
Infrastructure's `gateway/scripts/check_host.py` retains detailed full-host topology checks.
`workflow.extra_env` adds only app-specific Actions inputs;
all frontend builds use `VITE_API_BASE_URL=` for same-origin API requests.
The `shared_source` field pins the reviewed Infrastructure commit. The release workflow checks its code, tests and rendered workflow against that revision.

| GitHub Actions input | Values |
| --- | --- |
| Connection variables | `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_PATH` and the independently verified SSH host key fingerprint in `DEPLOY_HOST_FINGERPRINT`. `DEPLOY_PORT` defaults to `22`. |
| Required secrets | `DEPLOY_SSH_KEY`, `DJANGO_SECRET_KEY`, `DJANGO_EMAIL_HOST_KEY` and `MACROMAPPER_OPENAI_API_KEY`. |
| Required email variables | `DJANGO_DEFAULT_FROM_EMAIL` and `DJANGO_EMAIL_BACKEND`. Select `anymail.backends.resend.EmailBackend` or `django.core.mail.backends.smtp.EmailBackend`. |
| Optional SMTP variables | `DJANGO_EMAIL_HOST` (`smtp.resend.com`), `DJANGO_EMAIL_PORT` (`587`), `DJANGO_EMAIL_USE_TLS` (enabled) and `DJANGO_EMAIL_HOST_USER` (`resend`). |
| Email timeout | `DJANGO_EMAIL_TIMEOUT` defaults to 10 seconds for both SMTP and the Resend API. |

The bundle builder applies required, default and fixed settings from `app.json`;
incompatible explicit overrides of fixed production settings fail. Debug is off,
hosts/origins are explicit and the database target is `/backend/db.sqlite3`.
Both apps and the template use domain-root routes, without a configurable Django
path prefix: frontend `/`, authentication `/auth/`, admin `/admin/`, APIs `/api/`.
Environment values use single-line raw env files, preserving literal dollar
signs, hashes and quotes. Keep credentials out of Git, public artifacts, Vite
variables and logs. Keep release bundles private.

MacroMapper domain: `macromapper.judeandrewalaba.com`; Compose service, container
and image names: `macromapper-backend` / `macromapper-frontend`. Both services
join `macromapper-ingress` and `macromapper_default`; the exact trusted gateway
peer is `172.20.0.3`. Notoli's separate networks and trusted peer remain under
Infrastructure's host topology checks rather than this app's release policy.

Optional `OPENAI_MEAL_ESTIMATION_MODEL` and `OPENAI_MEAL_ESTIMATION_TIMEOUT`
default to `gpt-5.6-luna` and a 110-second total AI budget in app policy. The timeout must
be greater than zero and at most 110 seconds; it covers sequential provider calls,
with SDK retries disabled. The production Docker image selects one Uvicorn ASGI worker when MCP is enabled;
its disabled branch uses one Gunicorn worker with four request threads and a
120-second liveness timeout. Local development Compose uses Uvicorn reload.
These server choices preserve the same application AI budget. At most two SDK calls run at once;
timed-out calls retain their slots until they finish, and excess AI requests
return a safe JSON 503. See [backend behavior](../backend/README.md).

The Infrastructure MacroMapper backend vhost must have `proxy_read_timeout 120s`
to avoid its former 60-second default terminating estimates. This gateway change
belongs to the separately authorized Infrastructure release; deploy it before
the app change. The local frontend/standalone proxies use the same 120-second
API read limit. The 110-second AI budget leaves response headroom within the gateway limit.
Confirm the zone's effective [Cloudflare proxy read timeout](https://developers.cloudflare.com/fundamentals/reference/connection-limits/)
during rollout. Verify a delayed estimate
and an ordinary authenticated API read concurrently, then a controlled timeout
returning JSON 503 without a worker restart or late proposal write.

### Production MCP

The production MCP profile uses MacroMapper’s issuer. Check that authorization-server and protected-resource discovery return JSON with the exact app-origin issuer and `/mcp` resource. An unauthenticated MCP request must return 401 with the app’s resource metadata challenge. Client registration, owner consent, and plugin installation are separate from a launch. See the [app MCP guide](../backend/apps/mcp/README.md).

### Application maintenance

The repository Actions secret `MACROMAPPER_OPENAI_API_KEY` supplies the production estimation credential. It takes effect on the next authorized app deployment. Keep credentials out of browser settings and confirm all active consumers have switched before revoking the previous key. [Credential rotation](../docs/SETUP.md#application-credentials)

Catalog corrections require explicit food IDs and source evidence. Preserve immutable versions, component references, diary snapshots and proposal history. Missing nutrients must remain distinguishable from zero.

## 🧪 Verification and recovery

<a id="non-deploying-repository-validation"></a>

<a id="-repository-validation"></a>

<a id="-checks"></a>

### Local checks

The repository validator renders all profiles with synthetic env values and rejects
public local bindings, backend exposure, automatic SQLite bind-path creation,
mismatched exact proxy trust and inconsistent HTTPS origins. It never starts
application containers or reads private local env/database/certificate contents.
See [workflow checks and validation](../docs/SETUP.md#-verify-locally).

### Release checks

From the repository root, verify the shared pin and run the release tests using a disposable Linux Docker environment.

```sh
python3 deploy/production/build_bundle.py --check-parity
python3 -m unittest discover -s deploy/tests -v
```

For live acceptance, confirm the deployed image digests, direct backend response, public HTML and authenticated API boundary against [`app.json`](production/app.json). Use the declared public probes for the app’s enabled profile. Record the reviewed source and observed readiness in the deployment run.

### Recovery after a failed release

The private `$DEPLOY_PATH/incoming/$RELEASE_ID/before-migration/` directory holds the verified database, loadable container archives and their runtime settings. Each retry keeps its own copy. Infrastructure documents archive retention and manual recovery. A failed deployment leaves the database in place. Preserve any reported SQLite journal and its writer container for the database owner. Check for writes accepted since the backup before any manual restore. [Backup and recovery procedure](https://github.com/VanillaIceCube/infrastructure/blob/51a48938ab24c11c4fe14a6e8d1becfce9936595/deploy/README.md#pre-migration-backup)

<a id="-further-reading"></a>
<a id="-reference"></a>

### Related guides

- [Backend configuration](../backend/README.md).
- [Frontend development](../frontend/README.md).
