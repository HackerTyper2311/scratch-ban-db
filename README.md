# Banned Players Dashboard

Local web dashboard for managing banned-player lists with ScratchAttach cloud storage for project 1335048080.

## Included

- app.py: Flask dashboard plus Scratch cloud backend
- requirements.txt: runtime dependencies
- Procfile: deployment start command
- .gitignore: excludes local env and generated data

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   pip install -r requirements.txt

3. Start the app:

   python app.py

4. Open http://127.0.0.1:8000/

## Notes

- Ban lists are stored in databases/*.json.
- The dashboard is intended to be pushed as a standalone GitHub repo or deployed from that repo.
- If your host expects a different start command, use python app.py.
