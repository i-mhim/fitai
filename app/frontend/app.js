const app = document.querySelector("#app");
const account = document.querySelector("#account");
const announcement = document.querySelector("#announcement");
const weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];
const equipment = { wall: "Wall", stable_surface: "Stable elevated surface", spotter: "Spotter" };
const tabs = { assessment: "Assessment", availability: "Availability", plan: "Weekly plan", history: "Workout history" };
const tokenKey = "fitai.access_token";
const state = {
  token: sessionStorage.getItem(tokenKey), user: null, assessment: null, availability: null,
  view: "assessment", authMode: "login", plan: null, planDate: localDate(),
  history: [], moreHistory: false, workout: null, busy: false,
};

const escape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]
));
const title = (value) => value[0].toUpperCase() + value.slice(1);
const checked = (value) => value ? "checked" : "";

function localDate(date = new Date()) {
  const number = (value) => String(value).padStart(2, "0");
  return [date.getFullYear(), number(date.getMonth() + 1), number(date.getDate())].join("-");
}

function sessionDate(weekday, reference) {
  const [year, month, day] = reference.split("-").map(Number);
  const date = new Date(year, month - 1, day, 12);
  const index = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() + (weekdays.indexOf(weekday) - index + 7) % 7);
  return localDate(date);
}

