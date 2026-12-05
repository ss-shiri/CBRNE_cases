name: Weekly CBRNE Intelligence Pipeline

on:
  schedule:
    - cron: "0 7 * * 1"
  workflow_dispatch:

permissions:
  contents: write

concurrency:
  group: cbrne-weekly-pipeline
  cancel-in-progress: false

jobs:
  generate-and-publish:
    name: Generate and Publish CBRNE Dossier
    runs-on: ubuntu-latest
    timeout-minutes: 30

    env:
      PYTHONUNBUFFERED: "1"
      PYTHONDONTWRITEBYTECODE: "1"

    steps:
      - name: Checkout Repository
        uses: actions/checkout@v5
        with:
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@v6
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: requirements.txt

      - name: Check Required Files
        shell: bash
        run: |
          set -euo pipefail

          test -f requirements.txt
          test -f scripts/build_dossier.py
          test -f scripts/publish_telegram.py

          echo "Required repository files are present."

      - name: Install Dependencies
        shell: bash
        run: |
          set -euo pipefail
          python -m pip install --upgrade pip
          python -m pip install -r requirements.txt

      - name: Validate Python
        shell: bash
        run: |
          set -euo pipefail
          python -m compileall -q scripts
          echo "Python validation successful."

      - name: Validate Configuration
        env:
          OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHANNEL_ID: ${{ secrets.TELEGRAM_CHANNEL_ID }}
        shell: bash
        run: |
          set -euo pipefail

          if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
            echo "::error::OPENROUTER_API_KEY is missing. Add it under Settings > Secrets and variables > Actions."
            exit 1
          fi

          if [[ -z "${TELEGRAM_BOT_TOKEN:-}" ]]; then
            echo "::error::TELEGRAM_BOT_TOKEN is missing. Add it under Settings > Secrets and variables > Actions."
            exit 1
          fi

          if [[ -z "${TELEGRAM_CHANNEL_ID:-}" ]]; then
            echo "::error::TELEGRAM_CHANNEL_ID is missing. Add it under Settings > Secrets and variables > Actions."
            exit 1
          fi

          echo "Required configuration is present."

      - name: Generate CBRNE Dossier
        env:
          OPENROUTER_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
          OPENROUTER_MODEL: openrouter/free
          SITE_URL: https://ss-shiri.github.io/CBRNE_cases
        shell: bash
        run: |
          set -euo pipefail
          python scripts/build_dossier.py

      - name: Validate Generated Dossier
        shell: bash
        run: |
          set -euo pipefail

          for file in index.html index-native.html archive.html latest.json; do
            if [[ ! -s "$file" ]]; then
              echo "::error::Missing or empty generated file: $file"
              exit 1
            fi
            echo "VALID: $file"
          done

          python - <<'PY'
          import json
          from pathlib import Path

          data = json.loads(Path("latest.json").read_text(encoding="utf-8"))

          required = ("case_id", "sources", "en", "native")
          missing = [key for key in required if key not in data]
          if missing:
              raise SystemExit(f"latest.json is missing required fields: {missing}")

          if not data["sources"]:
              raise SystemExit("latest.json contains no verified sources.")

          for language in ("en", "native"):
              if not data[language].get("title"):
                  raise SystemExit(f"latest.json has no {language} report title.")

          print("Generated dossier validation passed.")
          PY

      - name: Commit and Push Website
        shell: bash
        run: |
          set -euo pipefail

          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

          git add index.html index-native.html archive.html latest.json archive/

          if git diff --cached --quiet; then
            echo "No website changes to commit."
          else
            git commit -m "chore: publish weekly CBRNE dossier"
            git push origin "HEAD:${GITHUB_REF_NAME}"
          fi

      - name: Publish Telegram
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHANNEL_ID: ${{ secrets.TELEGRAM_CHANNEL_ID }}
          SITE_URL: https://ss-shiri.github.io/CBRNE_cases
        shell: bash
        run: |
          set -euo pipefail
          python scripts/publish_telegram.py

      - name: Save Telegram Publication State
        if: always()
        shell: bash
        run: |
          set -euo pipefail

          if [[ ! -f .telegram-published.json ]]; then
            echo "No Telegram publication state file to save."
            exit 0
          fi

          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

          git add -f .telegram-published.json

          if git diff --cached --quiet; then
            echo "No Telegram state changes to commit."
          else
            git commit -m "chore: record Telegram publication state"
            git push origin "HEAD:${GITHUB_REF_NAME}"
          fi

      - name: Success Summary
        if: success()
        shell: bash
        run: |
          {
            echo "# CBRNE Pipeline"
            echo
            echo "Status: SUCCESS"
            echo "AI Provider: OpenRouter"
            echo "Model: openrouter/free"
            echo "Website: https://ss-shiri.github.io/CBRNE_cases/"
          } >> "$GITHUB_STEP_SUMMARY"

      - name: Failure Summary
        if: failure()
        shell: bash
        run: |
          {
            echo "# CBRNE Pipeline FAILED"
            echo
            echo "Review the failed step and its logs."
            echo
            echo "Verify the OpenRouter and Telegram Actions secrets, then inspect the API or publication error reported by the failed step."
          } >> "$GITHUB_STEP_SUMMARY"
