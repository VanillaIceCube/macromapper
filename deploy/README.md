# 🐳 MacroMapper deployment

[Local development](#-local-development) · [Production releases](#-production-releases) · [Verification and recovery](#-verification-and-recovery)

<a id="scope-and-ownership"></a>

## 🧭 Scope and ownership

MacroMapper owns its local Docker profiles, production services, environment and readiness checks. Infrastructure owns the shared gateway, TLS and release launcher.

<a id="-structure"></a>

| File or folder | Purpose |
| --- | --- |
| [`.env.example`](.env.example) | Local defaults to copy into the private `deploy/.env` file. |
| [`compose.hotswap.yml`](compose.hotswap.yml) | Source mounts and live reload over HTTP. |
| [`compose.yml`](compose.yml) and [`nginx.conf`](nginx.conf) | Locally built images behind an HTTPS proxy. |
| [`production/`](production/) | Production Compose file, app policy and shared release tools. |
| [`tests/`](tests/) | Release, configuration and database integrity checks. |

## 💻 Local development

Choose hot-swap Docker for editing source or standalone HTTPS for testing built images. Run the commands below from the repository root. Both Docker profiles read `deploy/.env`, set the hosts, origins, and trusted proxy addresses, and bind the same SQLite file with `create_host_path: false`. A direct Django run reads `backend/.env` and supports its own database path. Initialize missing files before starting either profile. If the database path is a directory, inspect it before continuing.

```powershell
if (-not (Test-Path deploy/.env)) { Copy-Item deploy/.env.example deploy/.env }
if (-not (Test-Path deploy/db.sqlite3)) { New-Item -ItemType File -Path deploy/db.sqlite3 }
if (-not (Test-Path deploy/db.sqlite3 -PathType Leaf)) { throw "deploy/db.sqlite3 must be a file; inspect any directory before continuing." }
```


### Local Docker with `macromapper.localhost`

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


### Standalone HTTPS and image checks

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

<a id="-configuration-and-routing"></a>

### Configuration and routing

Compose sets local origins. The example selects console email. Reset messages stay in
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


### Local persistence and troubleshooting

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

<a id="-local-estimation-key"></a>

### Local estimation key

Leave `MACROMAPPER_OPENAI_API_KEY` unset for ordinary local work and mock paid calls in tests. Catalog and manual diary work need no key. For expressly approved live development, use only an operator-approved development credential in ignored `deploy/.env` and recreate the backend. The local example allows 45 seconds per estimate. [Application credentials and budget setup](../docs/SETUP.md#application-credentials)

<a id="vite-build-interface"></a>

<a id="-mcp-integration"></a>

### MCP integration

Set `DJANGO_MCP_ENABLED=1` in `deploy/.env` and recreate the backend container. The running frontend discovers the backend’s MCP profile when the page loads.

To connect ChatGPT, use a publicly reachable HTTPS origin or tunnel. Match the issuer, allowed host and CSRF origin to that URL, and use a local test database and client registration. [MCP setup](../backend/apps/mcp/README.md)

### Development dependency reproducibility

Build from the `backend/` and `frontend/` contexts. Each Dockerfile in their `docker/` subdirectories has a matching `.dockerignore` whose paths are relative to the context. Update the production and development image digests together and verify them with a disposable build. When updating uv, verify its wheel hashes for every platform in the pinned Python image. [Backend Dockerfiles](../backend/docker/) · [Frontend Dockerfiles](../frontend/docker/)

Restart the backend after changing `uv.lock`. The development container runs `uv run --locked` against `/opt/venv`, outside the source mount. Development and production both run Uvicorn. Production uses one ASGI worker. `DJANGO_MCP_ENABLED` controls the connector routes and OAuth setup independently of server startup. Keep `--no-proxy-headers` so only the application validates the gateway against `DJANGO_TRUSTED_PROXY_IPS`.

After changing `package-lock.json`, refresh the development stack’s `frontend_node_modules` volume and restart Vite:

```powershell
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml exec -T frontend npm ci
docker compose --env-file deploy/.env -f deploy/compose.hotswap.yml restart frontend
```

If the frontend is stopped, use `run --rm --no-deps frontend npm ci` with the same Compose options, then start it. Keep the volume private to this checkout.

## 🚀 Production releases

Public issue reporting uses Clerk Kent. Configure its repository variables and secret before enabling it in a release. [Feedback deployment](../docs/FEEDBACK.md#production-release)

MacroMapper serves `https://macromapper.judeandrewalaba.com`. Its backend trusts the gateway at `172.20.0.3`. Infrastructure maintains the launcher used by this app. [Shared release guide](https://github.com/VanillaIceCube/infrastructure/blob/main/deploy/README.md)

### Release sequence

The [deployment workflow](../.github/workflows/ci-deploy.yml) uploads the app’s Compose file, configuration and environment into a private incoming directory for each attempt. Infrastructure promotes the shared gateway separately and verifies the reviewed source, the executing workflow, and the identities of the original and retrying actors. [Gateway promotion policy](https://github.com/VanillaIceCube/infrastructure/blob/main/gateway/README.md#operations)

```mermaid
flowchart TD
    promote["Owner promotes reviewed source to env-prod"] --> build["Verify shared files against Infrastructure main, build images and record digests"]
    build --> upload["Verify the SSH host key and upload the private bundle"]
    upload --> preflight["Validate the bundle, host and networks, then pull images by digest"]
    preflight --> backup["Stop both web services, then verify the database and container backup"]
    backup --> migrate["Run Django deployment checks and migrations"]
    migrate --> start{"Do both services start and pass network and readiness checks?"}
    start -->|Yes| accept["Accept the release"]
    start -->|No| stop["Stop both web services and fail the release"]
```

The launcher checks the backend directly and exercises the public routes. A failed startup or exhausted readiness check takes this app offline. The gateway and other apps continue serving.

### Food and diary contract changes

Release the frontend, backend and MCP tools from the same reviewed revision. The gateway forwards `/api/*` without rewriting food or diary routes. Keep the verified pre-migration database backup and both matching image digests. Migrate before starting either service. `foods.0018` updates stored verification labels, `foods.0019` removes the visibility default for new records and `estimates.0013` converts nested revision data. Conflicting field values require inspection before retry.

Apply `foods.0020` and `foods.0021` together. They add optional client model details and update [food provenance](../backend/README.md#nutrition-evidence) on evidence records and nested proposal revisions. Verify that the refreshed MCP `food.create` schema offers `user_entered` and `external_ai_estimate`. Only MacroMapper assigns `internal_ai_estimate`.

On a disposable database, sign in with a test account. Check `/api/food-items/` and `/api/meal-entries/daily/?entry_date=YYYY-MM-DD` with a real date. Verify that the daily response contains `meal_entries` and that saving and reopening a meal retains its `title`, `meal_items` and nutrient totals. Check visibility from a second account. Refresh the MCP tool list and operation schemas. Older clients must reload or upgrade. Old pending approvals cannot execute and used request IDs remain reserved.

If recovery requires the preceding contract, restore both images and their matching database backup together. Reconcile writes made since the backup before accepting new traffic. [Recovery procedure](#recovery-after-a-failed-release) · [API reference](../backend/README.md#food-catalog-api)

### GitHub Deployment records

Open MacroMapper's **Deployments → production** to find the outcome and exact Actions attempt for an owner-authorized release. The Actions run includes the frontend and backend image digests when the build produced them. After verifying a manual restore, use **Record production deployment** on `main` to record the restored release. [Deployment reporting and recovery](https://github.com/VanillaIceCube/infrastructure/blob/main/deploy/README.md#github-deployment-records)

### Host preparation and activation

Before creating or changing production directories, lock files, or shared networks, get approval from the operator responsible for that host.

Provision the app’s private `DEPLOY_PATH` and `incoming/` directory, owned by the deployment identity with mode 0700. For a first deployment, supply the existing nonempty database at `$DEPLOY_PATH/db.sqlite3`. Subsequent releases use the adopted `sqlite/db.sqlite3`. Preserve its ownership and mode. Provision `/var/lib/jude-deploy-locks` (0700) with private `maintenance.lock` and `macromapper.lock` files (0600). The shared gateway and the external networks declared in the Compose file must exist. An app’s first launch can attach its own services to those networks.

The workflow executes this command on the host with its unique incoming bundle.

```sh
python3 "$DEPLOY_PATH/incoming/$RELEASE_ID/release.py" \
  --root "$DEPLOY_PATH" --bundle "$DEPLOY_PATH/incoming/$RELEASE_ID"
```

### Production configuration

Set the services, domain, networks, database and readiness probes in [app.json](production/app.json). [compose.yml](production/compose.yml) defines the containers. The release workflow resolves Infrastructure's `main` once per check and compares the launcher, builder, tests and rendered workflow with that revision. Add app-specific Actions inputs under `workflow.extra_env`.

Gateway preflight requires every app route network and rejects unknown attachments. List permitted companion networks in `gateway.allowed_networks`. An approved companion network may be absent.

<a id="application-maintenance"></a>

| GitHub Actions input | Values |
| --- | --- |
| Connection variables | `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_PATH` and the independently verified SSH host key fingerprint in `DEPLOY_HOST_FINGERPRINT`. `DEPLOY_PORT` defaults to `22`. |
| Required secrets | `DEPLOY_SSH_KEY`, `DJANGO_SECRET_KEY`, `DJANGO_EMAIL_HOST_KEY` and `MACROMAPPER_OPENAI_API_KEY`. [Estimation key setup and rotation](../docs/SETUP.md#application-credentials) |
| Required email variables | `DJANGO_DEFAULT_FROM_EMAIL` and `DJANGO_EMAIL_BACKEND`. Select `anymail.backends.resend.EmailBackend` or `django.core.mail.backends.smtp.EmailBackend`. |
| Optional SMTP variables | `DJANGO_EMAIL_HOST` (`smtp.resend.com`), `DJANGO_EMAIL_PORT` (`587`), `DJANGO_EMAIL_USE_TLS` (enabled) and `DJANGO_EMAIL_HOST_USER` (`resend`). |
| Email timeout | `DJANGO_EMAIL_TIMEOUT` defaults to 10 seconds for both SMTP and the Resend API. |

Production disables debug, sets explicit hosts and origins, mounts the private SQLite directory at `/data` and builds the frontend with an empty `VITE_API_BASE_URL` for same-origin requests. Serve `/`, `/auth/`, `/admin/` and `/api/` at the domain root. The bundle builder rejects overrides of fixed settings. Keep the release bundle private. Its raw env file preserves dollar signs, hashes and quotes in single-line values.

`macromapper.judeandrewalaba.com` uses `macromapper-backend` and `macromapper-frontend` on `macromapper-ingress` and `macromapper_default`. The trusted gateway peer is `172.20.0.3`.

`OPENAI_MEAL_ESTIMATION_MODEL` defaults to `gpt-5.6-luna` and applies to budgets set to **Server default**. Explicit [admin model choices](../backend/README.md#monthly-ai-spending) take effect without redeploying. `OPENAI_MEAL_ESTIMATION_TIMEOUT` accepts a positive budget of up to 110 seconds and defaults to 110. The local and production proxies allow 120 seconds. Confirm the Infrastructure vhost and the effective Cloudflare timeout support that budget before rollout. [Backend estimate behavior](../backend/README.md#meal-estimate-settings) · [Cloudflare connection limits](https://developers.cloudflare.com/fundamentals/reference/connection-limits/)

During release verification, run a delayed estimate alongside an authenticated API read. A controlled provider timeout should return JSON 503, leave the worker running and create no late proposal.

### Production MCP

The production MCP profile uses MacroMapper’s issuer. Check that authorization-server and protected-resource discovery return JSON with the exact app-origin issuer and `/mcp` resource. An unauthenticated MCP request must return 401 with the app’s resource metadata challenge. Client registration, owner consent, and plugin installation are separate from a launch. See the [app MCP guide](../backend/apps/mcp/README.md).

### Public feedback and SQLite

The first release with directory-backed SQLite moves the existing database to `$DEPLOY_PATH/sqlite/db.sqlite3` after stopping writers and verifying its backup. Production settings point Django to `/data/db.sqlite3` inside the web container.

On upgrades, [retire the old feedback service](https://github.com/VanillaIceCube/infrastructure/blob/main/deploy/README.md#retire-the-feedback-service) before migration. The app publishes directly with the [GitHub App credentials](../docs/FEEDBACK.md#production-release).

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

After Infrastructure changes shared release files on `main`, run `python3 deploy/production/build_bundle.py --check-parity --sync` and review the diff. CI checks the copies and stops on drift.

From the repository root, verify the shared files and run the release tests using a disposable Linux Docker environment.

```sh
python3 deploy/production/build_bundle.py --check-parity
python3 -m unittest discover -s deploy/tests -v
```

For live acceptance, confirm the deployed image digests, direct backend response, public HTML and authenticated API boundary against [`app.json`](production/app.json). Use the declared public probes for the app’s enabled profile. Record the reviewed source and observed readiness in the deployment run.

### Recovery after a failed release

The private `$DEPLOY_PATH/incoming/$RELEASE_ID/before-migration/` directory holds the verified database, loadable container archives and their runtime settings. Each retry keeps its own copy. Infrastructure documents archive retention and manual recovery. A failed deployment leaves the database in place. Preserve any reported SQLite journal and its writer container for the database owner. Check for writes accepted since the backup before any manual restore. [Backup and recovery procedure](https://github.com/VanillaIceCube/infrastructure/blob/main/deploy/README.md#pre-migration-backup)

<a id="-further-reading"></a>
<a id="-reference"></a>

### Related guides

- [Backend configuration](../backend/README.md).
- [Frontend development](../frontend/README.md).
