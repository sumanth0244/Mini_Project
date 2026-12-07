/* Cognitive activity screen: gentle pacing, manual readiness, hints and retries. */
(function () {
  "use strict";

  const key = window.GAME_KEY;
  const $ = (id) => document.getElementById(id);

  let data = null;
  let selected = [];
  let attempts = 0;
  let correct = 0;
  let total = 1;
  let started = 0;
  let answered = false;
  let hintsUsed = 0;
  let associationIndex = 0;
  let associationCorrect = 0;
  let stepLocked = false;
  let paused = false;
  let finished = false;

  function t() { return VoiceGuide.t() || {}; }
  const EXTRA_GAME_TEXT = {
    object_riddle: { name: "Name That Object", desc: "Read a helpful clue and choose the everyday object it describes.", hint: "Think about how the object is used." },
    word_completion: { name: "Complete the Word", desc: "Look at the word with one missing letter and choose the complete word.", hint: "Say the word slowly and look at the letters." },
    grocery_choice: { name: "Grocery Shopping", desc: "Read a short shopping list and choose only those items for the basket.", hint: "Check each item against the shopping list." },
    food_sort: { name: "Sort by Category", desc: "Choose the foods and leave the everyday objects unselected.", hint: "Think about which items can be eaten." },
    count_objects: { name: "Count the Objects", desc: "Count the repeated pictures and choose the number.", hint: "Count each picture once, from left to right." },
    daily_routine_order: { name: "Daily Routine Order", desc: "Put familiar daily activities in a sensible order.", hint: "Think about what usually happens first, next and later." }
  };
  function gameText() { return (t().games || {})[key] || EXTRA_GAME_TEXT[key] || {}; }
  function voiceText() { return t().voice || {}; }

  async function post(url, obj) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(obj),
    });
    let d = {};
    try { d = await r.json(); } catch { d = {}; }
    if (!r.ok) throw new Error(d.error || "Something went wrong. Please try again.");
    return d;
  }

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function media(x) {
    const image = x.image ? `<img src="${esc(x.image)}" alt="" loading="lazy" onerror="this.remove()">` : "";
    return `${image}<span class="emoji" aria-hidden="true">${esc(x.emoji || "🖼️")}</span>`;
  }

  function tile(x, extraClass = "") {
    return `<button type="button" class="tile ${extraClass}" data-id="${esc(x.id)}" aria-pressed="false">
      ${media(x)}<span>${esc(x.label)}</span>
    </button>`;
  }

  function studyItem(x) {
    return `<div class="study-item">${media(x)}<span>${esc(x.label)}</span></div>`;
  }

  function setFeedback(text, kind = "") {
    const el = $("feedback");
    el.textContent = text || "";
    el.className = "feedback" + (kind ? " " + kind : "");
  }

  function speak(text, interrupt = true) {
    if (text) VoiceGuide.speak(text, { interrupt });
  }

  function setStep(current, totalSteps) {
    const badge = $("stepBadge");
    if (!totalSteps || totalSteps < 2) { badge.hidden = true; return; }
    badge.hidden = false;
    badge.textContent = (t().step_of || "Step {current} of {total}")
      .replace("{current}", current).replace("{total}", totalSteps);
  }

  function setButtons({ submit = false, again = false, hint = false } = {}) {
    $("submit").disabled = !submit;
    $("submit").hidden = !submit;
    $("again").hidden = !again;
    $("hintBtn").hidden = !hint;
  }

  function applyTranslationsAndVoice(speakNow = true) {
    const tr = t();
    const g = gameText();
    const v = voiceText();

    document.documentElement.lang = VoiceGuide.lang();
    document.title = (g.name || key) + " · CareVoice MindCare";
    $("title").textContent = g.name || key;
    $("instruction").textContent = (data && data.prompt) || g.desc || v[key] || "";
    $("activityTag").textContent = tr.cognitive_activity || "Cognitive Activity";
    $("backDashLink").textContent = "← " + (tr.back_to_activities || "Back to Activities");
    $("backDashLink").setAttribute("aria-label", tr.back_to_activities || "Back to Activities");
    $("homeLink").textContent = "🏠 " + (tr.home_screen || "Home Screen");
    $("homeLink").setAttribute("aria-label", tr.home_screen || "Home Screen");
    $("gameToolbar").setAttribute("aria-label", tr.activity_controls || "Activity controls");
    $("gameNote").textContent = tr.game_note || "No time limit. Take a break whenever you need one.";
    $("pauseBackLink").textContent = tr.back_to_activities || "Back to Activities";
    $("submit").textContent = tr.submit_activity || "Submit Answer";
    $("again").textContent = tr.play_again || "Play Another Round";
    document.querySelector('[data-label="listen"]').textContent = tr.listen_again_short || "Listen Again";
    document.querySelector('[data-label="stop"]').textContent = tr.stop_audio || "Stop Audio";
    document.querySelector('[data-label="mute"]').textContent = VoiceGuide.prefs.voice_enabled ? (tr.mute_audio || "Mute Audio") : (tr.unmute_audio || "Turn Audio On");
    document.querySelector('[data-label="pause"]').textContent = tr.pause_activity || "Pause Activity";
    document.querySelector('[data-label="finish"]').textContent = tr.finish_activity || "Finish Activity";
    document.querySelector('[data-label="hint"]').textContent = key === "missing_object" ? (tr.peek_hint || "Peek at Hint") : (tr.show_hint || "Show Hint");
    $("pauseTitle").textContent = tr.paused_title || "Activity paused";
    $("pauseText").textContent = tr.paused_text || "There is no rush. Resume when you are ready.";
    $("resumeBtn").textContent = tr.resume_activity || "Resume Activity";
    $("confirmTitle").textContent = tr.finish_confirm_title || "Finish this activity?";
    $("confirmText").textContent = tr.finish_confirm_text || "Your progress so far will be saved. You can play again later.";
    $("cancelFinish").textContent = tr.cancel || "Cancel";
    $("confirmFinish").textContent = tr.yes_finish || "Yes, Finish";

    VoiceGuide.renderControls($("voiceControls"), {
      showChangeLanguage: true,
      onLanguageClick: openLangModal,
    });

    const instruction = [g.name, (data && data.prompt) || g.desc, g.hint].filter(Boolean).join(". ");
    VoiceGuide.setPageInstruction(instruction, speakNow);
  }

  function openLangModal() {
    const modal = $("langModal");
    modal.hidden = !modal.hidden;
    if (modal.hidden) return;
    const tr = t();
    $("langModalTitle").textContent = tr.choose_lang_title || "Choose your preferred language";
    const current = VoiceGuide.lang();
    const languages = VoiceGuide.languages && VoiceGuide.languages.length ? VoiceGuide.languages : [{ code: "en", name: "English", native: "English", icon: "🌐" }];
    $("langModalGrid").innerHTML = languages.map((l) => `
      <button type="button" class="lang-btn ${l.code === current ? "active" : ""}" data-lang="${l.code}">
        <span class="lang-icon">${l.icon || "🌐"}</span>
        <span class="lang-native">${l.native || l.name}</span>
        <span class="lang-en">${l.name}</span>
      </button>`).join("");
    $("langModalGrid").querySelectorAll("button[data-lang]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await VoiceGuide.savePreferences({ preferred_language: btn.dataset.lang });
        modal.hidden = true;
        applyTranslationsAndVoice(true);
      });
    });
  }

  $("backDashLink").addEventListener("click", () => VoiceGuide.stopAll());
  $("listenAgain").addEventListener("click", () => {
    const g = gameText();
    speak([g.name, g.desc, g.hint].filter(Boolean).join(". ") || t().listen_instructions);
  });
  $("stopAudio").addEventListener("click", () => VoiceGuide.stopAll());
  $("muteAudio").addEventListener("click", () => {
    if (VoiceGuide.prefs.voice_enabled) VoiceGuide.mute();
    else VoiceGuide.unmute();
    applyTranslationsAndVoice(false);
  });

  $("pauseBtn").addEventListener("click", () => pauseActivity());
  $("resumeBtn").addEventListener("click", () => resumeActivity());
  $("finishBtn").addEventListener("click", () => { $("confirmOverlay").hidden = false; });
  $("cancelFinish").addEventListener("click", () => { $("confirmOverlay").hidden = true; });
  $("confirmFinish").addEventListener("click", () => finishActivity());

  document.addEventListener("voice-unavailable", (e) => {
    const banner = $("voiceBanner");
    if (!banner) return;
    banner.textContent = e.detail?.message || "Voice is not available. Please read the instructions on the screen.";
    banner.hidden = false;
  });

  function pauseActivity() {
    paused = true;
    VoiceGuide.pause();
    $("pauseOverlay").hidden = false;
    $("resumeBtn").focus();
  }

  function resumeActivity() {
    paused = false;
    $("pauseOverlay").hidden = true;
    VoiceGuide.resume();
  }

  async function finishActivity() {
    if (finished) return;
    $("confirmOverlay").hidden = true;
    // A presented but unanswered question is tracked as skipped, never repeated.
    if (data && data.history_id) {
      try {
        await post("/api/game/question-status", {
          game_key: key, history_id: data.history_id, status: "skipped", attempts,
        });
      } catch (e) { /* history is best-effort; progress still saves */ }
    }
    // Save partial progress in a gentle way; the activity is not marked wrong.
    await submitResult(true, true);
  }

  async function start() {
    try {
      data = await post("/api/game/start", { game_key: key });
      const levelName = data.level || "Easy";
      const levelText = t()["level_" + levelName.toLowerCase()] || levelName;
      $("level").textContent = levelText + " " + (t().level_label || "Level");
      $("result").innerHTML = "";
      setFeedback(data.needs_new_content
        ? (t().content_refresh_note || "You have seen all the pictures for this activity. Another activity is ready for you, or ask your caretaker for more pictures.")
        : "", "supportive");
      setButtons({});
      $("again").hidden = true;
      selected = [];
      attempts = 0;
      correct = 0;
      hintsUsed = 0;
      associationIndex = 0;
      associationCorrect = 0;
      answered = false;
      finished = false;
      paused = false;
      started = Date.now();
      VoiceGuide.setCompleted(false);
      applyTranslationsAndVoice(true);
      render();
    } catch (e) {
      $("area").innerHTML = `<p class="status error">${esc(e.message)}</p>`;
    }
  }

  function listenTiles(containerId, handler) {
    const container = $(containerId);
    if (!container) return;
    container.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-id]");
      if (!btn || btn.disabled) return;
      VoiceGuide.markAnswering();
      handler(btn);
    });
  }

  function addReadyButton(label, onClick) {
    const wrap = document.createElement("div");
    wrap.className = "btn-row";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "patient-big-btn";
    btn.textContent = label;
    btn.addEventListener("click", () => {
      wrap.hidden = true;
      onClick(btn);
    });
    wrap.appendChild(btn);
    $("area").appendChild(wrap);
    return btn;
  }

  function render() {
    if (key === "sequence") return renderSequence();
    if (key === "missing_object") return renderMissingObject();
    if (key === "association") return renderAssociation();
    if (key === "recognition") return renderRecognition();
    if (["object_riddle","word_completion","grocery_choice","food_sort","count_objects","daily_routine_order"].includes(key)) return renderExtra();
  }

  /* ------------------------------------------------------------------ */
  /* Sequence Memory                                                     */
  /* ------------------------------------------------------------------ */
  function renderSequence() {
    const g = gameText();
    total = data.sequence.length;
    setStep(1, 3);
    $("area").innerHTML = `
      <h2>${esc(t().memorize_order || "Remember the order of the pictures.")}</h2>
      <div id="show" class="study-strip">${data.display.map(studyItem).join("")}</div>
      <p class="note">${esc(g.ready_prompt || "Tap I Am Ready when you have seen the order.")}</p>
      <div id="choices" class="tiles" hidden>${data.choices.map((x) => tile(x)).join("")}</div>`;
    setButtons({ hint: true });

    addReadyButton(t().im_ready || "I Am Ready", () => {
      $("show").hidden = true;
      $("choices").hidden = false;
      setStep(2, 3);
      $("area").querySelector("h2").textContent = g.choices_prompt || t().repeat_order || "Tap the pictures in the same order.";
      setFeedback(t().tap_when_ready || "Tap when you are ready.", "supportive");
      speak(g.choices_prompt || t().repeat_order || "Tap the pictures in the same order.");
      setButtons({ hint: true });
      $("choices").querySelector("button")?.focus();
    });

    listenTiles("choices", (btn) => {
      if (answered || paused) return;
      if (btn.classList.contains("selected")) return;
      attempts++;
      selected.push(btn.dataset.id);
      btn.classList.add("selected");
      btn.setAttribute("aria-pressed", "true");
      const step = selected.length;
      setStep(3, 3);
      if (step < total) {
        setFeedback(`${t().step_of ? t().step_of.replace("{current}", step).replace("{total}", total) : `Step ${step} of ${total}`}`, "supportive");
        return;
      }
      answered = true;
      correct = selected.every((v, i) => v === data.sequence[i]) ? total : 0;
      if (correct === total) {
        setFeedback(t().correct_feedback || "Well done! That is correct.", "success");
        speak(g.success || t().correct_feedback || "Well done!");
        setButtons({ submit: true, again: true });
      } else {
        setFeedback(t().supportive_feedback || "Good try! There is no rush. You can try again.", "supportive");
        speak(g.retry || t().supportive_feedback || "Good try. You can try again.");
        setButtons({ submit: true, again: true, hint: true });
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Missing Object                                                      */
  /* ------------------------------------------------------------------ */
  function renderMissingObject() {
    const g = gameText();
    total = 1;
    setStep(1, 3);
    $("area").innerHTML = `
      <h2>${esc(t().study_objects || "Look carefully at these objects.")}</h2>
      <div id="show" class="study-strip">${data.items.map(studyItem).join("")}</div>
      <p class="note">${esc(g.ready_prompt || "Study the objects, then tap I Am Ready.")}</p>
      <div id="choices" class="tiles" hidden>${data.choices.map((x) => tile(x)).join("")}</div>
      <div id="hintBox" class="hint-box" hidden></div>`;
    setButtons({ hint: true });

    addReadyButton(t().im_ready || "I Am Ready", () => {
      $("show").hidden = true;
      $("choices").hidden = false;
      setStep(2, 3);
      $("area").querySelector("h2").textContent = t().which_is_missing || "Which object is missing?";
      setFeedback(t().tap_when_ready || "Tap when you are ready.", "supportive");
      speak(t().which_is_missing || "Which object is missing?");
      setButtons({ hint: true });
      $("choices").querySelector("button")?.focus();
    });

    listenTiles("choices", (btn) => {
      if (answered || paused) return;
      answered = true;
      attempts++;
      correct = btn.dataset.id === data.answer ? 1 : 0;
      if (correct) {
        btn.classList.add("correct");
        setFeedback(t().correct_feedback || "Well done! That is correct.", "success");
        speak(g.success || t().correct_feedback || "Well done!");
      } else {
        btn.classList.add("wrong");
        setFeedback(t().supportive_feedback || "Good try! There is no rush. You can try again.", "supportive");
        speak(g.retry || t().supportive_feedback || "Good try. You can try again.");
      }
      setStep(3, 3);
      setButtons({ submit: true, again: true, hint: true });
    });

    $("hintBtn").onclick = () => {
      hintsUsed++;
      const box = $("hintBox");
      box.hidden = false;
      box.textContent = `${t().show_hint || "Hint"}: ${data.clue || "Think about what you saw in the group."}`;
      speak(`${t().hint_prefix || "Here is a hint."} ${data.clue || ""}`);
    };
  }

  /* ------------------------------------------------------------------ */
  /* Picture Association                                                 */
  /* ------------------------------------------------------------------ */
  function renderAssociation() {
    const g = gameText();
    total = data.left.length;
    associationIndex = 0;
    associationCorrect = 0;
    renderAssociationStep(g);
  }

  function rightForLeft(leftId) {
    return data.right.find((r) => data.answers[r.id] === leftId) || null;
  }

  function renderAssociationStep(g) {
    stepLocked = false;
    const left = data.left[associationIndex];
    if (!left) {
      finishAssociation(g);
      return;
    }
    const correctRight = rightForLeft(left.id);
    const targets = data.right.filter((r) => r.id !== correctRight?.id);
    // Keep a small, calm set: the correct target plus two distractors.
    const choices = [correctRight, ...targets.slice(0, 2)].filter(Boolean);
    choices.sort(() => Math.random() - 0.5);
    setStep(associationIndex + 1, total);
    $("area").innerHTML = `
      <h2>${esc(t().match_reference || "Find the picture that belongs with this one.")}</h2>
      <div class="reference-card">
        ${media(left)}
        <div><b>${esc(left.label)}</b><p class="note">${esc(t().choose_match || "Choose the matching picture")}</p></div>
      </div>
      <div id="choices" class="tiles">${choices.map((x) => tile(x)).join("")}</div>
      <div id="hintBox" class="hint-box" hidden></div>`;
    setButtons({ hint: true });

    listenTiles("choices", (btn) => {
      if (paused || stepLocked) return;
      attempts++;
      if (btn.dataset.id === correctRight?.id) {
        stepLocked = true;
        associationCorrect++;
        btn.classList.add("correct");
        setFeedback(t().correct_feedback || "Well done! That is correct.", "success");
        speak(g.success || t().correct_feedback || "Well done!");
        // Never advance automatically: offer a clear next step.
        setButtons({});
        addReadyButton(associationIndex + 1 < total ? (t().next_picture || "Next Picture") : (t().finish_activity || "Continue"), () => {
          associationIndex++;
          renderAssociationStep(g);
        });
      } else {
        btn.classList.add("wrong");
        setFeedback(t().supportive_feedback || "Good try! There is no rush. You can try again.", "supportive");
        speak(g.retry || t().supportive_feedback || "Good try. You can try again.");
      }
    });

    $("hintBtn").onclick = () => {
      hintsUsed++;
      const box = $("hintBox");
      box.hidden = false;
      box.textContent = `${t().show_hint || "Hint"}: ${g.hint || "Think about what goes together in daily life."}`;
      speak(`${t().hint_prefix || "Here is a hint."} ${g.hint || ""}`);
    };
  }

  function finishAssociation(g) {
    correct = associationCorrect;
    total = data.left.length;
    answered = true;
    if (correct === total) {
      setFeedback(t().correct_feedback || "Well done! That is correct.", "success");
      speak(g.success || t().correct_feedback || "Well done!");
    } else {
      setFeedback(t().supportive_feedback || "Good try! There is no rush. You can try again.", "supportive");
      speak(g.retry || t().supportive_feedback || "Good try. You can try again.");
    }
    $("area").innerHTML = `<p class="status success">${esc(t().activity_completed || "Activity completed")}</p>`;
    setButtons({ submit: true, again: true });
  }

  /* ------------------------------------------------------------------ */
  /* Picture Recognition                                                 */
  /* ------------------------------------------------------------------ */
  function renderRecognition() {
    const g = gameText();
    total = data.targets.length;
    selected = [];
    setStep(1, 3);
    const byDescription = String(data.pattern || "").endsWith("recall_by_description");
    const study = byDescription
      ? `<ul class="clue-list">${(data.descriptions || []).map((d) => `<li><b>${esc(d.label)}</b>: ${esc(d.clue)}</li>`).join("")}</ul>`
      : data.targets.map(studyItem).join("");
    const studyTitle = byDescription
      ? (data.prompt || t().listen_instructions || "Listen to the descriptions.")
      : (t().remember_pictures || "Remember these pictures.");
    $("area").innerHTML = `
      <h2>${esc(studyTitle)}</h2>
      <div id="show" class="study-strip">${study}</div>
      <p class="note">${esc(g.ready_prompt || "Tap I Am Ready to hide the pictures.")}</p>
      <div id="choices" class="tiles" hidden>${data.choices.map((x) => tile(x)).join("")}</div>`;
    setButtons({ hint: true });

    addReadyButton(t().im_ready || "I Am Ready", () => {
      $("show").hidden = true;
      $("choices").hidden = false;
      setStep(2, 3);
      $("area").querySelector("h2").textContent = t().select_seen || "Select the pictures you saw.";
      setFeedback(t().select_all_seen || "Select every picture you remember seeing.", "supportive");
      speak(g.choices_prompt || t().select_all_seen || "Select every picture you remember seeing.");
      setButtons({ submit: false, hint: true });
      $("choices").querySelector("button")?.focus();
    });

    listenTiles("choices", (btn) => {
      if (paused) return;
      const id = btn.dataset.id;
      if (selected.includes(id)) {
        selected = selected.filter((x) => x !== id);
        btn.classList.remove("selected");
        btn.setAttribute("aria-pressed", "false");
      } else {
        selected.push(id);
        btn.classList.add("selected");
        btn.setAttribute("aria-pressed", "true");
      }
      attempts = selected.length;
      setButtons({ submit: selected.length > 0, hint: true });
    });

    $("hintBtn").onclick = () => {
      hintsUsed++;
      const clues = (data.descriptions || []).map((d) => `${d.label}: ${d.clue}`).join(" ");
      setFeedback(`${t().hint_prefix || "Here is a hint."} ${clues}`, "supportive");
      speak(`${t().hint_prefix || "Here is a hint."} ${clues}`);
    };
  }

  /* ------------------------------------------------------------------ */
  /* Additional activities: distinct single-choice, multi-select and order tasks. */
  /* ------------------------------------------------------------------ */
  function renderExtra() {
    total = 1;
    const choices = data.choices || [];
    const multi = key === "grocery_choice" || key === "food_sort";
    const ordered = key === "daily_routine_order";
    if (ordered) total = (data.sequence || []).length;
    if (multi) total = (data.correct_ids || []).length;

    let intro = data.prompt || "Choose the answer that feels right.";
    let body = "";
    if (key === "count_objects") {
      body = `<h2>${esc(intro)}</h2><div class="tiles">${Array.from({length:data.count},()=>`<div class="study-item"><span class="emoji">${esc(data.count_emoji)}</span><span>${esc(data.count_label)}</span></div>`).join("")}</div><div id="choices" class="tiles">${choices.map(x=>tile(x)).join("")}</div>`;
    } else if (key === "grocery_choice") {
      body = `<h2>${esc(intro)}</h2><p class="note"><b>Shopping list:</b> ${esc((data.requested||[]).join(", "))}</p><p class="note">Tap each item you want to put in the basket, then submit.</p><div id="choices" class="tiles">${choices.map(x=>tile(x)).join("")}</div>`;
    } else if (key === "food_sort") {
      body = `<h2>${esc(intro)}</h2><p class="note">Tap every food item. Leave non-food objects unselected.</p><div id="choices" class="tiles">${choices.map(x=>tile(x)).join("")}</div>`;
    } else if (ordered) {
      body = `<h2>${esc(intro)}</h2><p class="note">Tap the activities in order, from first to last.</p><div id="choices" class="tiles">${choices.map(x=>tile(x)).join("")}</div><p id="orderProgress" class="note"></p>`;
    } else {
      const heading = key === "word_completion" ? `Complete the word: ${esc(data.masked_word || "")}` : esc(intro);
      body = `<h2>${heading}</h2>${key === "object_riddle" ? `<p class="note">${esc(data.clue || "")}</p>` : ""}<div id="choices" class="tiles">${choices.map(x=>tile(x)).join("")}</div>`;
    }
    $("area").innerHTML = body;
    setButtons({submit:multi,hint:false});
    if (multi) $("submit").disabled = false;

    listenTiles("choices", (btn) => {
      if (paused || answered) return;
      attempts++;
      const id = btn.dataset.id;
      if (multi) {
        if (selected.includes(id)) {
          selected = selected.filter(x=>x!==id);
          btn.classList.remove("selected"); btn.setAttribute("aria-pressed","false");
        } else {
          selected.push(id); btn.classList.add("selected"); btn.setAttribute("aria-pressed","true");
        }
        correct = selected.filter(x=>(data.correct_ids||[]).includes(x)).length -
                  selected.filter(x=>!(data.correct_ids||[]).includes(x)).length;
        $("submit").disabled = false;
        return;
      }
      if (ordered) {
        if (selected.includes(id)) return;
        selected.push(id); btn.classList.add("selected"); btn.setAttribute("aria-pressed","true");
        const expected = data.sequence || [];
        $("orderProgress").textContent = `Selected ${selected.length} of ${expected.length}`;
        if (selected.length < expected.length) return;
        answered = true;
        correct = selected.every((v,i)=>v===expected[i]) ? expected.length : 0;
      } else {
        answered = true;
        correct = id === data.answer ? 1 : 0;
        btn.classList.add(correct ? "correct" : "wrong");
      }
      setFeedback(correct > 0 ? (t().correct_feedback || "Well done! That is correct.") :
        (t().supportive_feedback || "Good try. You can take your time."), correct > 0 ? "success" : "supportive");
      setButtons({submit:true,again:true});
    });
  }

  /* ------------------------------------------------------------------ */
  /* Submission                                                          */
  /* ------------------------------------------------------------------ */
  async function submitResult(partial = false, fromFinish = false) {
    if (finished) return;
    let score = correct;
    let n = total;

    if (key === "association") {
      score = associationCorrect;
      n = data.left.length;
    }
    if (key === "recognition") {
      const targetIds = new Set(data.targets.map((x) => x.id));
      const hits = selected.filter((x) => targetIds.has(x)).length;
      const falseHits = selected.filter((x) => !targetIds.has(x)).length;
      score = Math.max(0, hits - falseHits);
      n = data.targets.length;
      answered = true;
    }
    if (key === "grocery_choice" || key === "food_sort") {
      const expected = new Set(data.correct_ids || []);
      const hits = selected.filter(x => expected.has(x)).length;
      const misses = [...expected].filter(x => !selected.includes(x)).length;
      const falseHits = selected.filter(x => !expected.has(x)).length;
      score = Math.max(0, hits - falseHits);
      n = Math.max(1, expected.size);
      answered = true;
    }
    if ((key === "sequence" || key === "missing_object" || ["object_riddle","word_completion","count_objects","daily_routine_order"].includes(key)) && !answered && !partial) {
      return;
    }
    if (!n) n = 1;

    finished = true;
    $("submit").disabled = true;
    $("submit").hidden = true;
    try {
      await post("/api/game/submit", {
        game_key: key,
        history_id: data && data.history_id ? data.history_id : undefined,
        total_questions: n,
        correct_answers: Math.max(0, Math.min(n, score)),
        reaction_time: (Date.now() - started) / 1000,
        attempts,
        hints_used: hintsUsed,
        completed: !partial,
      });
      const tr = t();
      const v = voiceText();
      const heading = partial
        ? (tr.progress_saved || "Progress saved")
        : (tr.activity_completed || "Activity completed");
      const message = partial
        ? (tr.finish_confirm_text || "Your progress so far will be saved. You can play again later.")
        : (tr.progress_saved || "Your progress has been saved.");
      $("result").innerHTML = `
        <div class="result">
          <h3>${esc(heading)}</h3>
          <p>${esc(message)}</p>
          <div class="btn-row">
            <a class="button patient-big-btn secondary" href="/patient">${esc(tr.back_to_activities || "Back to Activities")}</a>
          </div>
        </div>`;
      $("again").hidden = partial;
      setFeedback("", "");
      VoiceGuide.setCompleted(true);
      if (v.finish) speak(v.finish);
    } catch (e) {
      finished = false;
      setFeedback(e.message, "supportive");
      $("submit").disabled = false;
      $("submit").hidden = false;
    }
  }

  $("submit").addEventListener("click", () => submitResult(false, false));
  $("again").addEventListener("click", start);

  VoiceGuide.init().then(() => {
    VoiceGuide.onAutoplayBlocked = () => {
      const banner = $("voiceBanner");
      banner.textContent = t().tap_listen_again || "Tap Listen Again to hear the instructions.";
      banner.hidden = false;
    };
    start();
  });
})();
