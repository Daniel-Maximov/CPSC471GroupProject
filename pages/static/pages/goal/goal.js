import { Goal } from "./models.js";
import { render as draw } from "./render.js";

// ===== State =====

function readJson(id, fallback) {
  const node = document.getElementById(id);
  return node ? JSON.parse(node.textContent) : fallback;
}

const state = {
  goal: new Goal(),
  exercises: {
    WEIGHT: readJson("weight-exercises", []),
    TIME: readJson("time-exercises", []),
  },
  units: document.body.dataset.units || "kg",
  goals: readJson("saved-goals", []),   // optional: saved goals sent by Django
  touched: new Set(),
  submitting: false,
  status: null,
};

const render = () => draw(state);

// ===== Actions (change state, then re-render) =====

function setGoalType(goalType) {
  state.goal.setGoalType(goalType);       // also clears the exercise
  state.touched.delete("exercise");
  state.status = null;
  render();
}

function updateField(field, value) {
  state.goal[field] = value;
  state.status = null;
  render();
}

function touch(field) {
  state.touched.add(field);
  render();
}

function resetForm() {
  state.goal = new Goal();
  state.touched.clear();
  render();
}

async function submitGoal() {
  if (state.submitting)
    return;

  if (!state.goal.isValid) {
    ["exercise", "target", "deadline"].forEach(f => state.touched.add(f));   // show every error
    render();
    return;
  }

  state.submitting = true;
  state.status = null;
  render();

  try {
    const response = await fetch("/goals/submit/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value,
      },
      body: JSON.stringify(state.goal),
    });

    const data = await response.json().catch(() => ({}));
    if (!response.ok)
      throw new Error(data.error || `Server responded ${response.status}`);

    if (data.goal)
      state.goals = [...state.goals, data.goal];      // show the new goal in the list
    state.goal = new Goal();
    state.touched.clear();
    state.status = { text: "Goal saved!", kind: "success" };
  } catch (err) {
    console.error(err);
    state.status = { text: `Could not save the goal: ${err.message}`, kind: "error" };
  } finally {
    state.submitting = false;
    render();
  }
}

// ===== Events (read the page, call an action) =====

function bindEvents() {
  const form = document.getElementById("goal-form");

  document.querySelectorAll('input[name="goal_type"]').forEach(radio =>
    radio.addEventListener("change", () => setGoalType(radio.value))
  );

  document.getElementById("goal-exercise").addEventListener("change", (e) => {
    updateField("exerciseId", e.target.value ? Number(e.target.value) : null);
    touch("exercise");
  });

  const target = document.getElementById("goal-target");
  target.addEventListener("input", (e) =>
    updateField("targetValue", e.target.value === "" ? null : Number(e.target.value))
  );
  target.addEventListener("blur", () => touch("target"));

  const deadline = document.getElementById("goal-deadline");
  deadline.addEventListener("input", (e) => updateField("deadline", e.target.value));
  deadline.addEventListener("blur", () => touch("deadline"));

  form.addEventListener("submit", (e) => {
    e.preventDefault();                   // stay on the page; send with fetch instead
    submitGoal();
  });

  form.addEventListener("reset", (e) => {
    e.preventDefault();                   // the model decides what "empty" looks like
    form.querySelectorAll("input:not([type=radio]):not([readonly])").forEach(i => (i.value = ""));
    resetForm();
  });
}

function init() {
  bindEvents();
  render();
}

init();