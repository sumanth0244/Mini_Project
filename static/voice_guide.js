/**
 * CareVoice MindCare — multilingual voice guidance.
 *
 * Order of preference:
 *   1. The browser's built-in SpeechSynthesis voices (free, offline, no API key).
 *   2. An optional self-hosted / gTTS fallback exposed by /api/patient/tts.
 *   3. Honest text-only notice when neither is available.
 *
 * The service never pretends to speak a language when no matching voice exists,
 * never plays two audio sources at once, and never starts audio without a user
 * action unless the browser explicitly allows it.
 */
(function () {
  "use strict";

  const BCP47 = {
    en: "en-IN",
    kn: "kn-IN",
    hi: "hi-IN",
    ml: "ml-IN",
    ta: "ta-IN",
    te: "te-IN",
  };

  const VoiceGuide = {
    prefs: {
      preferred_language: "en",
      voice_enabled: true,
      auto_repeat_enabled: true,
      repetition_interval: 30,
      speech_speed: 1.0,
      speech_volume: 1.0,
    },
    languages: [],
    translations: {},
    voices: [],
    voiceStatus: { checked: false, available: false, voiceName: "", lang: "en" },
    audio: new Audio(),
    queue: [],
    speaking: false,
    paused: false,
    completed: false,
    instructionText: "",
    repeatTimer: null,
    lastAnswerActivityAt: 0,
    onStatusChange: null,
    onAutoplayBlocked: null,
    _initialized: false,
    _currentUtterance: null,
    _usingServerAudio: false,
    _serverAudioCache: new Map(),

    t() {
      const lang = this.prefs.preferred_language || "en";
      return this.translations[lang] || this.translations.en || {};
    },

    lang() {
      return this.prefs.preferred_language || "en";
    },

    async init() {
      if (this._initialized) return this;
      this._initialized = true;

      this.audio.addEventListener("ended", () => {
        this._usingServerAudio = false;
        this.speaking = false;
        this._drain();
      });
      this.audio.addEventListener("error", () => {
        this._usingServerAudio = false;
        this.speaking = false;
        this._drain();
      });

      if ("speechSynthesis" in window) {
        this._loadVoices();
        window.speechSynthesis.addEventListener?.("voiceschanged", () => {
          this._loadVoices();
          this._checkVoice();
        });
      }

      window.addEventListener("pagehide", () => this.stopAll());
      window.addEventListener("beforeunload", () => this.stopAll());
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) this.pause();
      });

      try {
        const res = await fetch("/api/patient/preferences");
        if (res.ok) {
          const data = await res.json();
          if (data.preferences) this.prefs = { ...this.prefs, ...data.preferences };
          if (data.languages) this.languages = data.languages;
          if (data.translations) this.translations = data.translations;
        }
      } catch (e) {
        console.warn("Could not load patient preferences:", e);
      }
      this._checkVoice();
      return this;
    },

    async reloadPreferences() {
      const res = await fetch("/api/patient/preferences");
      if (!res.ok) throw new Error("Failed to load preferences");
      const data = await res.json();
      if (data.preferences) this.prefs = { ...this.prefs, ...data.preferences };
      if (data.languages) this.languages = data.languages;
      if (data.translations) this.translations = data.translations;
      this._checkVoice();
      return this.prefs;
    },

    async savePreferences(patch) {
      this.prefs = { ...this.prefs, ...patch };
      this.audio.volume = this.prefs.speech_volume;
      this.audio.playbackRate = this.prefs.speech_speed;
      if ("preferred_language" in patch) this._checkVoice();
      if ("repetition_interval" in patch || "auto_repeat_enabled" in patch || "voice_enabled" in patch) {
        this._restartRepeatTimer();
      }
      try {
        const res = await fetch("/api/patient/preferences", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(patch),
        });
        if (res.ok) {
          const data = await res.json();
          if (data.preferences) this.prefs = { ...this.prefs, ...data.preferences };
        }
      } catch (e) {
        console.warn("Could not persist patient preferences:", e);
      }
      return this.prefs;
    },

    _loadVoices() {
      if (!("speechSynthesis" in window)) return;
      try {
        this.voices = window.speechSynthesis.getVoices() || [];
      } catch {
        this.voices = [];
      }
    },

    _pickVoice(lang) {
      const code = (lang || "en").toLowerCase();
      const bcp = (BCP47[code] || code).toLowerCase();
      const voices = this.voices.length ? this.voices : (window.speechSynthesis?.getVoices?.() || []);
      const exact = voices.find((v) => (v.lang || "").toLowerCase() === bcp);
      if (exact) return exact;
      const base = code.split("-")[0];
      return voices.find((v) => {
        const vl = (v.lang || "").toLowerCase();
        return vl === base || vl.startsWith(base + "-") || vl.startsWith(base + "_");
      }) || null;
    },

    _checkVoice() {
      const lang = this.lang();
      const voice = this._pickVoice(lang);
      this.voiceStatus = {
        checked: true,
        available: Boolean(voice),
        voiceName: voice ? voice.name : "",
        lang,
      };
      if (typeof this.onStatusChange === "function") this.onStatusChange(this.voiceStatus);
      return this.voiceStatus;
    },

    hasVoiceFor(lang) {
      return Boolean(this._pickVoice(lang));
    },

    markAnswering() {
      this.lastAnswerActivityAt = Date.now();
    },

    setCompleted(done) {
      this.completed = !!done;
      if (this.completed) this._clearRepeatTimer();
    },

    setPageInstruction(text, speakNow = true) {
      this.instructionText = text || "";
      this.completed = false;
      this._restartRepeatTimer();
      if (speakNow && this.instructionText && this.prefs.voice_enabled) {
        this.speak(this.instructionText, { interrupt: true });
      }
    },

    repeatNow() {
      if (!this.instructionText) return;
      this.paused = false;
      this.speak(this.instructionText, { interrupt: true });
    },

    speak(text, { interrupt = false } = {}) {
      if (!text || !this.prefs.voice_enabled) return;
      if (interrupt) {
        this._stopAudioOnly();
        this.queue = [];
        this.paused = false;
      }
      if (this.speaking || this.paused) {
        if (!this.queue.includes(text)) this.queue.push(text);
        return;
      }
      this._playText(text);
    },

    async _playText(text) {
      if (!this.prefs.voice_enabled || this.paused) return;
      const lang = this.lang();
      const voice = this._pickVoice(lang);

      if (voice) {
        this._browserSpeak(text, lang, voice);
        return;
      }

      // No installed browser voice for this language. Try the optional local
      // server fallback, but never silently switch to a different language.
      const usedServer = await this._serverSpeak(text, lang);
      if (!usedServer) {
        this.speaking = false;
        this._notifyUnavailable(lang);
        this._drain();
      }
    },

    _browserSpeak(text, lang, voice) {
      if (!("speechSynthesis" in window)) return false;
      try {
        window.speechSynthesis.cancel();
        this.speaking = true;
        this._usingServerAudio = false;
        const u = new SpeechSynthesisUtterance(text);
        u.voice = voice;
        u.lang = BCP47[lang] || voice.lang || lang;
        u.rate = Math.max(0.5, Math.min(1.5, Number(this.prefs.speech_speed) || 1));
        u.volume = Math.max(0.1, Math.min(1, Number(this.prefs.speech_volume) || 1));
        u.onend = () => {
          if (this._currentUtterance !== u) return;
          this.speaking = false;
          this._currentUtterance = null;
          this._drain();
        };
        u.onerror = () => {
          if (this._currentUtterance !== u) return;
          this.speaking = false;
          this._currentUtterance = null;
          this._drain();
        };
        this._currentUtterance = u;
        window.speechSynthesis.speak(u);
        return true;
      } catch {
        this.speaking = false;
        return false;
      }
    },

    async _serverSpeak(text, lang) {
      try {
        const key = lang + "|" + text;
        let audioUrl = this._serverAudioCache.get(key);
        if (!audioUrl) {
          const r = await fetch("/api/patient/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text, language: lang }),
          });
          if (!r.ok) return false;
          const d = await r.json();
          if (!d.audio_url) return false;
          audioUrl = d.audio_url;
          // Auto-repeat must not re-request the same sentence every few seconds.
          if (this._serverAudioCache.size >= 20) {
            this._serverAudioCache.delete(this._serverAudioCache.keys().next().value);
          }
          this._serverAudioCache.set(key, audioUrl);
        }
        this.speaking = true;
        this._usingServerAudio = true;
        this.audio.src = audioUrl;
        this.audio.volume = this.prefs.speech_volume;
        this.audio.playbackRate = this.prefs.speech_speed;
        await this.audio.play();
        return true;
      } catch {
        this._usingServerAudio = false;
        this.speaking = false;
        if (typeof this.onAutoplayBlocked === "function") this.onAutoplayBlocked();
        return false;
      }
    },

    _notifyUnavailable(lang) {
      const tr = this.t();
      const message = (tr.voice && (tr.voice.voice_unavailable || tr.voice.no_voice)) ||
        "Voice is not available for this language on this device. Please read the instructions on the screen.";
      document.dispatchEvent(new CustomEvent("voice-unavailable", { detail: { lang, message } }));
      this._showToolbarStatus(message, "warning");
    },

    _drain() {
      if (this.paused || !this.prefs.voice_enabled || this.speaking) return;
      if (this.queue.length > 0) {
        const next = this.queue.shift();
        this._playText(next);
      }
    },

    pause() {
      this.paused = true;
      try {
        if (!this.audio.paused) this.audio.pause();
        if ("speechSynthesis" in window) window.speechSynthesis.pause();
      } catch {}
    },

    resume() {
      this.paused = false;
      try {
        if (this._usingServerAudio && this.audio.src && this.audio.paused && !this.audio.ended) {
          this.audio.play().catch(() => {});
          return;
        }
        if ("speechSynthesis" in window && window.speechSynthesis.paused) {
          window.speechSynthesis.resume();
          return;
        }
      } catch {}
      this._drain();
    },

    mute() {
      this.prefs.voice_enabled = false;
      this.stopAll();
      this.savePreferences({ voice_enabled: false });
    },

    unmute() {
      this.prefs.voice_enabled = true;
      this.savePreferences({ voice_enabled: true });
    },

    _stopAudioOnly() {
      try {
        this.audio.pause();
        this.audio.currentTime = 0;
      } catch {}
      try {
        if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      } catch {}
      this.speaking = false;
      this._currentUtterance = null;
      this._usingServerAudio = false;
    },

    stopAll() {
      this._clearRepeatTimer();
      this.queue = [];
      this._stopAudioOnly();
    },

    _clearRepeatTimer() {
      if (this.repeatTimer) {
        clearInterval(this.repeatTimer);
        this.repeatTimer = null;
      }
    },

    _restartRepeatTimer() {
      this._clearRepeatTimer();
      if (!this.instructionText || !this.prefs.voice_enabled || !this.prefs.auto_repeat_enabled || this.completed) {
        return;
      }
      const ms = Math.max(10, this.prefs.repetition_interval || 30) * 1000;
      this.repeatTimer = setInterval(() => {
        if (document.hidden || this.completed || this.paused || this.speaking) return;
        if (!this.prefs.voice_enabled || !this.prefs.auto_repeat_enabled) return;
        if (Date.now() - this.lastAnswerActivityAt < 10000) return;
        this.speak(this.instructionText);
      }, ms);
    },

    _showToolbarStatus(message, kind = "warning") {
      const status = document.querySelector(".voice-toolbar .voice-status");
      if (!status) return;
      status.textContent = message;
      status.className = "voice-status status " + kind;
      status.hidden = false;
    },

    renderControls(container, { showChangeLanguage = true, onLanguageClick = null } = {}) {
      if (!container) return;
      const tr = this.t();
      const p = this.prefs;
      const langInfo = this.languages.find((l) => l.code === this.lang());
      const langLabel = langInfo ? `${langInfo.icon || ""} ${langInfo.native || langInfo.name}`.trim() : this.lang().toUpperCase();
      const status = this._checkVoice();
      const statusText = status.available
        ? `🔊 ${status.voiceName || "Voice ready"}`
        : ((tr.voice && tr.voice.no_voice) || "No matching voice was found on this device. The text is shown on screen.");

      container.innerHTML = `
        <div class="voice-toolbar" role="group" aria-label="${tr.voice_settings || "Voice controls"}">
          <span class="header-chip" title="${tr.current_language || "Current language"}">🌐 ${langLabel}</span>
          <button type="button" class="small" data-vg="listen">🔊 ${tr.listen_instructions || "Listen to Instructions"}</button>
          <button type="button" class="small secondary" data-vg="again">🔁 ${tr.listen_again_short || "Listen Again"}</button>
          <button type="button" class="small secondary" data-vg="stop">⏹️ ${tr.stop_audio || "Stop Audio"}</button>
          <button type="button" class="small ${p.voice_enabled ? "success" : "danger"}" data-vg="mute">
            ${p.voice_enabled ? "🔇 " + (tr.mute_audio || "Mute Audio") : "🔊 " + (tr.unmute_audio || "Turn Audio On")}
          </button>
          ${showChangeLanguage ? `<button type="button" class="small secondary" data-vg="language">🌐 ${tr.change_language || "Change Language"}</button>` : ""}
          <p class="voice-status status ${status.available ? "success" : "warning"}" role="status">${statusText}</p>
          <details class="voice-settings">
            <summary>${tr.voice_settings || "Voice settings"}</summary>
            <div class="grid-3">
              <label class="field">
                <span>${tr.volume_label || "Volume"}: <b data-vg-vol>${Math.round(p.speech_volume * 100)}%</b></span>
                <input data-vg="volume" type="range" min="0.2" max="1" step="0.1" value="${p.speech_volume}">
              </label>
              <label class="field">
                <span>${tr.speed_label || "Speech speed"}: <b data-vg-spd>${p.speech_speed}x</b></span>
                <input data-vg="speed" type="range" min="0.6" max="1.4" step="0.1" value="${p.speech_speed}">
              </label>
              <label class="field">
                <span>${tr.interval_label || "Repeat every"}</span>
                <select data-vg="interval">
                  ${[15, 30, 45, 60].map((sec) => `<option value="${sec}" ${Number(p.repetition_interval) === sec ? "selected" : ""}>${sec} ${tr.seconds || "seconds"}</option>`).join("")}
                </select>
              </label>
            </div>
            <button type="button" class="small secondary" data-vg="autorepeat">
              ${p.auto_repeat_enabled ? "🔄 " + (tr.auto_repeat_on || "Auto-repeat: On") : "🔄 " + (tr.auto_repeat_off || "Auto-repeat: Off")}
            </button>
          </details>
        </div>`;

      const on = (sel, fn) => {
        const el = container.querySelector(sel);
        if (el) el.addEventListener("click", fn);
      };

      on('[data-vg="listen"]', () => this.repeatNow());
      on('[data-vg="again"]', () => this.repeatNow());
      on('[data-vg="stop"]', () => this.stopAll());
      on('[data-vg="mute"]', () => {
        if (this.prefs.voice_enabled) this.mute();
        else this.unmute();
        this.renderControls(container, { showChangeLanguage, onLanguageClick });
      });
      on('[data-vg="autorepeat"]', async () => {
        await this.savePreferences({ auto_repeat_enabled: !this.prefs.auto_repeat_enabled });
        this.renderControls(container, { showChangeLanguage, onLanguageClick });
      });
      if (showChangeLanguage && onLanguageClick) on('[data-vg="language"]', onLanguageClick);

      const vol = container.querySelector('[data-vg="volume"]');
      if (vol) {
        vol.addEventListener("input", (e) => {
          const v = parseFloat(e.target.value);
          container.querySelector("[data-vg-vol]").textContent = Math.round(v * 100) + "%";
          this.audio.volume = v;
        });
        vol.addEventListener("change", (e) => this.savePreferences({ speech_volume: parseFloat(e.target.value) }));
      }
      const spd = container.querySelector('[data-vg="speed"]');
      if (spd) {
        spd.addEventListener("input", (e) => {
          const s = parseFloat(e.target.value);
          container.querySelector("[data-vg-spd]").textContent = s + "x";
          this.audio.playbackRate = s;
        });
        spd.addEventListener("change", (e) => this.savePreferences({ speech_speed: parseFloat(e.target.value) }));
      }
      const interval = container.querySelector('[data-vg="interval"]');
      if (interval) interval.addEventListener("change", (e) => this.savePreferences({ repetition_interval: parseInt(e.target.value, 10) }));
    },
  };

  window.VoiceGuide = VoiceGuide;
})();
