# Staging folder for GitHub Actions + Make.com

1. Copy all files from your `/pptbuilder` folder into `pptbuilder/` at the root of your GitHub repo.
2. Copy `run_job.py`, `requirements.txt`, and `.github/workflows/build-deck.yml` from this folder into the root of your GitHub repo.
3. Add GitHub Secrets as needed:
   - `NOTIFY_WEBHOOK` (Telegram/Discord/Make alert URL)
   - `GEMINI_IMAGE_KEY` (optional, only if enabling AI images)
4. Trigger `workflow_dispatch` from Make.com via `POST /repos/OWNER/REPO/actions/workflows/build-deck.yml/dispatches`.
