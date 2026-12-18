#!/usr/bin/env bash
# Builds the achievements site into vercel-site/ and deploys it to Vercel.
# Only the achievements page ships: never the Kanto model or its page.
#   bash deploy_vercel.sh          preview deployment (behind Vercel login)
#   bash deploy_vercel.sh --prod   production: https://achievement-badge-case.vercel.app
# First time on a machine: (cd tools && npm install)
set -euo pipefail
cd "$(dirname "$0")"

node tools/build_site.mjs            # code (with three.js), model and light into vercel-site/, named by content
cd vercel-site
vercel deploy --yes "$@"
