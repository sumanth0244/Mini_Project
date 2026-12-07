/* Patient portal: login, language selection and the four activity cards. */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const icons = {
    sequence: "🧠", missing_object: "🔎", association: "🧩", recognition: "🖼️",
    object_riddle: "💡", word_completion: "🔤", grocery_choice: "🛒",
    food_sort: "🥕", count_objects: "🔢", daily_routine_order: "📅"
  };
  let currentPatient = null;

  const FALLBACK_LANGUAGES = [
    { code: "en", name: "English", native: "English", icon: "🇬🇧" },
    { code: "hi", name: "Hindi", native: "हिन्दी", icon: "🇮🇳" },
    { code: "kn", name: "Kannada", native: "ಕನ್ನಡ", icon: "🇮🇳" },
    { code: "ml", name: "Malayalam", native: "മലയാളം", icon: "🇮🇳" },
    { code: "ta", name: "Tamil", native: "தமிழ்", icon: "🇮🇳" },
    { code: "te", name: "Telugu", native: "తెలుగు", icon: "🇮🇳" },
  ];

  async function api(url, opt = {}) {
    const r = await fetch(url, { headers: { "Content-Type": "application/json" }, ...opt });
    let d = {};
    try { d = await r.json(); } catch { d = {}; }
    if (!r.ok) throw new Error(d.error || "Something went wrong. Please try again.");
    return d;
  }

  function showMessage(text, isError = true) {
    const el = $("msg");
    el.textContent = text;
    el.className = "status " + (isError ? "error" : "success");
    el.hidden = !text;
  }

  function tr() { return VoiceGuide.t() || {}; }
  function languages() { return (VoiceGuide.languages && VoiceGuide.languages.length) ? VoiceGuide.languages : FALLBACK_LANGUAGES; }

  function updateLanguageIndicator() {
    const lang = VoiceGuide.lang();
    const info = languages().find((l) => l.code === lang);
    const chip = $("langIndicator");
    $("langIndicatorText").textContent = info ? `${info.icon || ""} ${info.native || info.name}`.trim() : lang.toUpperCase();
    chip.hidden = false;
    document.documentElement.lang = lang;
  }

  function renderLanguagePicker(patient) {
    $("loginPanel").hidden = true;
    $("loginHero").hidden = true;
    $("langSection").hidden = false;
    $("dash").hidden = true;
    $("voicePanel").hidden = true;
    $("patientLogout").hidden = false;

    const t = tr();
    $("langTitle").textContent = t.choose_lang_title || "Choose your preferred language";
    $("langSub").textContent = t.choose_lang_sub || "Tap a language below. We will remember your choice.";
    const current = VoiceGuide.lang();
    $("langGrid").innerHTML = languages().map((l) => `
      <button type="button" class="lang-btn ${l.code === current ? "active" : ""}" data-lang="${l.code}"
        aria-pressed="${l.code === current}">
        <span class="lang-icon" aria-hidden="true">${l.icon || "🌐"}</span>
        <span class="lang-native">${l.native || l.name}</span>
        <span class="lang-en">${l.name}${l.code === current ? " · selected" : ""}</span>
      </button>`).join("");

    $("langGrid").querySelectorAll("button[data-lang]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        try {
          await VoiceGuide.savePreferences({ preferred_language: btn.dataset.lang });
          updateLanguageIndicator();
          $("langSection").hidden = true;
          await showDashboard(patient, true);
        } catch (err) {
          showMessage(err.message);
          btn.disabled = false;
        }
      });
    });
  }

  function fillVoiceLanguageOptions() {
    const select = $("voiceLanguage");
    if (!select) return;
    const current = select.value;
    select.innerHTML = languages()
      .filter((l) => ["en", "hi", "kn"].includes(l.code))
      .map((l) => `<option value="${l.code}">${l.native || l.name}</option>`)
      .join("");
    if ([...select.options].some((option) => option.value === current)) select.value = current;
  }

  function applyStaticTranslations() {
    const t = tr();
    $("voicePanelSummary").textContent = t.optional_voice_profile || "Optional: use a consented voice profile";
    $("voiceTextLabel").textContent = t.text_to_speak || "Text to speak";
    $("speak").textContent = t.speak_saved_voice || "Speak in my saved voice";
    $("convertSummary").textContent = t.convert_recording || "Convert a recording (optional)";
    $("convertExplanation").textContent = t.convert_explanation ||
      "Upload your speech to transcribe and re-synthesise it in your consented voice. Speech recognition and voice generation models must be enabled by the administrator.";
    $("convert").textContent = t.convert_recording_btn || "Convert recording";
    $("supportiveNote").textContent = t.supportive_activities_note ||
      "Supportive activities only. Results are not a diagnosis or a clinical measure.";
    $("askCaretakerNote").textContent = t.ask_caretaker_id ||
      "Ask your caretaker if you do not know your Patient ID. Take a break whenever you need one.";
    $("voiceLanguage").setAttribute("aria-label", t.voice_language || "Voice language");
    fillVoiceLanguageOptions();
  }

  async function loadPatientContext() {
    try {
      const ctx = await api("/api/patient/context");
      const note = $("caretakerNote");
      if (ctx.latest_note) {
        $("caretakerNoteText").textContent = ctx.latest_note;
        note.hidden = false;
      } else {
        note.hidden = true;
      }
      const names = (ctx.caretakers || []).filter(Boolean);
      if (names.length) {
        $("caretakerHelpTitle").textContent = tr().caretaker_help || "Caretaker assistance";
        $("caretakerHelpText").textContent = names.length === 1
          ? `${names[0]} is your linked caretaker. ${tr().caretaker_help_text || "Ask them if you need help. You can take a break at any time."}`
          : `${names.join(", ")} are linked to your care. ${tr().caretaker_help_text || "Ask them if you need help. You can take a break at any time."}`;
      } else {
        $("caretakerHelpTitle").textContent = tr().caretaker_help || "Care team assistance";
        $("caretakerHelpText").textContent = tr().no_caretaker_help || "If you need help, ask your care team. You can take a break at any time.";
      }
    } catch {
      /* The dashboard still works without context. */
    }
  }

  async function showDashboard(patient, speakWelcome = true) {
    currentPatient = patient;
    sessionStorage.setItem("mindcarePatient", String(patient.id));
    sessionStorage.setItem("mindcarePatientCode", patient.patient_code);

    const t = tr();
    $("loginHero").hidden = true;
    $("loginPanel").hidden = true;
    $("langSection").hidden = true;
    $("dash").hidden = false;
    $("patientLogout").hidden = false;
    $("patientLogout").textContent = t.sign_out || "Sign Out";
    $("voiceBanner").hidden = true;
    $("voiceBanner").textContent = "";
    updateLanguageIndicator();

    const name = patient.full_name || patient.patient_code || "";
    $("welcome").textContent = `${t.welcome_back || "Welcome back"}, ${name}`;
    $("dashboardSub").textContent = t.activity_dashboard || "Choose one activity. You can take a break at any time.";
    $("activityIntro").textContent = t.activity_intro || "Which activity would you like to do today?";

    VoiceGuide.renderControls($("voiceControls"), {
      showChangeLanguage: true,
      onLanguageClick: () => {
        VoiceGuide.stopAll();
        renderLanguagePicker(currentPatient);
      },
    });
    applyStaticTranslations();

    await loadPatientContext();
    await setupVoiceProfile();

    const games = await api("/api/games");
    const gameText = t.games || {};
    if (!games.length) {
      $("games").innerHTML = `<p class="status warning">${t.no_activities || "No activities are available yet."}</p>`;
    } else {
      $("games").innerHTML = games.map((g) => {
        const info = gameText[g.game_key] || {};
        const title = info.name || g.game_name;
        const desc = info.desc || "";
        const level = g.current_level || "Easy";
        const levelText = t["level_" + level.toLowerCase()] || level;
        return `
          <article class="activity-card" data-activity="${g.game_key}">
            <div class="activity-head">
              <span class="activity-icon" aria-hidden="true">${icons[g.game_key] || "🧠"}</span>
              <div>
                <h2 class="activity-title">${title}</h2>
                <span class="level-badge">${t.level_label || "Level"}: ${levelText}</span>
              </div>
            </div>
            <p class="activity-desc">${desc}</p>
            <div class="card-actions">
              <a class="button patient-big-btn" href="/play/${g.game_key}">${t.start_activity || "Start Activity"}</a>
              <button type="button" class="secondary small" data-listen="${g.game_key}">🔊 ${t.listen_instructions || "Listen to Instructions"}</button>
            </div>
          </article>`;
      }).join("");

      $("games").querySelectorAll("button[data-listen]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const key = btn.dataset.listen;
          const info = gameText[key] || {};
          const text = [info.name, info.desc, info.hint].filter(Boolean).join(". ");
          VoiceGuide.speak(text || (t.listen_instructions || "Listen to the instructions."), { interrupt: true });
        });
      });
    }

    const intro = `${t.welcome_back || "Welcome back"}, ${name}. ${t.activity_intro || "Which activity would you like to do today?"}`;
    VoiceGuide.setPageInstruction(intro, speakWelcome);
  }

  async function handleLoginSuccess(patient) {
    await VoiceGuide.init();
    await VoiceGuide.reloadPreferences();
    if (patient.needs_language_selection || !VoiceGuide.prefs.preferred_language) {
      renderLanguagePicker(patient);
    } else {
      await showDashboard(patient, true);
    }
  }

  $("login").addEventListener("submit", async (e) => {
    e.preventDefault();
    showMessage("");
    const code = $("patient_code").value.trim();
    if (!code) { showMessage("Enter your Patient ID."); return; }
    try {
      const result = await api("/api/patient/login", {
        method: "POST",
        body: JSON.stringify({ patient_code: code }),
      });
      if (result.otp_required) {
        $("loginPanel").hidden = true;
        $("loginHero").hidden = true;
        $("otpPanel").hidden = false;
        $("otpInfo").textContent = `A six-digit sign-in code was sent to ${result.masked_email}. Please check that inbox.`;
        $("patientOtp").value = "";
        $("patientOtp").focus();
      } else {
        throw new Error("The sign-in code could not be requested. Please try again.");
      }
    } catch (err) {
      showMessage(err.message);
      $("dash").hidden = true;
      $("langSection").hidden = true;
      $("patientLogout").hidden = true;
      $("loginHero").hidden = false;
      $("loginPanel").hidden = false;
    }
  });

  $("patientOtpForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const otp = $("patientOtp").value.trim();
    const status = $("otpMsg");
    status.hidden = false; status.className = "status"; status.textContent = "Verifying your code…";
    try {
      const patient = await api("/api/patient/verify-otp", { method: "POST", body: JSON.stringify({ otp }) });
      $("otpPanel").hidden = true;
      await handleLoginSuccess(patient);
    } catch (err) { status.className = "status error"; status.textContent = err.message; }
  });

  $("resendPatientOtp").addEventListener("click", async () => {
    const status = $("otpMsg");
    try {
      const result = await api("/api/patient/resend-otp", { method: "POST", body: JSON.stringify({}) });
      status.hidden = false; status.className = "status success"; status.textContent = result.message;
    } catch (err) { status.hidden = false; status.className = "status error"; status.textContent = err.message; }
  });

  $("changePatientId").addEventListener("click", () => {
    $("otpPanel").hidden = true; $("loginHero").hidden = false; $("loginPanel").hidden = false;
    $("otpMsg").hidden = true; $("msg").hidden = true; $("patient_code").focus();
  });

  $("patientLogout").addEventListener("click", async () => {
    VoiceGuide.stopAll();
    try { await fetch("/api/patient/logout", { method: "POST" }); } catch {}
    sessionStorage.removeItem("mindcarePatient");
    sessionStorage.removeItem("mindcarePatientCode");
    location.href = "/patient";
  });

  document.addEventListener("voice-unavailable", (e) => {
    const banner = $("voiceBanner");
    if (!banner) return;
    banner.textContent = e.detail?.message || "Voice is not available. Please read the instructions on the screen.";
    banner.hidden = false;
  });

  async function setupVoiceProfile() {
    const panel = $("voicePanel");
    panel.hidden = false;
    try {
      const v = await api("/api/voice/patient-status");
      const t = tr();
      $("voiceStatus").textContent = v.available
        ? `${t.voice_profile_available || "A consented voice profile is available."} (${v.speaker_name})`
        : (t.voice_profile_none || "No consented voice profile has been added. Ask your caretaker if you need this optional feature.");
      $("speak").disabled = !v.available;
      $("convert").disabled = !v.available;
    } catch (e) {
      $("voiceStatus").textContent = e.message;
    }
  }

  $("speak").addEventListener("click", async () => {
    const text = $("voiceText").value.trim();
    const t = tr();
    if (!text) { $("voiceMsg").textContent = t.voice_enter_text || "Enter a message first."; return; }
    $("voiceMsg").textContent = t.voice_generating || "Generating audio…";
    try {
      const result = await api("/api/voice/speak", {
        method: "POST",
        body: JSON.stringify({ text, language: $("voiceLanguage").value }),
      });
      $("voiceAudio").src = result.audio_url;
      $("voiceAudio").hidden = false;
      $("voiceAudio").play().catch(() => {});
      $("voiceMsg").textContent = t.voice_ready || "Your saved-voice audio is ready.";
    } catch (e) { $("voiceMsg").textContent = e.message; }
  });

  $("convert").addEventListener("click", async () => {
    const file = $("convertFile").files[0];
    const t = tr();
    if (!file) { $("convertMsg").textContent = t.convert_choose_file || "Choose an audio file first."; return; }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("language", $("voiceLanguage").value);
    $("convertMsg").textContent = t.convert_converting || "Converting recording…";
    try {
      const r = await fetch("/api/voice/convert", { method: "POST", body: fd });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || "Conversion failed");
      $("convertMsg").textContent = (t.convert_transcript || "Transcript:") + " " + d.transcript;
      $("convertAudio").src = d.audio_url;
      $("convertAudio").hidden = false;
    } catch (e) { $("convertMsg").textContent = e.message; }
  });

  // Restore only from the authenticated Flask session cookie. Never trust the
  // Patient ID in browser storage as proof of identity. This keeps Home/Back
  // navigation inside the signed-in patient session without another OTP.
  (async function restoreAuthenticatedPatient() {
    try {
      const patient = await api("/api/patient/session");
      await handleLoginSuccess(patient);
    } catch (err) {
      // No valid server-side patient session: leave the Patient ID + OTP screen visible.
    }
  })();

})();
