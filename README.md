# CareVoice MindCare

A single integrated patient-and-caretaker web application for gentle cognitive
engagement and caregiver support. It combines the VoiceMorphAI audio foundation
with the MINI_PROJECT cognitive activities and adaptive agents inside one Flask
app and one MySQL database.

The design target is **dementia-friendly**: calm warm backgrounds, large high-
contrast type, big touch targets, no countdowns, no forced auto-advance and no
harsh feedback. It runs entirely on **free, local, zero-cost technology** — no
paid APIs, subscriptions, cloud credits or billing.

---

## Zero-cost technology audit

| Capability | What is used | Cost | Notes |
|---|---|---|---|
| Web framework | Flask 3.1 | Free / open source | No paid hosting required to run locally |
| Database | MySQL 8 (existing install) | Free / open source | Community edition; schema is bundled |
| UI / styling | Hand-written CSS + small vanilla JS | Free | No Bootstrap CDN, no paid UI kit |
| Primary text-to-speech | Browser **Web Speech API** (`speechSynthesis`) | Free | Uses voices already installed on the device |
| Fallback text-to-speech | `gTTS` (optional) | Free (online) | Used only if browser voice is unavailable |
| Optional neural TTS | Local XTTS-v2 adapter | Free (self-hosted) | Disabled by default; model weights not bundled |
| Optional speech-to-text | Local faster-whisper adapter | Free (self-hosted) | Disabled by default |
| Translation | Local Python/JSON dictionaries (`translations.py`, `translations_v2.py`, `activity_i18n.py`, `communication_i18n.py`) | Free | No translation API |
| Communication Agent | Rule-based Python (`agents/communication.py`) | Free | No language-model API |
| Charts | Small local canvas/SVG rendering | Free | No Chart.js CDN dependency at runtime |
| Activity images | 41 bundled CC0 photographs (`static/images/`) | Free | Public-domain/CC0 sources; attribution included |
| Email OTP | Existing SMTP account | Free tier / existing | Separate OTPs for caretaker and patient; patient OTP goes only to the patient email on their record |

No runtime request is made to a paid service. Browser speech and the local
dictionaries work offline once the page is loaded.

---

## Features

### Patient interface
- Caretaker must enter the patient’s own email address when adding a patient.
- Patient signs in with a **Patient ID** and a one-time code sent to that patient’s registered email address. The caretaker email is never used as a fallback.
- Personalised greeting with the patient's name and a clear language indicator.
- Four large activity cards, each with **Start Activity** and **Listen to
  Instructions**.
- A plain-language "caretaker assistance" note explains how to get help.
- No complex analytics, scores or charts are shown to the patient.
- Language can be chosen at first sign-in and changed later; the choice is
  stored in MySQL and restored on the next login.

### Four cognitive activities (existing game logic preserved)
- **Sequence Memory** — realistic routine photographs, 2–3 steps, gentle hints,
  unlimited time, retry allowed.
- **Missing Object** — familiar high-contrast objects, with Peek/Hint.
- **Picture Association** — one reference picture and a few large targets.
- **Picture Recognition** — familiar/historical/cultural photos with spoken
  descriptions and reminiscence prompts.

Activity rules:
- No countdowns, forced auto-advance, automatic timeouts or harsh sounds.
- No negative feedback or distracting animations.
- **Pause / Resume**, **Listen Again**, **Finish Activity** controls.
- Results are saved to MySQL; the patient can repeat an activity or return to
  the dashboard with an explicit button (no silent redirect).

### Voice assistance (browser-first, honest fallback)
- Reads the activity title, instructions, choices and feedback aloud.
- **Listen to Instructions**, **Listen Again**, **Stop Audio**, **Mute Audio**.
- Only one sentence plays at a time; starting a new one cancels the previous.
- Detects installed voices and reports honestly when no voice is available.
- Optional XTTS/Whisper voice profiles remain available but are **off by
  default** and clearly labelled as optional.
- The UI never claims audio succeeded when the browser has no voice.

### Multilingual support
Six languages: **English, Kannada (ಕನ್ನಡ), Hindi (हिन्दी), Malayalam
(മലയാളം), Tamil (தமிழ்), Telugu (తెలుగు)**.

- All patient-facing UI, activity titles, instructions, feedback, navigation
  labels, item names and clues are translated through local dictionaries.
