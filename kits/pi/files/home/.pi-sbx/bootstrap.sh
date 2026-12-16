#!/bin/bash
# Guest only. The launcher supplies the validated versions and TLS environment.
set -euo pipefail
cd "$HOME"
mkdir -p .local/bin .pi/agent
command -v git curl >/dev/null
# Use the template's Node if recent enough, otherwise bootstrap from npm only.
if ! node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit(+(a<22 || a===22 && b<19))' 2>/dev/null || ! command -v npm >/dev/null; then
    case $(uname -m) in aarch64|arm64) arch=arm64;; x86_64) arch=x64;; *) exit 1;; esac
    pkg=node-linux-$arch
    curl -fsS "https://registry.npmjs.org/$pkg/-/${pkg}-${NODE_VERSION}.tgz" | tar xz -C .local --strip-components=1 package/bin/node
    mkdir -p .local/npm
    curl -fsS https://registry.npmjs.org/npm/-/npm-${NPM_VERSION}.tgz | tar xz -C .local/npm --strip-components=1
    ln -sf ../npm/bin/npm-cli.js .local/bin/npm
fi
npm install -g --prefix "$HOME/.local" --ignore-scripts --no-fund --no-audit --registry=https://registry.npmjs.org @earendil-works/pi-coding-agent@${PI_VERSION}
pi --version
git config --global url.https://github.com/.insteadOf git@github.com:
git config --global --add url.https://github.com/.insteadOf ssh://git@github.com/
if command -v gh >/dev/null && [[ -n ${GH_TOKEN:-${GITHUB_TOKEN:-}} ]]; then
    export GH_TOKEN=${GH_TOKEN:-$GITHUB_TOKEN}
    gh auth setup-git --hostname github.com
fi
