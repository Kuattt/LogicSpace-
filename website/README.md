# LogicSpace website

This directory is the standalone React + TypeScript website for LogicSpace. It is separate from the Python desktop app. The currently published 3.1.0 download page lists the Linux source ZIP, Windows installer, Windows portable ZIP and Qt source asset from the matching GitHub Release. Version 3.2.0 is in preparation; keep the existing 3.1.0 asset URLs and checksums until a 3.2.0 release is actually published. Deploy a release update only after all corresponding assets have been published and checked.

## Local development

Requires Node.js 24 (see `.node-version`).

```sh
cd website
npm ci
npm run dev
```

Run checks and create a production build:

```sh
npm run typecheck
npm test
npm run build
```

`SITE_URL=https://your-site.example npm run build` generates a sitemap, canonical URL, absolute Open Graph image URL, and `robots.txt` for that origin. Cloudflare Pages supplies `CF_PAGES_URL` automatically. Builds on a preview branch include `noindex, nofollow` metadata and disallow crawling in `robots.txt`.

For production on Pages, the build normalizes a hash-specific `CF_PAGES_URL` to the stable `<project>.pages.dev` hostname. If a custom domain is added later, set `SITE_URL` explicitly to that HTTPS origin.

## Cloudflare Pages Git Integration

Use the official GitHub repository `Kuattt/LogicSpace-` and grant the Cloudflare GitHub app access only to that repository.

| Setting           | Value                                   |
| ----------------- | --------------------------------------- |
| Root directory    | `website`                               |
| Build command     | `npm ci && npm run build`               |
| Output directory  | `dist`                                  |
| Node.js           | `24.22.2` via `.node-version`           |
| Production branch | `main` **after owner review and merge** |

The `website-build` branch remains separate from `main`. Cloudflare Pages serves the React routes through its single-page application fallback; do not add a root `404.html` without providing an equivalent fallback rule.

When connecting Git before the owner approves production, leave **production deployments disabled** and enable previews only for `website-build`. Keep `main` selected as the future production branch. This avoids an initial production build from a branch that does not yet contain `website/`.

## Current public deployment

The public site is [logicspace.pages.dev](https://logicspace.pages.dev/). It is a **Direct Upload** Pages project because Cloudflare's Git installation returned error `8000011` even after the GitHub app was reinstalled with access limited to `Kuattt/LogicSpace-`. The site is currently updated manually; a push to GitHub does not deploy it automatically. The Git-integrated setup above remains the intended future workflow. Cloudflare does not convert an existing Direct Upload project into a Git-integrated project.

For a reviewed production build, set `SITE_URL=https://logicspace.pages.dev` and `CF_PAGES_BRANCH=main` when running `npm run build`, then deploy `dist` to the `logicspace` Pages project on branch `main`. Check the live URL after each upload. Keep Cloudflare credentials outside this repository.

No GitHub or Cloudflare tokens are required in the repository. This site uses no analytics, cookies, registration, or backend. Language and theme preferences are stored locally in the visitor's browser.

## Source of product claims

Release links and SHA-256 digests are in `src/content.ts`. Before production upload, check each URL and digest against the published release. The site describes the author-accepted LogicSpace license text as still marked for legal review and does not change the earlier v3.0.0 release.
