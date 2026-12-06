# VideoLingua

**AI video dubbing that runs on an ordinary laptop.** Upload a video with speech. VideoLingua
transcribes it, translates every line, checks the translation, voices it in the target language,
fits each line back into the original timing, and returns a dubbed MP4 with subtitles.

Supports 10 Indian languages (Hindi, Marathi, Bengali, Gujarati, Kannada, Malayalam, Tamil,
Telugu, Punjabi, Odia) plus English, French, Spanish, German and Japanese.

![Result page](docs/screenshot-result.png)

## How it works

```mermaid
flowchart LR
  V[Video] --> A[FFmpeg: extract speech audio]
  A --> S[Whisper on Groq: timed transcript]
  S --> T{Translation router}
  T -->|Indian pair + Sarvam key| SV[Sarvam Translate]
  T -->|otherwise| LLM[gpt-oss-120b on Groq]
  SV --> Q[Translation QA]
  LLM --> Q
  Q --> TTS{Voice router}
  TTS -->|Indian + Sarvam key| B[Sarvam Bulbul]
  TTS -->|otherwise| E[Microsoft Edge neural voices]
  B --> F[Timing fit: speed-up within limit]
  E --> F
  F --> M[FFmpeg: mux audio + soft subtitles]
  M --> L[Optional lip-sync on fal.ai]
```

| Stage | What it does |
| --- | --- |
| Extract | 16 kHz mono FLAC, small enough for the speech API and lossless |
| Transcribe | `whisper-large-v3-turbo` on Groq, segment timestamps, language detection, drops non-speech segments |
| Translate | Explicit routing, recorded on the job. A failing provider fails the job; it never silently switches. The LLM path translates in batches with the preceding lines as context and a glossary |
| QA | Flags empty or untranslated lines, wrong script, dropped numbers (native digits like ೩೦೦೦ count), ignored glossary terms and lines much longer than the source. Produces a 0–100 score |
| Voice | Free Edge voices by default; Sarvam Bulbul for Indian languages when a key is set |
| Timing fit | Each line may borrow the pause before the next line, then is sped up by at most 1.35x. Remaining overflow is recorded as drift |
| Mux | Replaces the audio (or keeps the original underneath at a chosen volume) and embeds subtitles |
| Lip-sync | Optional, remote (Sync Lipsync 2.0 on fal.ai), off by default because it costs money |

Every job writes a QA report, a transcript with translations, source and target subtitles (SRT
and VTT), the dubbed audio track and the final video.

## Run it locally (Windows)

Needs Python 3.11+, Node.js 20+ and FFmpeg. No GPU required.

```powershell
git clone https://github.com/NiKeT972/videolingua.git
cd videolingua
.\scripts\setup.ps1          # creates the venv, installs everything, installs FFmpeg via winget if missing
notepad backend\.env         # paste your GROQ_API_KEY (free at console.groq.com)
.\scripts\dev.ps1            # starts API on :8000 and the web app on :3000
```

If PowerShell blocks the scripts, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

### Manual setup (any OS)

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,lipsync]"
cp .env.example .env                                 # add GROQ_API_KEY
uvicorn videolingua.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
cp .env.example .env.local
npm run dev                                          # http://localhost:3000
```

### Keys

| Variable | Needed for | Cost |
| --- | --- | --- |
| `GROQ_API_KEY` | Transcription and non-Indian translation (required) | Free tier |
| `SARVAM_API_KEY` | Better Indian-language translation and voices; Punjabi and Odia voices | Free credits, then paid |
| `FAL_KEY` | Lip-sync | Paid per minute of video |

## Local mode (laptop, no API keys, voice cloning)

The same pipeline can run its models on your own CPU instead of calling APIs:

| Stage | Local engine | Notes |
| --- | --- | --- |
| Transcribe | faster-whisper `small` (int8) | Roughly real time on a modern laptop CPU |
| Translate | IndicTrans2 distilled (200M / 320M) | Indian languages and English. Other pairs still use Groq if a key is set |
| Voice | XTTS v2 | **Clones the original speaker's voice** from 8–15 s of their speech. English, Hindi, French, Spanish, German, Japanese. Slow on CPU: budget a few minutes per minute of video |

```powershell
.\scripts\setup.ps1          # if not done already
.\scripts\setup-local.ps1    # installs the engines, walks you through the IndicTrans2 access step,
                             # writes the settings and downloads + tests every model (~3-4 GB)