- Language choice is saved per patient and reloaded on future logins.
- An accessible **Change Language** control is always available.
- Voice output uses the selected language where a matching device voice exists.

### Caretaker dashboard
- Multiple-patient selection with strict per-caretaker authorisation.
- Individual reports: accuracy-over-time, game summaries, session history and
  adaptive-agent decisions.
- Multi-patient comparison (2–10 patients).
- Record **observations** (mood, behaviour, notes) per patient.
- Optional **engagement reminders** (create and delete).
- **Voice & preferences** management: language, speech speed/volume, repetition,
  delete voice profile, unlink a patient.
- Caretaker can update patient preferences without sharing credentials.
- Existing email-OTP caretaker login is preserved.

### Communication Agent (rule-based, never diagnostic)
- Inputs: hobbies, mood, behaviour, recent events, communication preferences.
- Outputs: recommended tone, key topics, example sentences, communication
  strategy, engagement activities, things to avoid, and confusion/agitation
  support.
- **Read Aloud**, **Save Plan**, **Generate New Plan**.
- Output is language-aware (all six languages).
- Never diagnoses and always shows a non-medical disclaimer.

---

## Existing-agent reuse and shared game management

No new AI agent was introduced for this work.  The existing agents remain the
intelligence layer and the game modules remain the interaction layer:

| Existing agent | Responsibility | Change made |
|---|---|---|
| `BaseAgent` | Adaptive difficulty for every activity | Gradual adjustment now also considers attempts and an optional caregiver level cap; one wrong answer still never lowers the level |
| `SequenceAgent` | Per-level step count and display delay | Added category metadata only |
| `MissingObjectAgent` | Per-level object count | Added category metadata only |
| `AssociationAgent` | Per-level pair count | Added category metadata only |
| `RecognitionAgent` | Per-level target/choice counts | Added category metadata only |
| `CommunicationAgent` | Rule-based caregiver plans | Unchanged |

**Why no new agent:** the existing agents own difficulty decisions and numeric
parameters, but not per-patient content history, question IDs, fingerprints or
cooldowns.  Adding all of that to `BaseAgent` would mix "difficulty intelligence"
with "content storage".  Instead a shared non-agent service,
`game_manager.py`, handles registration-backed selection, repetition prevention
and persistence for **all four games**.  `question_bank.py` is the reusable
content bank — item content still comes from `games.py`, so questions are not
defined twice.

### Question bank and repetition prevention

Every question has a stable ID, game, category, question text/type, image
reference, answer options, correct answer, hint, difficulty, cognitive-skill
category and content-pattern ID.  Two genuinely different task patterns exist
per activity (e.g. display-order recall vs. everyday routine sequencing;
missing-object identification vs. clue-based identification).  Instructions for
each pattern are translated locally into all six languages.

`patient_question_history` records, per patient: question ID and reference,
image, answer choices, pattern, category, difficulty, fingerprint, when it was
presented, whether it was completed or skipped, attempts and its session.
Histories are isolated per patient and survive logout/login.  The manager:

1. loads the patient's history and content settings;
2. excludes questions seen in the recent window and similar fingerprints;
3. avoids repeating the same task pattern back-to-back;
4. prefers unseen questions, then matches preferred difficulty and categories;
5. records the presentation; and
6. marks it completed or skipped on submit/finish.

When the finite bank is exhausted, the activity reports `needs_new_content`
and shows a gentle message suggesting another activity or asking the caretaker
for more content.  Older content is only reused when a caregiver explicitly
enables reuse and the configured cooldown has elapsed; the app never claims a
finite bank can stay unique forever.  Duplicate detection uses exact IDs/text
and a local fingerprint (same items + answer + task pattern) — no paid API.

The caregiver dashboard has a **Content & repetition** tab showing recently
presented games and questions, categories explored, difficulty levels, content
availability, repetition-prevention status, and controls for recent-window,
cooldown, reuse and preferred categories, plus a content-library refresh.

## Requirements

- Windows 10/11 (PowerShell commands below) or any OS with Python 3.11+
- Python 3.11 recommended
- MySQL Server 8.x (or compatible)
- FFmpeg on `PATH` **only** for optional voice-upload conversion
- A modern browser (Chrome/Edge recommended for Web Speech voices)

---

## Setup on Windows (PowerShell)