async function api(path, { method = "GET", body, optional = false, authenticate = true } = {}) {
  const headers = {};
  if (authenticate && state.token) headers.Authorization = `Bearer ${state.token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(`/v1${path}`, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (optional && response.status === 404) return null;
  if (response.status === 401 && authenticate) {
    clearAccount();
    render();
    throw new Error("Your session expired. Sign in again.");
  }
  const data = await response.json();
  if (!response.ok) {
    const detail = data.detail;
    const message = typeof detail === "string" ? detail : detail?.reason
      ? reasons[detail.reason] : detail?.[0]?.msg;
    throw new Error(message || "FitAI couldn’t complete that request.");
  }
  return data;
}

function clearAccount() {
  sessionStorage.removeItem(tokenKey);
  Object.assign(state, {
    token: null, user: null, assessment: null, availability: null, plan: null,
    history: [], moreHistory: false, workout: null, view: "assessment", planDate: localDate(),
  });
}

const assessmentPath = () => `/assessments/${encodeURIComponent(state.assessment.assessment_id)}`;

function announce(text, error = false) {
  announcement.replaceChildren();
  if (!text) return;
  const message = document.createElement("p");
  message.className = error ? "notice error" : "notice";
  message.textContent = text;
  announcement.append(message);
}

async function perform(operation) {
  if (state.busy) return;
  state.busy = true;
  announce("");
  const controls = Array.from(document.querySelectorAll("button:not(:disabled)"));
  controls.forEach((control) => { control.disabled = true; });
  try {
    await operation();
    render();
    app.querySelector("h2")?.focus();
  } catch (error) {
    announce(error.message, true);
  } finally {
    state.busy = false;
    controls.forEach((control) => { control.disabled = false; });
  }
}

async function loadAccount() {
  state.user = await api("/auth/me");
  state.assessment = await api("/assessments/latest?goal_type=pushup_repetitions", { optional: true });
  state.view = state.assessment?.status === "completed" ? "plan" : "assessment";
  if (state.view === "plan") await loadPlan();
}

async function loadPlan() {
  state.plan = state.assessment
    ? await api(`${assessmentPath()}/weekly-plan?as_of=${encodeURIComponent(state.planDate)}`)
    : null;
}

async function loadHistory(before = "") {
  const query = new URLSearchParams({ limit: 20 });
  if (before) query.set("before", before);
  const logs = state.assessment ? await api(`${assessmentPath()}/workouts?${query}`) : [];
  state.history = before ? [...state.history, ...logs] : logs;
  state.moreHistory = logs.length === 20;
}

function hero() {
  const description = state.user ? "Your assessment, weekly training plan, and workout history." :
    "Set a push-up goal and build a weekly plan that adapts as you log your workouts.";
  return `<section class="hero"><h1>Push-up training</h1><p>${description}</p></section>`;
}

function authView() {
  const register = state.authMode === "register";
  return `<section class="panel auth">
    <h2 tabindex="-1">${register ? "Create an account" : "Sign in"}</h2>
    <form id="auth-form" class="stack">
      <label>Email<input required type="email" name="email" autocomplete="email" maxlength="320"></label>
      <label>Password<input required type="password" name="password" minlength="12" maxlength="128"
        autocomplete="${register ? "new-password" : "current-password"}"></label>
      ${register ? "<small>Use at least 12 characters.</small>" : ""}
      <button class="primary" type="submit">${register ? "Create account" : "Sign in"}</button>
    </form>
    <div class="actions"><button type="button" data-action="auth-mode">${register ? "Back to sign in" : "Create an account"}</button></div>
  </section>`;
}

function goalForm() {
  return `<h2 tabindex="-1">Set your push-up goal</h2>
    <form id="goal-form" class="stack">
      <label>Target push-ups<input name="target" type="number" min="1" max="2147483647" required value="20"></label>
      <label>Target timeframe in weeks<input name="weeks" type="number" min="1" max="104" required value="8"></label>
      <div><button class="primary">Start assessment</button></div>
    </form>`;
}

function assessmentView() {
  const current = state.assessment;
  if (!current) return goalForm();
  const question = current.next_question;
  if (!question) {
    return `<h2 tabindex="-1">${current.status === "completed" ? "Assessment complete" : "Assessment paused"}</h2>
      <p>${escape(current.message)}</p>
      <div class="actions">
        ${current.status === "completed" ? '<button class="primary" data-view="availability">Set weekly availability</button>' : ""}
        <button data-action="new-assessment">Start a new assessment</button>
      </div>`;
  }
  const choices = question.kind === "single_choice"
    ? question.options.map((option) => `<label class="choice">
        <input type="radio" name="choice" value="${escape(option.id)}" required>${escape(option.label)}
      </label>`).join("")
    : `<label>Repetitions<input name="reps" type="number" min="${escape(question.minimum ?? 0)}"
          max="${escape(question.maximum)}" required></label>
       <label class="choice"><input name="unknown" type="checkbox">I don’t know</label>`;
  return `<h2 tabindex="-1">Push-up assessment</h2>
    <p class="muted">${current.answered_count} answered · Goal of ${current.goal.target_value} reps</p>
    <form id="answer-form" class="stack">
      <fieldset><legend>${escape(question.prompt)}</legend>
        ${question.hint ? `<p class="muted">${escape(question.hint)}</p>` : ""}
        ${choices}
      </fieldset>
      <div><button class="primary">Continue</button></div>
    </form>`;
}

function availabilityView() {
  const savedDays = new Map(state.availability?.days.map((day) => [day.weekday, day.session_minutes]));
  const savedEquipment = state.availability?.equipment ?? [];
  return `<h2 tabindex="-1">Weekly availability</h2>
    <p class="muted">Choose training days, the time you have, and the equipment you can use.</p>
    <form id="availability-form" class="stack">
      <fieldset><legend>Training days</legend>
        ${weekdays.map((day) => `<div class="day">
          <label class="choice"><input type="checkbox" name="day" value="${day}" ${checked(savedDays.has(day))}>${title(day)}</label>
          <label><small>Minutes</small><input name="${day}" aria-label="${title(day)} minutes" type="number" min="1" max="1440"
            value="${savedDays.get(day) ?? 20}" required ${savedDays.has(day) ? "" : "disabled"}></label>
        </div>`).join("")}
      </fieldset>
      <fieldset><legend>Available equipment</legend>
        ${Object.entries(equipment).map(([key, label]) => `<label class="choice">
          <input type="checkbox" name="equipment" value="${key}" ${checked(savedEquipment.includes(key))}>${label}
        </label>`).join("")}
      </fieldset>
      <div><button class="primary">Save availability</button></div>
    </form>`;
}

const reasons = {
  availability_missing: "Set your weekly availability to see a plan.",
  no_eligible_exercise: "The planner didn’t find a push-up variation that matches your assessment and equipment.",
  no_session_fits: "Add an available day with at least 10 minutes.",
  feasibility_blocked: "Your assessment needs attention before a plan can be generated.",
  unsupported_goal: "Weekly plans are available for push-up goals.",
  workout_discomfort: "Your latest workout’s discomfort rating paused progression.",
  insufficient_history: "Log workouts to personalize your plan.",
  two_easy_completions: "Two comparable workouts met the planned reps with low exertion and zero discomfort.",
  high_exertion: "Your latest workout had a high exertion rating.",
  reported_discomfort: "Your latest workout included reported discomfort.",
  repeated_skips: "Two comparable sessions were skipped.",
  skipped_session: "Your latest session was skipped.",
  prescribed_reps_missed: "Your latest workout fell short of the planned sets or reps.",
  volume_cap: "You’ve reached the current plan’s volume cap.",
  minimum_volume: "You’re at the current plan’s minimum volume.",
  more_feedback_needed: "Keep logging workouts to establish a consistent pattern.",
  prescription_changed: "Log more workouts at the current prescription.",
};

function planView() {
  const plan = state.plan;
  const heading = '<h2 tabindex="-1">Weekly plan</h2>';
  if (!plan) return `${heading}<p>Complete an assessment to see your plan.</p><button class="primary" data-view="assessment">Go to assessment</button>`;
  const dateForm = `<form id="plan-form" class="actions"><label>Preview from
    <input name="date" type="date" required value="${escape(state.planDate)}"></label><button>Update preview</button></form>`;
  if (plan.status === "blocked") {
    const destination = ["availability_missing", "no_eligible_exercise", "no_session_fits"].includes(plan.reason)
      ? "availability" : "assessment";
    return `${heading}<p class="status">${escape(reasons[plan.reason] || plan.reason)}</p>
      <p class="muted">${escape(plan.feasibility.message)}</p>
      <button class="primary" data-view="${destination}">Review ${tabs[destination].toLowerCase()}</button>${dateForm}`;
  }
  const upcoming = plan.sessions.map((session) => ({
    session, day: sessionDate(session.weekday, state.planDate),
  })).sort((first, second) => first.day.localeCompare(second.day));
  return `${heading}
    ${plan.progression ? `<p class="status"><strong>${title(plan.progression.action)}</strong> ·
      ${escape(reasons[plan.progression.reason] || plan.progression.reason)}</p>` : ""}
    ${dateForm}
    <div class="stack session-list">
    ${upcoming.map(({ session, day }) => {
      const exercise = session.exercise;
      return `<article class="session">
        <h3>${title(session.weekday)} · <time datetime="${day}">${day}</time></h3>
        <p><strong>${escape(exercise.name)}</strong> · ${exercise.sets} × ${exercise.reps_per_set} reps</p>
        <p class="muted">${session.planned_minutes} min · ${exercise.rest_seconds_between_sets}s between sets</p>
        <button class="primary" data-action="log" data-date="${day}">Log workout</button>
      </article>`;
    }).join("")}
    </div>`;
}

function historyView() {
  return `<h2 tabindex="-1">Workout history</h2>
    ${state.history.length ? `<div class="stack">${state.history.map((log, index) => {
      const { outcome } = log;
      const performed = outcome.status === "performed";
      return `<article class="session"><h3><time datetime="${escape(log.workout_date)}">${escape(log.workout_date)}</time>
        · ${escape(log.planned_session.exercise.name)}</h3>
        <p>${performed ? `Reps by set: ${outcome.reps_by_set.join(", ")}` : "Skipped"}</p>
        <p class="muted">Exertion ${outcome.exertion ?? "—"} · Discomfort ${outcome.discomfort ?? "—"}</p>
        <button data-action="edit-log" data-index="${index}">Edit entry</button></article>`;
    }).join("")}</div>` : "<p>No workouts logged yet.</p>"}
    ${state.moreHistory ? '<div class="actions"><button data-action="older">Load older workouts</button></div>' : ""}`;
}

function workoutView() {
  const { day, session, outcome } = state.workout;
  const exercise = session.exercise;
  const skipped = outcome?.status === "skipped";
  return `<h2 tabindex="-1">${outcome ? "Edit workout" : "Log workout"}</h2>
    <p>${escape(day)} · ${escape(exercise.name)} · Planned ${exercise.sets} × ${exercise.reps_per_set} reps</p>
    <form id="workout-form" class="stack">
      <label>Outcome<select name="status">
        <option value="performed">Performed</option><option value="skipped" ${skipped ? "selected" : ""}>Skipped</option>
      </select></label>
      <label>Reps by set<input name="reps" type="text" maxlength="160"
        placeholder="5, 4" pattern="[0-9]+( *, *[0-9]+)*" value="${escape(outcome?.reps_by_set.join(", "))}" required ${skipped ? "disabled" : ""}>
        <small>Enter the reps you completed in each set, separated by commas.</small></label>
      <label>Exertion (0–10, optional)<input name="exertion" type="number" min="0" max="10"
        value="${escape(outcome?.exertion)}" ${skipped ? "disabled" : ""}></label>
      <label>Discomfort (0–10, optional)<input name="discomfort" type="number" min="0" max="10"
        value="${escape(outcome?.discomfort)}"></label>
      <div class="actions"><button class="primary">Save workout</button><button type="button" data-action="cancel-log">Cancel</button></div>
    </form>`;
}

function render() {
  account.innerHTML = state.user ? `<div class="account"><span class="email">${escape(state.user.email)}</span>
    <button data-action="sign-out">Sign out</button></div>` : "";
  if (!state.user) {
    app.innerHTML = hero() + authView();
    return;
  }
  const views = { assessment: assessmentView, availability: availabilityView, plan: planView, history: historyView };
  app.innerHTML = `${hero()}<div class="layout">
    <nav class="panel nav" aria-label="Training dashboard">
      ${Object.entries(tabs).map(([key, label]) =>
        `<button data-view="${key}" ${state.view === key ? 'aria-current="page"' : ""}>${label}</button>`).join("")}
    </nav><section class="panel">${state.workout ? workoutView() : views[state.view]()}</section></div>`;
}

async function navigate(view) {
  if (view === "availability") state.availability = await api("/availability", { optional: true });
  if (view === "plan") await loadPlan();
  if (view === "history") await loadHistory();
  state.workout = null;
  state.view = view;
}

function editLog(log) {
  state.workout = { day: log.workout_date, session: log.planned_session, outcome: log.outcome };
}

async function openWorkout(day) {
  const logs = await api(`${assessmentPath()}/workouts?limit=1&before=${nextDate(day)}`);
  if (logs[0]?.workout_date === day) {
    editLog(logs[0]);
    return;
  }
  const plan = await api(`${assessmentPath()}/weekly-plan?as_of=${day}`);
  if (plan.status !== "ready") throw new Error(reasons[plan.reason] || "This workout is unavailable.");
  const session = plan.sessions.find((candidate) => sessionDate(candidate.weekday, day) === day);
  if (!session) throw new Error("Your plan no longer has a workout on that date. Update the preview.");
  state.workout = { day, session };
}

function nextDate(value) {
  const [year, month, day] = value.split("-").map(Number);
  return localDate(new Date(year, month - 1, day + 1, 12));
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-view], button[data-action]");
  if (!button) return;
  if (button.dataset.view) {
    void perform(() => navigate(button.dataset.view));
    return;
  }
  const actions = {
    "auth-mode": () => { state.authMode = state.authMode === "login" ? "register" : "login"; },
    "sign-out": clearAccount,
    "new-assessment": () => { state.assessment = null; state.plan = null; },
    log: () => openWorkout(button.dataset.date),
    "edit-log": () => editLog(state.history[Number(button.dataset.index)]),
    "cancel-log": () => { state.workout = null; },
    older: () => loadHistory(state.history.at(-1).workout_date),
  };
  void perform(actions[button.dataset.action]);
});

document.addEventListener("change", ({ target }) => {
  const form = target.form;
  if (form?.id === "availability-form" && target.name === "day") {
    form.elements.namedItem(target.value).disabled = !target.checked;
  }
  if (form?.id === "answer-form" && target.name === "unknown") {
    form.elements.reps.disabled = target.checked;
  }
  if (form?.id === "workout-form" && target.name === "status") {
    form.elements.reps.disabled = target.value === "skipped";
    form.elements.exertion.disabled = target.value === "skipped";
  }
});

const forms = {
  async "auth-form"(data) {
    const credentials = Object.fromEntries(data);
    const token = await api(`/auth/${state.authMode}`, { method: "POST", body: credentials, authenticate: false });
    state.token = token.access_token;
    sessionStorage.setItem(tokenKey, state.token);
    try { await loadAccount(); } catch (error) { clearAccount(); throw error; }
  },
  async "goal-form"(data) {
    state.assessment = await api("/assessments", { method: "POST", body: {
      goal_type: "pushup_repetitions", target_value: Number(data.get("target")), requested_weeks: Number(data.get("weeks")),
    } });
  },
  async "answer-form"(data) {
    const value = data.get("choice") ?? (data.has("unknown") ? "unknown" : Number(data.get("reps")));
    state.assessment = await api(`${assessmentPath()}/answers`, { method: "POST", body: {
      question_id: state.assessment.next_question.id, value,
    } });
  },
  async "availability-form"(data) {
    state.availability = await api("/availability", { method: "PUT", body: {
      days: data.getAll("day").map((weekday) => ({ weekday, session_minutes: Number(data.get(weekday)) })),
      equipment: data.getAll("equipment"),
    } });
    announce("Availability saved.");
  },
  async "plan-form"(data) {
    const date = data.get("date");
    const plan = state.assessment
      ? await api(`${assessmentPath()}/weekly-plan?as_of=${encodeURIComponent(date)}`) : null;
    state.planDate = date;
    state.plan = plan;
  },
  async "workout-form"(data) {
    const { day, session } = state.workout;
    const status = data.get("status");
    const rating = (name) => data.get(name) ? Number(data.get(name)) : null;
    await api(`${assessmentPath()}/workouts/${day}`, { method: "PUT", body: {
      exercise_key: session.exercise.key, status,
      reps_by_set: status === "performed" ? data.get("reps").split(",").map(Number) : [],
      exertion: rating("exertion"), discomfort: rating("discomfort"),
    } });
    await navigate("history");
    announce("Workout saved.");
  },
};

document.addEventListener("submit", (event) => {
  const handler = forms[event.target.id];
  if (!handler) return;
  event.preventDefault();
  const data = new FormData(event.target);
  void perform(() => handler(data));
});

if (state.token) {
  void perform(async () => {
    try { await loadAccount(); } catch (error) { clearAccount(); render(); throw error; }
  });
} else {
  render();
}