.\scripts\dev.ps1
```

Then choose **"Clone the original voice"** as the voice engine. You can check the engines
any time with `python -m videolingua.local_check --voice-sample some_speech.wav`.

How it is built:

- Each model runs in a short-lived worker process (`backend/videolingua/workers/`), so the API
  stays light and model memory is freed after every stage.
- IndicTrans2 needs `transformers 4.51` while XTTS needs `4.57+`, so IndicTrans2 gets its own
  virtual environment (`INDICTRANS2_PYTHON`). Everything else shares one.
- IndicTrans2's official pre/post-processing package only ships Linux builds, so
  `workers/indic_processor.py` is a plain-Python port of it (MIT, AI4Bharat). It handles
  numbers, emails and URLs as placeholders and the Devanagari round trip the model expects.
- The voice-clone reference is built automatically from the longest transcribed speech
  segments of the video, and saved with the results so you can hear what the model learned
  from.

Licences: IndicTrans2 and faster-whisper are MIT. XTTS v2 is under the **non-commercial**
Coqui Public Model License, so voice cloning is off until you set `COQUI_TOS_AGREED=true`.
The deployed demo uses the API engines.

## Deploy

- **API on Render (free):** New → Blueprint → pick this repo. `render.yaml` builds `backend/`
  as a Docker service with FFmpeg. Enter `GROQ_API_KEY` and `ACCESS_CODE` when asked. Free
  instances sleep after 15 minutes idle, so the first request after that takes about a minute.
- **Web app on Vercel:** import the repo, set Root Directory to `frontend`, and set
  `NEXT_PUBLIC_API_URL` to the Render URL.

With `ACCESS_CODE` set, anyone can open the site, but only people with the code can start a
dub and spend your API quota.

## Tests

```bash
cd backend && pytest -q
```

The suite runs without network or API keys. Providers are faked and FFmpeg is real, so the
end-to-end test builds an actual MP4 and checks it has video, audio and subtitle streams at the
right length. CI runs lint, the tests and the frontend build on every push.

## API

| Method | Path | |
| --- | --- | --- |
| `GET` | `/api/health` | FFmpeg and provider status |
| `GET` | `/api/languages` | Languages and which voices are available |
| `POST` | `/api/jobs` | Multipart upload: `video`, `target_language`, optional `source_language`, `voice_gender`, `tts_provider`, `subtitles`, `lipsync`, `original_audio_volume`, `glossary` |
| `GET` | `/api/jobs/{id}` | Job state, stages, QA, timing, segments |
| `GET` | `/api/jobs/{id}/files/{name}` | Download a result (only registered artifacts are served) |

Interactive docs: http://127.0.0.1:8000/docs

## Project layout

```text
backend/
  videolingua/
    api.py            FastAPI app
    jobs.py           file-backed job store
    media.py          FFmpeg wrappers
    languages.py      language registry and voices
    providers/        stt, translate, tts, lipsync (+ shared HTTP retries)
    pipeline/         runner, qa, timing, assemble, subtitles
  tests/
frontend/             Next.js app: upload, live progress, results
scripts/              Windows setup and dev launchers
```

## Limitations

- On the hosted demo, voices are natural but not clones of the original speaker; cloning
  runs in local mode (XTTS) for six languages.
- One voice per video; there is no speaker diarization yet.
- Keeping the original audio underneath also keeps the original voice faintly; there is no
  music/voice separation yet.
- Videos up to 10 minutes (Groq's 25 MB audio limit at 16 kHz FLAC covers this comfortably).

## Roadmap

- Speaker diarization with a voice per speaker
- Vocal/music separation so background music survives the dub
- LLM-assisted rewrite of lines that do not fit their time slot
- Hosted demo (frontend on Vercel, API on a container host)

## Credits

A from-scratch rebuild of VideoLingua, our L&T TECHgium team project (Niket Korgaonkar, Abizer
Masavi, Shreyash Nikam, Swapnil Pal). The original needed a CUDA GPU and five Python
environments. This version keeps the ideas (explicit routing, translation QA, timing-aware
dubbing) and runs on a CPU laptop by using hosted models.

Licensed under Apache 2.0.