```powershell
# 1. Go to the project folder
cd "C:\path\to\CareVoice_MindCare"

# 2. Create and activate a virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Create your .env from the template, then edit it
Copy-Item .env.example .env
notepad .env
```

In `.env`, set at minimum:

```ini
FLASK_SECRET_KEY=replace-with-a-long-random-secret
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your-mysql-password
DB_NAME=mindcare_db
```

For both caretaker and patient email-OTP sign-in, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM`. For Gmail, enable 2-Step Verification and use a 16-character **App Password**, not your normal password. If SMTP is left blank, email-OTP sign-in for both roles is unavailable. Patient login will not fall back to the caretaker email. Patient OTPs expire after the configured `OTP_MINUTES` (default 5), are one-use, and allow up to five attempts; resend is limited to once per 60 seconds. Existing patient records with an empty email must have the patient’s own email added before OTP sign-in can work.

Create the database and schema (fresh install):

```powershell
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS mindcare_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root -p mindcare_db < database\schema.sql
```

> The app also auto-creates missing tables on startup from `database/schema.sql`,
> but running the commands above is recommended for a clean first install.

Start the app:

```powershell
python app.py
```

Open:

- Landing page: `http://127.0.0.1:5000/`
- Patient interface: `http://127.0.0.1:5000/patient`
- Caretaker sign-in: `http://127.0.0.1:5000/caretaker/login`

Create a caretaker account, sign in with Caretaker ID + email + emailed OTP,
then register or link a patient. Give the Patient ID to the patient.

---

## Database tables and migrations

Bundled in `database/schema.sql` (all 14 tables):

`patients`, `games`, `patient_game_levels`, `game_sessions`, `agent_decisions`,
`voice_profiles`, `voice_activity_logs`, `caretakers`, `caretaker_otps`,
`caretaker_patients`, `patient_preferences`, `patient_observations`,
`engagement_reminders`, `communication_plans`, `content_questions`,
`patient_question_history`, `patient_content_settings`.

For an **existing** installation, apply the backward-compatible migrations
without touching existing data or columns:

```powershell
mysql -u root -p mindcare_db < database\migration_multi_caretaker.sql
mysql -u root -p mindcare_db < database\migration_v2_patient_support.sql
mysql -u root -p mindcare_db < database\migration_v3_content_history.sql
```

All migrations only **add** tables and use `CREATE TABLE IF NOT EXISTS`, so
they are safe to re-run.  New tables are indexed by patient/game/date and
fingerprint, and all use cascading foreign keys on patient and game.

---

## Running the automated tests

The suite is plain `unittest` (pytest is not required). It uses a **dedicated
test database** and never touches production data. The test run refuses to
start unless `MINDCARE_TEST_DB=1` is set.

```powershell
# Use an isolated test database, NOT your production database
$env:MINDCARE_TEST_DB          = "1"
$env:MINDCARE_TEST_DB_HOST     = "127.0.0.1"
$env:MINDCARE_TEST_DB_PORT     = "3306"
$env:MINDCARE_TEST_DB_USER     = "root"
$env:MINDCARE_TEST_DB_PASSWORD = "your-test-password"
$env:MINDCARE_TEST_DB_NAME     = "mindcare_test"
$env:PYTHONIOENCODING          = "utf-8"

python -m unittest discover -s tests -t . -v
```

What is covered:

- `tests/test_content.py` — translation completeness for all six languages,
  activity label/clue coverage, image-pack integrity, JS syntax, agent
  gentleness, honest engine status.
- `tests/test_app.py` — registration/login/OTP, patient linking/unlinking,
  all four activities across levels, result storage, language persistence,
  preferences, observations, reminders, Communication Agent (all languages +
  save), reports/comparison, cross-site request rejection, rate limiting and
  access control.
- `tests/test_content_management.py` — offline question-bank metadata, unique
  IDs, duplicate detection, pattern diversity and localized prompts.
- `tests/test_content_db.py` — persisted patient histories, non-repetition,
  skipped/completed tracking, exhaustion, caregiver visibility/settings and
  continued adaptive difficulty.

### Actual test results (this build)

```
Ran 51 tests in 8.1s

OK
```

