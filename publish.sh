#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_DIR"

echo "==> Compilando arquivos .md em content/..."
python3 build.py

if [[ "${1:-}" == "--local" ]]; then
    echo "==> Modo --local: build concluído sem git push."
    exit 0
fi

if [[ -z "$(git status --porcelain)" ]]; then
    echo "==> Nenhuma alteração para publicar."
    exit 0
fi

MSG="${1:-chore: publish updated articles}"
git add -A
git commit -m "$MSG"
git push origin main

echo "==> Publicado! O site será atualizado em breve em https://caerulanebulae.xyz/"
