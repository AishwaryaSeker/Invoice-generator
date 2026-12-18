# AI-Powered Invoice Generator

Full-stack FastAPI + HTML/CSS/JS invoice generator with reusable company templates, Gemini-powered natural-language extraction, backend-validated math, ReportLab PDFs, and invoice history.

## Local Run
1. `cd backend && python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. Export `SECRET_KEY` and `AI_API_KEY` (optional fallback extractor runs if `AI_API_KEY` is omitted).
4. `uvicorn app.main:app --reload --port 8000`
5. Open `http://localhost:8000`.