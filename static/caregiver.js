/* Caretaker dashboard: patients, observations, reminders, plans, voice and reports. */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  let patients = [];
  let lastPlan = null;
  let lastPlanPayload = null;

  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  async function api(url, opt = {}) {
    const r = await fetch(url, { headers: { "Content-Type": "application/json" }, ...opt });
    let d = {};
    try { d = await r.json(); } catch { d = {}; }
    if (!r.ok) throw new Error(d.error || "Request failed");
    return d;
  }

  function when(value) {
    if (!value) return "—";
    return String(value).replace("T", " ").slice(0, 19);
  }

  function selectedIds() {
    return [...document.querySelectorAll(".patient-check:checked")].map((x) => Number(x.value));
  }

  function setStatus(id, text, kind = "success") {
    const el = $(id);
    el.textContent = text || "";
    el.className = "status " + kind;
    el.hidden = !text;
  }

  function fillSelect(id, placeholder = "Select linked patient") {
    const el = $(id);
    if (!el) return;
    const current = el.value;
    el.innerHTML = `<option value="">${esc(placeholder)}</option>` + patients.map((p) =>
      `<option value="${p.id}">${esc(p.full_name)} (${esc(p.patient_code)})</option>`).join("");
    if (current && patients.some((p) => String(p.id) === current)) el.value = current;
  }

  async function loadPatients() {
    patients = await api("/api/patients");
    if (!patients.length) {
      $("patientChoices").innerHTML = '<p class="status warning">No patients linked yet. Register a patient or link an existing Patient ID above.</p>';
    } else {
      $("patientChoices").innerHTML = patients.map((p) => `
        <div class="patient-choice">
          <input class="patient-check" id="pc-${p.id}" type="checkbox" value="${p.id}">
          <label class="patient-choice-label" for="pc-${p.id}">
            <span><b>${esc(p.full_name)}</b><small>Patient ID: ${esc(p.patient_code)} · Linked ${when(p.linked_at)}</small></span>
          </label>
          <button type="button" class="danger small" data-unlink="${p.id}" aria-label="Unlink ${esc(p.full_name)}">Unlink</button>
        </div>`).join("");
    }
    ["observationPatient", "reminderPatient", "communicationPatient", "preferencesPatient", "voicePatient", "contentPatient"].forEach((id) => fillSelect(id));
    $("patientChoices").querySelectorAll("[data-unlink]").forEach((btn) => {
      btn.addEventListener("click", async (e) => {
        e.preventDefault();
        const p = patients.find((x) => String(x.id) === btn.dataset.unlink);
        if (!p) return;
        if (!window.confirm(`Unlink ${p.full_name} (${p.patient_code}) from your care list? You can link them again later with their Patient ID.`)) return;
        try {
          await api(`/api/patients/${p.id}/link`, { method: "DELETE" });
          setStatus("selectionMsg", `${p.full_name} has been unlinked.`, "success");
          await loadPatients();
        } catch (err) { setStatus("selectionMsg", err.message, "error"); }
      });
    });
  }

  async function loadCaretaker() {
    try {
      const me = await api("/api/caretaker/me");
      $("caretakerName").textContent = me.full_name || me.caretaker_code || "Caretaker";
      $("caretakerName").hidden = false;
    } catch { /* header remains usable */ }
  }

  /* ------------------------------------------------------------------ */
  /* Tabs                                                                */
  /* ------------------------------------------------------------------ */
  document.querySelectorAll(".tabs button[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tabs button[data-tab]").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => { panel.hidden = panel.id !== "tab-" + btn.dataset.tab; });
    });
  });

  /* ------------------------------------------------------------------ */
  /* Add / link patient                                                  */
  /* ------------------------------------------------------------------ */
  $("add").addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.target));
    try {
      const x = await api("/api/patients", { method: "POST", body: JSON.stringify(d) });
      setStatus("msg", `Patient ${x.patient_code} registered and linked to your account.`, "success");
      e.target.reset();
      await loadPatients();
      const check = document.querySelector(`.patient-check[value="${x.id}"]`);
      if (check) check.checked = true;
    } catch (err) { setStatus("msg", err.message, "error"); }
  });

  $("linkPatient").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const d = Object.fromEntries(new FormData(e.target));
      const x = await api("/api/patients/link", { method: "POST", body: JSON.stringify(d) });
      setStatus("linkMsg", x.message, "success");
      e.target.reset();
      await loadPatients();
    } catch (err) { setStatus("linkMsg", err.message, "error"); }
  });

  /* ------------------------------------------------------------------ */
  /* Reports                                                             */
  /* ------------------------------------------------------------------ */
  function drawBars(target, rows, key, title, suffix = "") {
    const w = 760, h = Math.max(190, rows.length * 62 + 45), left = 190, right = 65, top = 18;
    const plot = w - left - right;
    const max = Math.max(1, ...rows.map((r) => Number(r[key] || 0)));
    const bars = rows.map((r, i) => {
      const y = top + i * 62;
      const v = Number(r[key] || 0);
      const bw = plot * v / max;
      return `<text x="${left - 12}" y="${y + 22}" text-anchor="end" font-size="14" fill="#1A237E">${esc(r.full_name)}</text>
        <rect x="${left}" y="${y + 5}" width="${plot}" height="27" rx="6" fill="#E8EAF6"/>
        <rect x="${left}" y="${y + 5}" width="${bw}" height="27" rx="6" fill="#0D47A1"/>
        <text x="${left + bw + 8}" y="${y + 24}" font-size="14" fill="#1A237E">${v}${suffix}</text>`;
    }).join("");
    $(target).innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(title)} chart" style="width:100%;height:auto;max-height:420px">
      <text x="${left}" y="12" font-size="13" fill="#37474F">${esc(title)}</text>${bars}</svg>`;
  }

  function accuracyChart(sessions) {
    const rows = sessions.slice().reverse();
    if (!rows.length) return '<p class="note">No sessions yet.</p>';
    const w = 760, h = 240, L = 50, R = 20, T = 20, B = 50;
    const pts = rows.map((x, i) => {
      const xx = L + (rows.length === 1 ? 0 : i * (w - L - R) / (rows.length - 1));
      const yy = T + (100 - Number(x.accuracy)) * (h - T - B) / 100;
      return `${xx},${yy}`;
    }).join(" ");
    const dots = rows.map((x, i) => {
      const xx = L + (rows.length === 1 ? 0 : i * (w - L - R) / (rows.length - 1));
      const yy = T + (100 - Number(x.accuracy)) * (h - T - B) / 100;
      return `<circle cx="${xx}" cy="${yy}" r="5" fill="#0D47A1"><title>${esc(x.game_name)}: ${x.accuracy}% · ${when(x.created_at)}</title></circle>`;
    }).join("");
    return `<div class="chart"><svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto" role="img" aria-label="Accuracy over recent sessions">
      <line x1="${L}" y1="${T}" x2="${L}" y2="${h - B}" stroke="#9FA8DA" stroke-width="2"/>
      <line x1="${L}" y1="${h - B}" x2="${w - R}" y2="${h - B}" stroke="#9FA8DA" stroke-width="2"/>
      <text x="4" y="${T + 5}" font-size="12" fill="#37474F">100%</text>
      <text x="12" y="${(T + h - B) / 2}" font-size="12" fill="#37474F">50%</text>
      <text x="22" y="${h - B}" font-size="12" fill="#37474F">0%</text>
      <polyline points="${pts}" fill="none" stroke="#0D47A1" stroke-width="4"/>
      ${dots}
      <text x="${w / 2}" y="${h - 10}" text-anchor="middle" font-size="12" fill="#37474F">Sessions (oldest → newest)</text>
    </svg></div>`;
  }

  function renderReport(p) {
    const sessions = p.sessions || [];
    const completed = sessions.filter((s) => s.completed).length;
    const avg = sessions.length ? (sessions.reduce((sum, s) => sum + Number(s.accuracy || 0), 0) / sessions.length).toFixed(1) : null;
    const last = sessions[0]?.created_at;
    const weekAgo = Date.now() - 7 * 24 * 3600 * 1000;
    const recent = sessions.filter((s) => new Date(s.created_at).getTime() >= weekAgo).length;

    const summary = `
      <div class="grid-3">
        <div class="subpanel"><h3>Completed activities</h3><p style="font-size:1.5rem;font-weight:800">${completed}</p></div>
        <div class="subpanel"><h3>Average accuracy</h3><p style="font-size:1.5rem;font-weight:800">${avg == null ? "—" : avg + "%"}</p></div>
        <div class="subpanel"><h3>Participated this week</h3><p style="font-size:1.5rem;font-weight:800">${recent}</p></div>
      </div>
      <p><b>Last activity:</b> ${when(last)}</p>`;

    const gameTable = `
      <div class="report-section"><h3>Activity summary and adaptive difficulty</h3>
        <div class="tablewrap"><table>
          <thead><tr><th>Activity</th><th>Sessions</th><th>Average accuracy</th><th>Current level</th><th>How the level adapts</th></tr></thead>
          <tbody>${(p.games || []).map((x) => `<tr>
            <td>${esc(x.game_name)}</td><td>${x.sessions}</td>
            <td>${x.average_accuracy == null ? "—" : x.average_accuracy + "%"}</td>
            <td>${esc(x.current_level)}</td>
            <td>${esc(levelExplanation(x.current_level))}</td>
          </tr>`).join("") || '<tr><td colspan="5">No activity data yet.</td></tr>'}</tbody>
        </table></div>
      </div>`;

    const sessionTable = `
      <div class="report-section"><h3>Recent participation</h3>
        <div class="tablewrap"><table>
          <thead><tr><th>When</th><th>Activity</th><th>Level</th><th>Score</th><th>Accuracy</th><th>Hints</th><th>Completed</th></tr></thead>
          <tbody>${sessions.slice(0, 25).map((x) => `<tr>
            <td>${when(x.created_at)}</td><td>${esc(x.game_name)}</td><td>${esc(x.difficulty)}</td>
            <td>${x.correct_answers}/${x.total_questions}</td><td>${x.accuracy}%</td>
            <td>${x.hints_used || 0}</td><td>${x.completed ? "Yes" : "Partly"}</td>
          </tr>`).join("") || '<tr><td colspan="7">No activity results yet.</td></tr>'}</tbody>
        </table></div>
      </div>`;

    const decisions = `
      <div class="report-section"><h3>Adaptive difficulty decisions</h3>
        <div class="tablewrap"><table>
          <thead><tr><th>Activity</th><th>Level change</th><th>Decision</th><th>Reason</th><th>When</th></tr></thead>
          <tbody>${(p.decisions || []).map((x) => `<tr>
            <td>${esc(x.game_name)}</td><td>${esc(x.previous_level)} → ${esc(x.recommended_level)}</td>
            <td>${esc(x.decision)}</td><td>${esc(x.reason)}</td><td>${when(x.created_at)}</td>
          </tr>`).join("") || '<tr><td colspan="5">No adaptive decisions yet.</td></tr>'}</tbody>
        </table></div>
      </div>`;

    return summary + accuracyChart(sessions) + gameTable + sessionTable + decisions;
  }

  function levelExplanation(level) {
    if (level === "Hard") return "More items and choices. The app keeps this level only while accuracy and comfort remain steady.";
    if (level === "Medium") return "A moderate number of items. The app moves up or down after several sessions.";
    return "Fewer items and choices. The app starts here and only increases after repeated success.";
  }

  async function viewOne() {
    const ids = selectedIds();
    if (ids.length !== 1) {
      setStatus("selectionMsg", "Select exactly one patient to view an individual report.", "warning");
      return;
    }
    try {
      const p = await api("/api/progress/" + ids[0]);
      $("dash").hidden = false;
      $("comparison").hidden = true;
      $("welcome").textContent = `Progress: ${p.patient.full_name} (${p.patient.patient_code})`;
      $("progress").innerHTML = renderReport(p);
      setStatus("selectionMsg", "", "success");
      $("dash").scrollIntoView({ block: "start" });
    } catch (err) { setStatus("selectionMsg", err.message, "error"); }
  }

  async function compare() {
    const ids = selectedIds();
    if (ids.length < 2 || ids.length > 10) {
      setStatus("selectionMsg", "Select between 2 and 10 patients to compare.", "warning");
      return;
    }
    try {
      const rows = await api("/api/progress/compare", { method: "POST", body: JSON.stringify({ patient_ids: ids }) });
      $("comparison").hidden = false;
      $("dash").hidden = true;
      $("comparisonSummary").innerHTML = `<div class="tablewrap"><table>
        <thead><tr><th>Patient</th><th>Patient ID</th><th>Sessions</th><th>Average accuracy</th><th>Last activity</th></tr></thead>
        <tbody>${rows.map((x) => `<tr><td>${esc(x.full_name)}</td><td>${esc(x.patient_code)}</td><td>${x.sessions}</td>
          <td>${x.average_accuracy == null ? "—" : x.average_accuracy + "%"}</td><td>${when(x.last_activity)}</td></tr>`).join("")}</tbody>
      </table></div>`;
      drawBars("comparisonChart", rows, "average_accuracy", "Average accuracy", "%");
      drawBars("sessionChart", rows, "sessions", "Completed sessions");
      setStatus("selectionMsg", "", "success");
      $("comparison").scrollIntoView({ block: "start" });
    } catch (err) { setStatus("selectionMsg", err.message, "error"); }
  }

  $("viewOne").addEventListener("click", viewOne);
  $("compare").addEventListener("click", compare);

  /* ------------------------------------------------------------------ */
  /* Observations                                                        */
  /* ------------------------------------------------------------------ */
  $("observationForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.target));
    const pid = d.patient_id;
    if (!pid) { setStatus("observationMsg", "Select a patient first.", "warning"); return; }
    delete d.patient_id;
    try {
      await api(`/api/patients/${pid}/observations`, { method: "POST", body: JSON.stringify(d) });
      setStatus("observationMsg", "Observation saved.", "success");
      e.target.reset();
      fillSelect("observationPatient");
      $("observationPatient").value = pid;
      await loadObservations(pid);
    } catch (err) { setStatus("observationMsg", err.message, "error"); }
  });

  async function loadObservations(pid) {
    if (!pid) return;
    try {
      const rows = await api(`/api/patients/${pid}/observations`);
      $("observationList").innerHTML = rows.length ? `<table>
        <thead><tr><th>When</th><th>Mood</th><th>Activities</th><th>Hobbies</th><th>Communication</th><th>Notes</th></tr></thead>
        <tbody>${rows.map((x) => `<tr><td>${when(x.created_at)}</td><td>${esc(x.mood || "—")}</td>
          <td>${esc(x.preferred_activities || "—")}</td><td>${esc(x.hobbies || "—")}</td>
          <td>${esc(x.communication_preferences || "—")}</td><td>${esc(x.notes || "—")}</td></tr>`).join("")}</tbody>
      </table>` : '<p class="note">No observations recorded for this patient yet.</p>';
    } catch (err) { $("observationList").innerHTML = `<p class="status error">${esc(err.message)}</p>`; }
  }

  /* ------------------------------------------------------------------ */
  /* Reminders                                                           */
  /* ------------------------------------------------------------------ */
  $("reminderForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.target));
    const pid = d.patient_id;
    if (!pid) { setStatus("reminderMsg", "Select a patient first.", "warning"); return; }
    const days = [...$("reminderDays").querySelectorAll("input:checked")].map((x) => x.value);
    if (!days.length) { setStatus("reminderMsg", "Choose at least one day.", "warning"); return; }
    const payload = {
      reminder_time: d.reminder_time,
      days_of_week: days.join(","),
      message: d.message || "",
      enabled: true,
    };
    try {
      await api(`/api/patients/${pid}/reminders`, { method: "POST", body: JSON.stringify(payload) });
      setStatus("reminderMsg", "Reminder saved.", "success");
      e.target.reset();
      $("reminderDays").querySelectorAll("input").forEach((x) => { x.checked = true; });
      fillSelect("reminderPatient");
      $("reminderPatient").value = pid;
      await loadReminders(pid);
    } catch (err) { setStatus("reminderMsg", err.message, "error"); }
  });

  async function loadReminders(pid) {
    if (!pid) return;
    try {
      const rows = await api(`/api/patients/${pid}/reminders`);
      $("reminderList").innerHTML = rows.length ? `<table>
        <thead><tr><th>Time</th><th>Days</th><th>Message</th><th>Enabled</th><th></th></tr></thead>
        <tbody>${rows.map((x) => `<tr><td>${esc(x.reminder_time)}</td><td>${esc(x.days_of_week)}</td>
          <td>${esc(x.message || "—")}</td><td>${x.enabled ? "Yes" : "No"}</td>
          <td><button type="button" class="danger small" data-del-reminder="${x.id}">Delete</button></td></tr>`).join("")}</tbody>
      </table>` : '<p class="note">No reminders saved for this patient yet.</p>';
      $("reminderList").querySelectorAll("[data-del-reminder]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!window.confirm("Delete this reminder? This cannot be undone.")) return;
          try {
            await api(`/api/patients/${pid}/reminders/${btn.dataset.delReminder}`, { method: "DELETE" });
            setStatus("reminderMsg", "Reminder deleted.", "success");
            await loadReminders(pid);
          } catch (err) { setStatus("reminderMsg", err.message, "error"); }
        });
      });
    } catch (err) { $("reminderList").innerHTML = `<p class="status error">${esc(err.message)}</p>`; }
  }

  /* ------------------------------------------------------------------ */
  /* Communication Agent                                                 */
  /* ------------------------------------------------------------------ */
  function putList(id, items) {
    const ul = $(id);
    ul.replaceChildren();
    (items || []).forEach((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      ul.appendChild(li);
    });
  }

  function renderPlan(plan) {
    lastPlan = plan;
    $("communicationPatientName").textContent = "Communication plan for " + plan.patient_name;
    $("communicationTone").textContent = plan.tone || "Warm and encouraging";
    putList("communicationTopics", plan.key_topics);
    putList("communicationMessages", plan.message_templates);
    $("communicationStrategy").textContent = plan.communication_strategy || "Use clear, simple language.";
    putList("communicationConsiderations", plan.special_considerations);
    putList("communicationEngagement", plan.engagement_activities);
    putList("communicationAvoid", plan.avoid);
    putList("communicationConfusion", plan.confusion_support);
    putList("communicationAgitation", plan.agitation_support);
    $("communicationDisclaimer").textContent = plan.disclaimer || "This is a supportive communication suggestion, not a medical diagnosis.";
    $("communicationResults").hidden = false;
    $("communicationSave").disabled = Boolean(plan.saved);
    $("communicationRead").disabled = false;
  }

  async function generatePlan(save = false) {
    const form = $("communicationForm");
    const patientId = form.elements.patient_id.value;
    if (!patientId) { setStatus("communicationStatus", "Select a patient first.", "warning"); return; }
    const payload = Object.fromEntries(new FormData(form));
    delete payload.patient_id;
    payload.save = save;
    lastPlanPayload = { patientId, payload };
    setStatus("communicationStatus", "Generating suggestions…", "warning");
    $("communicationResults").hidden = true;
    try {
      const plan = await api(`/api/patients/${encodeURIComponent(patientId)}/communication-plan`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderPlan(plan);
      setStatus("communicationStatus", save ? "Plan generated and saved." : "Communication plan generated.", "success");
      await loadPlans(patientId);
    } catch (err) { setStatus("communicationStatus", err.message, "error"); }
  }

  $("communicationForm").addEventListener("submit", (e) => { e.preventDefault(); generatePlan(false); });
  $("communicationNew").addEventListener("click", () => generatePlan(false));
  $("communicationSave").addEventListener("click", () => generatePlan(true));
  $("communicationRead").addEventListener("click", () => {
    if (!lastPlan) return;
    const text = [
      lastPlan.tone,
      (lastPlan.key_topics || []).join(". "),
      (lastPlan.message_templates || []).join(" "),
      lastPlan.communication_strategy,
      (lastPlan.engagement_activities || []).join(". "),
    ].filter(Boolean).join(". ");
    const lang = lastPlan.language || "en";
    if (!("speechSynthesis" in window)) {
      setStatus("communicationStatus", "Read Aloud is not available in this browser. The plan is shown as text.", "warning");
      return;
    }
    const voices = window.speechSynthesis.getVoices() || [];
    const match = voices.find((v) => (v.lang || "").toLowerCase().startsWith(lang));
    if (!match) {
      setStatus("communicationStatus", "No installed voice matches this language. The plan is shown as text.", "warning");
      return;
    }
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = match;
    u.lang = match.lang;
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
    setStatus("communicationStatus", "Reading the plan aloud.", "success");
  });

  async function loadPlans(pid) {
    if (!pid) return;
    try {
      const rows = await api(`/api/patients/${pid}/communication-plans`);
      $("communicationPlans").innerHTML = rows.length ? `<table>
        <thead><tr><th>When</th><th>Language</th><th>Tone</th><th>Topics</th><th></th></tr></thead>
        <tbody>${rows.map((x, i) => `<tr><td>${when(x.created_at)}</td><td>${esc(x.language)}</td>
          <td>${esc((x.plan && x.plan.tone) || "—")}</td>
          <td>${esc(((x.plan && x.plan.key_topics) || []).slice(0, 3).join(", "))}</td>
          <td><button type="button" class="secondary small" data-view-plan="${i}">View</button></td></tr>`).join("")}</tbody>
      </table>` : '<p class="note">No saved plans for this patient yet.</p>';
      $("communicationPlans").querySelectorAll("[data-view-plan]").forEach((btn) => {
        btn.addEventListener("click", () => renderPlan({ ...rows[Number(btn.dataset.viewPlan)].plan, saved: true }));
      });
    } catch (err) { $("communicationPlans").innerHTML = `<p class="status error">${esc(err.message)}</p>`; }
  }

  /* ------------------------------------------------------------------ */
  /* Preferences                                                         */
  /* ------------------------------------------------------------------ */
  $("preferencesPatient").addEventListener("change", async (e) => {
    const pid = e.target.value;
    if (!pid) return;
    try {
      const data = await api(`/api/patients/${pid}/preferences`);
      const p = data.preferences;
      const form = $("preferencesForm");
      form.elements.preferred_language.value = p.preferred_language || "";
      form.elements.speech_speed.value = p.speech_speed;
      form.elements.speech_volume.value = p.speech_volume;
      form.elements.repetition_interval.value = p.repetition_interval;
      form.elements.voice_enabled.checked = Boolean(p.voice_enabled);
      form.elements.auto_repeat_enabled.checked = Boolean(p.auto_repeat_enabled);
      setStatus("preferencesMsg", "", "success");
    } catch (err) { setStatus("preferencesMsg", err.message, "error"); }
  });

  $("preferencesForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const pid = form.elements.patient_id.value;
    if (!pid) { setStatus("preferencesMsg", "Select a patient first.", "warning"); return; }
    const payload = {
      preferred_language: form.elements.preferred_language.value || null,
      speech_speed: Number(form.elements.speech_speed.value),
      speech_volume: Number(form.elements.speech_volume.value),
      repetition_interval: Number(form.elements.repetition_interval.value),
      voice_enabled: form.elements.voice_enabled.checked,
      auto_repeat_enabled: form.elements.auto_repeat_enabled.checked,
    };
    try {
      await api(`/api/patients/${pid}/preferences`, { method: "PUT", body: JSON.stringify(payload) });
      setStatus("preferencesMsg", "Patient preferences saved.", "success");
    } catch (err) { setStatus("preferencesMsg", err.message, "error"); }
  });

  /* ------------------------------------------------------------------ */
  /* Voice profiles                                                      */
  /* ------------------------------------------------------------------ */
  $("voiceForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const r = await fetch("/api/voice/profile", { method: "POST", body: fd });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || "Upload failed");
      setStatus("voiceMsg", d.message || "Voice profile saved.", "success");
      e.target.reset();
      await loadVoiceProfiles();
    } catch (err) { setStatus("voiceMsg", err.message, "error"); }
  });

  async function loadVoiceProfiles() {
    try {
      const rows = await api("/api/voice/profile");
      $("voiceProfiles").innerHTML = rows.length ? `<table>
        <thead><tr><th>Patient</th><th>Speaker</th><th>Consented</th><th></th></tr></thead>
        <tbody>${rows.map((x) => `<tr><td>${esc(patientName(x.patient_id))}</td><td>${esc(x.speaker_name)}</td>
          <td>${when(x.consented_at)}</td>
          <td><button type="button" class="danger small" data-del-voice="${esc(x.id)}">Delete</button></td></tr>`).join("")}</tbody>
      </table>` : '<p class="note">No consented voice profiles saved.</p>';
      $("voiceProfiles").querySelectorAll("[data-del-voice]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!window.confirm("Delete this voice profile? The audio file will also be removed. This cannot be undone.")) return;
          try {
            await api(`/api/voice/profile/${encodeURIComponent(btn.dataset.delVoice)}`, { method: "DELETE" });
            setStatus("voiceMsg", "Voice profile deleted.", "success");
            await loadVoiceProfiles();
          } catch (err) { setStatus("voiceMsg", err.message, "error"); }
        });
      });
    } catch (err) { $("voiceProfiles").innerHTML = `<p class="status error">${esc(err.message)}</p>`; }
  }

  function patientName(id) {
    const p = patients.find((x) => Number(x.id) === Number(id));
    return p ? `${p.full_name} (${p.patient_code})` : "Patient " + id;
  }

  async function loadEngines() {
    try {
      const d = await api("/api/voice/status");
      const engines = d.engines || {};
      const labels = {
        xtts: "XTTS voice cloning",
        indicf5_kannada: "Kannada voice model",
        speech_recognition: "Speech recognition",
      };
      const parts = Object.entries(engines).map(([key, value]) => `${labels[key] || key}: ${value}`);
      $("engineStatus").textContent = "Optional voice engines: " + parts.join(" · ") +
        ". The browser voice is the free default and needs no model.";
    } catch { /* optional */ }
  }

  /* ------------------------------------------------------------------ */
  /* Shared content history and repetition prevention                    */
  /* ------------------------------------------------------------------ */
  function tableOf(rows, columns) {
    if (!rows || !rows.length) return '<p class="note">Nothing recorded yet.</p>';
    return `<table><thead><tr>${columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
      <tbody>${rows.map((row) => `<tr>${row.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }

  async function loadContent(pid) {
    if (!pid) return;
    try {
      const d = await api(`/api/patients/${pid}/content-history`);
      const s = d.repetition_prevention || {};
      $("contentSummary").hidden = false;
      setStatus("contentStatus",
        `Repetition prevention is ${s.enabled ? "on" : "off"}. ${s.tracked_presentations || 0} presentations tracked, ` +
        `${s.unique_questions_seen || 0} different questions seen, ${s.completed || 0} completed, ${s.skipped || 0} skipped. ` +
        `Recent questions avoided: ${s.recent_window || 0}. Older content reuse: ${s.reuse_enabled ? "allowed after cooldown" : "off"}.`,
        "success");
      $("contentGames").innerHTML = tableOf((d.recent_games || []).map((x) => [x.game, x.count]), ["Activity", "Times shown"]);
      $("contentCategories").innerHTML = tableOf((d.categories_explored || []).map((x) => [x.category, x.count]), ["Category", "Times explored"]);
      $("contentQuestions").innerHTML = tableOf((d.recent_questions || []).map((x) =>
        [when(x.presented_at), x.game, x.category, x.difficulty, x.status]),
        ["When", "Activity", "Category", "Difficulty", "Status"]);
      const avail = d.content_availability || {};
      $("contentAvailability").textContent = "Available questions: " +
        Object.entries(avail).map(([k, v]) => `${k}: ${v}`).join(" · ");
      const cfg = d.settings || {};
      $("contentWindow").value = cfg.recent_window || 5;
      $("contentReuse").checked = Boolean(cfg.reuse_enabled);
      $("contentCooldown").value = cfg.cooldown_days || 30;
      $("contentPreferred").value = cfg.preferred_categories || "";
      setStatus("contentMsg", "", "success");
    } catch (err) { setStatus("contentMsg", err.message, "error"); }
  }

  $("contentPatient").addEventListener("change", (e) => loadContent(e.target.value));
  $("contentForm").addEventListener("submit", (e) => {
    e.preventDefault();
    loadContent(e.target.elements.patient_id.value);
  });
  $("contentSettingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pid = $("contentPatient").value;
    if (!pid) { setStatus("contentSettingsMsg", "Select a patient first.", "warning"); return; }
    const f = e.target.elements;
    try {
      await api(`/api/patients/${pid}/content-settings`, {
        method: "PUT",
        body: JSON.stringify({
          recent_window: Number(f.recent_window.value),
          reuse_enabled: f.reuse_enabled.checked,
          cooldown_days: Number(f.cooldown_days.value),
          preferred_categories: f.preferred_categories.value,
        }),
      });
      setStatus("contentSettingsMsg", "Content settings saved.", "success");
      await loadContent(pid);
    } catch (err) { setStatus("contentSettingsMsg", err.message, "error"); }
  });
  $("refreshContent").addEventListener("click", async () => {
    try {
      const d = await api("/api/content/refresh", { method: "POST" });
      setStatus("contentSettingsMsg", "Content library refreshed. Available: " +
        Object.entries(d.available || {}).map(([k, v]) => `${k}: ${v}`).join(" · "), "success");
      if ($("contentPatient").value) await loadContent($("contentPatient").value);
    } catch (err) { setStatus("contentSettingsMsg", err.message, "error"); }
  });

  /* ------------------------------------------------------------------ */
  /* Patient select wiring                                               */
  /* ------------------------------------------------------------------ */
  $("observationPatient").addEventListener("change", (e) => loadObservations(e.target.value));
  $("reminderPatient").addEventListener("change", (e) => loadReminders(e.target.value));
  $("communicationPatient").addEventListener("change", (e) => loadPlans(e.target.value));

  $("logout").addEventListener("click", async () => {
    try { await fetch("/api/caretaker/logout", { method: "POST" }); } catch {}
    location.href = "/caretaker/login";
  });

  /* ------------------------------------------------------------------ */
  /* Boot                                                                */
  /* ------------------------------------------------------------------ */
  Promise.all([loadCaretaker(), loadPatients()])
    .then(() => Promise.all([loadVoiceProfiles(), loadEngines()]))
    .catch((err) => { $("patientChoices").innerHTML = `<p class="status error">${esc(err.message)}</p>`; });
})();
