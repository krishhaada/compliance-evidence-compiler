# Verification
Executed in the isolated build environment (Python 3.12, Node 24).
- Backend: 13 pytest tests passed (one third-party pytest deprecation warning).
- Golden synthetic assessment: 20/20 expected verdicts. See eval/golden.json and eval/recorded-demo.json for actual offline recording and source hashes. Replay validates the record and file hashes and does not call a model or create an approval.
- Framework seed source validation: all three reviewed synthetic versions seeded successfully; uploaded synthetic DOCX round trip passed.
- Frontend: TypeScript no-emit check and Vite production build passed. FastAPI served the compiled HTML, CSS and JavaScript with HTTP 200.
- Browser smoke test: passed in Chromium via Playwright (alternative Chromium binary supplied through npm). Created an assessment, loaded and indexed 26 files, ran 20 controls, previewed report, confirmed Contributor approval disabled, switched to Reviewer and published. Zero browser runtime errors. Automated axe checks on overview, findings, approved report, dark report, and mobile overview are recorded in docs/browser-qa.json; not a comprehensive accessibility certification. Screenshots included. Run npm ci, npx playwright install chromium and npm run qa against a fresh disposable VAR_DIR app to repeat.
- Live OpenAI API: not exercised; no credential supplied. SDK imports and constructor signatures verified. Retry path tested with mocked timeout. The live model accuracy and real response-schema compatibility remain to be verified with a configured key.
- Docker and Azure deployment not executed. macOS startup script not run on the user's physical Mac.
- No manual time baseline, real accreditation, live token cost or production security assessment claimed.

## Local Ollama validation (user-reported run)
- M4 Mac, 16 GB RAM; Qwen3 8B via Microsoft Agent Framework. Startup probe returned READY after configuring reasoning_effort=none.
- Recover-domain smoke test: backup/restoration partial, recovery communications missing.
- Full assessment: model_mode=ollama, 20 controls, 12 adequate, 5 partial, 3 missing, 20/20 golden verdict matches. These are synthetic test outcomes.
- Framework extraction test: draft with one control. Global audit integrity true.
- Upgrade: original 13 regression tests plus two mock/validator tests passed. No paid API key, no Azure deployment.
