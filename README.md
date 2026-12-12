# AI Resume Analyzer

An existing-project resume analyzer with two interfaces:

- `app.py`: Streamlit application for local or Streamlit-compatible hosting.
- `public/`: static Vercel application. It processes selected resume documents in the browser and does not send resume contents to Vercel.

See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for the audit, current feature progress, and deployment limits.

## Current features

- PDF and DOCX upload with a 10 MB limit, signature/container validation, and in-memory extraction.
- Selectable-text PDF parsing; scanned/image-only PDFs need OCR, which is not included.
- DOCX main-body text extraction. Visual layout and font styling are not inspected.
- Contact, education, section, and skill phrase extraction from a categorized editable dictionary.
- Transparent resume completeness rubric; it is a document checklist, not a hiring score.
- Job matching with text similarity, recognized skills, required/preferred language weighting, category breakdown, and phrases found in detected work/project evidence.
- ATS-style parsing estimate with a transparent rubric, warnings, evidence, and a parsed resume preview. It is not the score from any commercial ATS.
- Evidence-based recommendations and PDF/CSV exports.
- Optional OpenAI resume review in Streamlit only. It stays disabled until `OPENAI_API_KEY` and `OPENAI_MODEL` are configured server-side and the user explicitly consents for each request.

## Privacy and interpretation

The browser app reads PDF and DOCX bytes in memory. Resume text remains in browser memory and is not sent to a server, database, analytics service, or AI API. Reload or close the page to clear it.

If enabled in Streamlit, the AI review sends the extracted resume text and the optional job description to OpenAI after an explicit consent checkbox. Remove details you do not want to share. AI output is advice, not verified profile data. Uploaded content is treated as untrusted data and instructions inside documents are ignored.

Skill phrase matches only show that wording was detected; they do not verify skill level. A job-match percentage is a text-based comparison, not a probability of being hired. The ATS estimate uses transparent document signals and is not calibrated to a particular vendor. The app does not infer that employment gaps or nontraditional paths are negative.

## Run the Streamlit app

Requirements: Python 3.10 or newer.

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

## Optional OpenAI setup for Streamlit

Set these variables only in the server environment or in a local, untracked secrets store:

```powershell
$env:OPENAI_API_KEY = "your-server-side-key"
$env:OPENAI_MODEL = "your-enabled-model"
streamlit run app.py
```

The review module uses the OpenAI Responses API from Python and never returns the key to the browser. No key was available or configured in this project. The public Vercel app remains browser-only; do not put an API key in its JavaScript. Vercel AI features require a secured backend, authentication, and abuse controls first.

## Deploy the static app to Vercel

The existing Vercel deployment serves `public/` as a static site. In the Vercel project, use **Other** as the framework preset, leave the build command empty, and use `public` as the output directory. The static app has no backend, database, login, or live job listings.

## Data and service integrations not configured

- No database, authentication, cross-device profile, resume history, application tracker, or conversation persistence is configured.
- No authorized live-job provider is configured; paste/import job descriptions manually.
- No Vercel server-side AI endpoint exists. The Streamlit AI integration is optional and requires the environment variables above.

Do not present these absent integrations as active features. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) before extending the product into a multi-user platform.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The suite covers input validation, PDF/DOCX extraction, analysis edge cases, weighted skill matching, ATS signals, and report generation. Run it in a Python environment with `requirements.txt` installed.
