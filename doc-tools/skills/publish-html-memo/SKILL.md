---
name: publish-html-memo
description: Prepare and, only with explicit approval, deploy an arbitrary local HTML memo, prototype, or report to the personal lab.mklabos.dev collection from any directory. Do not use for changing the portfolio site or bootstrapping Cloudflare infrastructure.
---

# Publish HTML memo

Use this skill when the user wants to put a standalone HTML file or folder on the personal Lab collection. The source may be outside every Git repository. The canonical public prefix is `https://lab.mklabos.dev/`; `https://mklabos.dev/lab/` is only a redirect entrypoint.

Read [references/target.md](references/target.md) before operating on the host repository. It describes the expected local host contract; the host repository remains the source of truth for actual script arguments and current Cloudflare configuration.

## Authorization boundary

First classify the request.

- Inspect, explain, or "整える" means local preparation only.
- Adding an artifact to the local catalog is also preparation. It may write only the dedicated Lab host repository and must never modify the source.
- A current-turn request that explicitly says to publish or deploy may use the existing Lab deploy command, after all preparation checks pass.
- Creating the first Worker, Pages project, DNS record, route, custom domain, or other Cloudflare resource is a separate bootstrap operation. Stop and request explicit approval; this skill does not bootstrap infrastructure. In particular, creating `lab.mklabos.dev`, the exact `mklabos.dev/lab` route, or the wildcard `mklabos.dev/lab/*` route is not implied by an ordinary deploy request.
- Editing the portfolio navigation or content is separate. Do not modify the portfolio unless explicitly requested and separately authorized.
- Committing or pushing is separate. Do not do it unless explicitly requested.

If "公開したい" is only a goal or the user has not said whether to prepare or deploy in the current turn, ask whether they want local preparation or deployment before mutating anything beyond read-only inspection.

`visibility` must be `listed` or `unlisted`. Ask when it is missing or ambiguous. `unlisted` only omits the artifact from the Lab index; anyone who knows the URL can fetch it, so it is not private. If the user asks for private access, stop and propose a separate Cloudflare Access design instead of publishing.

## Source and safety review

Accept a file or directory at any absolute or relative path, resolve it to a path for the current command, and preserve the original byte-for-byte. Copy or stage it; never move, format, rewrite, delete, or build in the source directory. Keep the source outside the host repository when possible.

Before staging, inspect the source and the generated diff for:

- credentials, API keys, cookies, bearer tokens, webhook secrets, `.env` material, `op://` references, and other secrets;
- customer/order data, email addresses, phone numbers, addresses, invitation tokens, or other personal data;
- `/Users/...`, `/private/...`, `file://`, `localhost`, `127.0.0.1`, `::1`, internal hostnames, or other machine-only paths/endpoints;
- screenshots, images, logs, exports, browser dumps, and test artifacts that may contain sensitive or unintended material;
- external scripts, embeds, or links whose public loading behavior is not understood.

All artifacts share the `lab.mklabos.dev` origin. Accept only trusted, self-authored HTML, and inspect external scripts, embeds, and service workers for their behavior and scope before publication. Do not print or save secret values. If a possible secret or personal datum is found, report only its category and location, stop, and ask the user to remove or explicitly resolve it. A clean grep or scanner is not proof that a page is safe; review the actual HTML and rendered page when the content is ambiguous. The host's deterministic safety check does not replace a visual review of screenshots, PII, and external embeds.

## Prepare locally

Use the dedicated host repository at `~/src/mklabos-lab`. Verify that it exists and exposes the host contract before writing. A Git repository is not required for local preparation; if it is absent, use file-level diff checks and preserve existing files. If the host directory or contract is missing, stop and request the separate host/bootstrap work.

Before adding an artifact:

1. Read the host's current `package.json`, deploy/check documentation, and `wrangler.jsonc` (or equivalent). Confirm that the existing Worker has custom domain `lab.mklabos.dev`, routes only the exact `mklabos.dev/lab` plus wildcard `mklabos.dev/lab/*` on the legacy host, and runs before Static Assets so redirects, method handling, and unlisted response headers are enforced. Never reveal secret values.
2. If the host is a Git repository, record `git status --short` and inspect relevant history if needed. Preserve unrelated dirty work. If the intended slug, catalog entry, or generated paths overlap with existing uncommitted changes, stop instead of merging or overwriting them. If it is not a Git repository, perform equivalent file/diff collision checks without initializing Git.
3. Choose a stable URL-safe slug. Do not use the host's reserved slugs `lab` or `cdn-cgi`. Confirm the same slug is not already present in the catalog or output. Do not silently replace an existing artifact.
4. Confirm `visibility` and any title/description metadata with the user when they are not clear.
5. Run the host's local add/prepare command with the source path as an argument: `pnpm run add:artifact -- <source> --slug <slug> --title <title> --description <description> --visibility <listed|unlisted>`. Use the host's documented escaping and options; do not hand-copy into generated output or bypass its manifest checks.
6. Review the resulting diff and the staged artifact, including the safety checks above. Run `pnpm run check`, then `pnpm run build`.
7. Start the host's documented `pnpm run preview` and inspect the Lab index, the new artifact, asset paths, and obvious console/network failures. Do not substitute a static check for visual review when visual correctness matters.

Preparation ends with a summary of the source path, slug, visibility, changed files, checks, and the local URL. The public URL, once deployed, will be `https://lab.mklabos.dev/<slug>/`. Do not deploy, commit, push, or edit the portfolio as part of preparation.

## Deploy only after explicit approval

When the user explicitly authorizes deployment, re-check the target repository, current diff, slug, visibility, custom domain, routes, and configured Worker. Do not deploy if the repository has an unresolved collision or if the deploy script would bootstrap resources, create the custom domain/routes, alter DNS/routes, commit, or push. Those first-time operations need separate explicit approval.

Run only the host's documented deploy command, `pnpm run deploy`, from the target repository. If it fails, distinguish local code/check failures from authentication, network, Cloudflare, or other external failures. Never expose command output that may contain secrets.

After a successful deploy, verify all of these over HTTPS:

- `https://mklabos.dev/` still returns the existing portfolio;
- `https://mklabos.dev/lab/` returns HTTP 308 to `https://lab.mklabos.dev/`;
- `https://lab.mklabos.dev/` returns the canonical Lab index;
- `https://lab.mklabos.dev/<slug>/` returns the new artifact and its important assets load;
- when the legacy wildcard is implemented, `https://mklabos.dev/lab/<slug>/` returns HTTP 308 to the corresponding canonical artifact URL.

Report the canonical URLs and any remaining external verification gap.
