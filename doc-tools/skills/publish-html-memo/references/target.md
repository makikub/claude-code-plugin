# Lab host contract

This reference is for the personal static host used by `publish-html-memo`. Read it when operating on the host repository; do not treat it as permission to create Cloudflare resources.

## Current target

- Host repository: `~/src/mklabos-lab`
- Canonical public prefix: `https://lab.mklabos.dev/`
- Legacy entrypoint: `https://mklabos.dev/lab/` redirects with HTTP 308 to the canonical root
- Expected custom domain: `lab.mklabos.dev`
- Expected legacy routes: exact `mklabos.dev/lab` and wildcard `mklabos.dev/lab/*`
- Existing portfolio root: `https://mklabos.dev/`
- The Lab Worker owns the custom-domain origin plus only the two legacy `/lab` routes on the portfolio hostname. The portfolio must continue to own `/` and all non-Lab paths on `mklabos.dev`.
- Static Assets must use Worker-first routing. The Worker owns legacy redirects, GET/HEAD enforcement, and the `X-Robots-Tag` response header for every `unlisted` slug recorded in the manifest.

The target repository and its `wrangler` configuration are authoritative at execution time. If the repository, Worker name, custom domain, route, or deployment destination differs from this contract, stop and report the mismatch. Do not repair it by creating or changing Cloudflare resources. The first creation of the Worker, custom domain, DNS, exact route, or wildcard route is bootstrap work requiring separate explicit approval.

## Local interface

The host is expected to expose a command that accepts a source file or directory outside the repository and stages a namespaced artifact without modifying that source. The interface is:

```text
pnpm run add:artifact -- <source> --slug <slug> --title <title> --description <description> --visibility <listed|unlisted>
```

Use the actual `package.json` script help and options in the target repository if they differ. The command should reject an existing slug/catalog collision, preserve unlisted entries out of the index, and make only intentional host-repository changes. It must not modify the source, create Cloudflare resources, or deploy.

The host reserves `lab` for the legacy routing boundary and `cdn-cgi` for Cloudflare-managed paths. Do not use either as an artifact slug.

The expected verification commands are:

```text
pnpm run check
pnpm run build
pnpm run preview
```

Use `pnpm run preview` for rendered review when needed. A prepare operation must not invoke deployment. If the directory is not a Git repository, use file-level diff/collision checks; do not initialize Git merely to satisfy this skill.

## Deployment interface

Deployment is normally:

```text
pnpm run deploy
```

Before using it, inspect the script to confirm it targets the existing Lab Worker and does not create the custom domain, DNS, exact route, or wildcard route, commit, or push. Deployment is permitted only after the user explicitly asks for it in the current turn; first-time bootstrap still needs separate approval.

After deployment, verify all of the following:

- `https://mklabos.dev/` still serves the portfolio;
- `https://mklabos.dev/lab/` returns HTTP 308 to `https://lab.mklabos.dev/`;
- `https://lab.mklabos.dev/` serves the canonical index;
- `https://lab.mklabos.dev/<slug>/` and its important assets load;
- the legacy wildcard redirects to the corresponding canonical artifact when configured.

A successful Worker deploy does not by itself prove that the custom domain and routes are attached correctly; HTTP checks are required.

## Artifact shape

The host implementation owns the exact staging directory and manifest schema. Keep the source-to-slug mapping and visibility metadata in that host-owned catalog; do not bypass it by manually editing generated output. Public output must not include secret values, personal data, machine-specific paths, localhost endpoints, or unintended screenshots/logs/exports. Artifacts share one `lab.mklabos.dev` origin, so publish only trusted self-authored HTML. Inspect binary screenshots/images, PII, external embeds/scripts, and service-worker behavior/scope in addition to deterministic checks; machine checks alone are insufficient.
