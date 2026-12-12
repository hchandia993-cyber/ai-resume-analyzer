# AI Resume Analyzer — implementation status

## Existing-project audit

- **Two interfaces:** `app.py` is a Streamlit application; `public/` is the Vercel static application. They share Python source concepts and the skills dictionary, but the Vercel app does not call Python modules.
- **Current Vercel boundary:** the deployed site is static HTML/CSS/JavaScript. It parses documents in the browser. There is no database, authentication, server-side API, user-specific persistence, external AI key, or live jobs provider configured.
- **Current analysis:** selectable PDF text, contact/education/section heuristics, dictionary-based skills, text similarity, and explainable completeness points.
- **Security boundary:** uploaded resume content is untrusted data. The browser app does not upload resume text. The optional Streamlit AI review sends resume/job text to OpenAI only after an explicit per-request consent checkbox and only when server environment variables are configured.
- **Known limits:** PDF visual-layout checks are heuristics; DOCX visual formatting is not inspected; OCR is not included; job skills come from the editable phrase dictionary; text evidence does not prove proficiency.

## Progress checklist

- [x] Audit the existing source and deployment boundary.
- [x] Keep the existing Streamlit and Vercel interfaces.
- [x] Add size/signature validated, in-memory DOCX parsing alongside PDF parsing.
- [x] Add transparent ATS-style parsing criteria, findings, evidence, and parsed preview.
- [x] Add required/preferred skill weighting, skill-group breakdown, and experience/project evidence to job matching.
- [x] Add an optional real OpenAI Responses API integration for the Streamlit interface, guarded by config checks and explicit consent.
- [x] Extend PDF/CSV exports and add tests for DOCX, ATS, and job-priority behavior.
- [ ] Configure an AI key/model in a trusted server environment. No key was present or added.
- [ ] Add authenticated backend and database before supporting multi-user profiles, resume history, conversations, or applications.
- [ ] Add a real authorized job-data provider before presenting live job listings.
- [ ] Build the remaining career studio, multi-resume, interview, and application-management modules against the eventual authenticated backend.
- [ ] Deploy the updated `public/` folder to the current Vercel project and verify document flows.

## AI configuration

The optional Streamlit AI review uses the OpenAI Responses API through the server-side Python module `modules/ai_service.py`. Set these variables only in the server environment or a local, untracked secrets store:

- `OPENAI_API_KEY`
- `OPENAI_MODEL`

The app does not return or log the key. The AI request is disabled until both values are present, and each review requires a consent checkbox explaining which text is sent. The Vercel site is static, so adding these values to frontend JavaScript would expose the key; a secured, rate-limited backend and authentication are required before exposing AI requests on Vercel.

## Data persistence and external services

There is no database or authentication provider configured. The Streamlit app keeps the current resume in session memory. The Vercel app keeps it in browser memory. Neither interface currently offers cross-device history. No live job API is configured, so jobs must be pasted manually.

## Test status

Tests were added for DOCX validation/extraction, ATS scoring, and job-priority evidence. The existing Python runtime is unavailable in this workspace (the Windows Store `python.exe` alias cannot launch), so the unittest suite could not yet be executed here. JavaScript syntax and JSON parsing checks are run before deployment; interactive upload behavior still needs browser verification.