All 51 tests pass against an isolated MySQL 8 test database.  The new checks
cover unique question IDs and metadata, exact/similarity duplicate detection,
pattern diversity, translated pattern prompts, valid payloads for every bank
question, per-patient history isolation, persistence, no repeats within or
across recent sessions, skipped/completed tracking, exhaustion signalling,
caregiver visibility/settings and authorization, plus continued operation of
all four games and adaptive difficulty. `pydub` prints a
harmless "ffmpeg not found" warning because FFmpeg is only needed for optional
voice-upload conversion; it does not affect the tests or the activities.

---

## Optional voice AI (XTTS / Whisper)

Voice AI is **disabled by default** and is not needed for activities or
progress tracking.

```powershell
# Only if you want the optional neural voice features
# 1. Install FFmpeg and make sure ffmpeg.exe is on PATH
# 2. In the active venv:
pip install -r requirements-ml.txt
# 3. In .env set:
#    ENABLE_XTTS=true
#    ENABLE_WHISPER=true
```

Then restart the app. A caretaker uploads a clear voice sample with explicit
consent before a patient can use it. The conversion workflow is transcription →
synthesis, not real-time voice conversion, and does not preserve exact timing,
prosody or emotion. Model weights are not bundled. XTTS licensing may restrict
commercial use.

---

## Limitations (honest notes)

- Browser voice quality and available languages depend on the device and
  operating system. If no voice is installed for a language, the app says so and
  the text remains fully readable.
- `gTTS` (the online fallback) requires internet access; browser speech does not.
- Kannada neural TTS is not implemented in the optional XTTS adapter. Kannada is
  still fully supported in text and via a browser Kannada voice if installed.
- FFmpeg is required for voice-upload conversion. Without it, the app still runs
  and all activities work; only custom voice-profile conversion is affected.
- Caretaker and patient email-OTP sign-in both need a working SMTP account. OTP verification is never bypassed.
- The automated suite runs against a separate test database. It was validated on
  an isolated MySQL 8 instance; production credentials in this environment were
  not usable for testing.
- Activity images are bundled CC0 photographs with attribution; if an image is
  missing, the app falls back to a labelled emoji tile rather than a broken
  image.

---

## Safety and privacy

- This is an educational prototype, **not a medical device**. Activity scores are
  engagement metrics, not a dementia diagnosis or validated clinical measure.
- Caretakers have individual accounts with unique IDs, email OTP and strict
  per-caretaker authorisation. Keep SMTP credentials and the Flask secret private.
- A consent checkbox/note is a basic prototype record, not independent speaker
  verification. Obtain informed permission before recording or generating a
  person's voice, and delete voice data when permission is withdrawn.
- Before deployment use HTTPS, secure secret management, encrypted storage,
  backups, retention/deletion policies, rate limiting and a production WSGI
  server. Do not commit `.env` or patient data.
- Synthetic audio should be disclosed as synthetic. Do not use this app to
  impersonate or mislead others.

---

## Troubleshooting

- **MySQL connection error:** confirm MySQL is running and that `DB_HOST`,
  `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` in `.env` are correct.
- **Unknown database/table:** run `database/schema.sql` on a fresh database, or
  the migration files on an existing one.
- **OTP email not received:** check SMTP settings, use a Gmail App Password (not
  your normal password), and check spam. Patient login needs no email.
- **No voice / silent audio:** the browser may have no installed voice for the
  selected language, or audio may be blocked until the first click. Press
  **Listen to Instructions** once, and check the on-screen voice status message.
- **Voice upload decode error:** install FFmpeg, restart the terminal and verify
  `ffmpeg -version` works.
- **Tests skip / refuse to run:** set `MINDCARE_TEST_DB=1` and the other
  `MINDCARE_TEST_DB_*` variables, and make sure the test database user can create
  and drop the test schema.


## Patient navigation and additional activities (latest update)

- Patient Home / Back to Activities now restores the dashboard from the authenticated Flask session. It does not trust the browser-stored Patient ID and does not ask for another OTP unless the server session has ended or the patient signs out.
- Six additional local activities are included: Name That Object, Complete the Word, Grocery Shopping, Sort by Category, Count the Objects, and Daily Routine Order.
- Their question presentations are recorded in the existing `patient_question_history` table and use the existing adaptive difficulty agent for progress updates.
- The activity catalogue is inserted into the existing `games` table at application startup, and missing patient-level rows are initialized when the patient dashboard loads.
