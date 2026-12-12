import { HealthConstraint } from "./models.js";
import { render as draw } from "./render.js";

// ===== State =====

function readJson(id, fallback) {
  const node = document.getElementById(id);
  return node ? JSON.parse(node.textContent) : fallback;
}

const { today, submitUrl, resolveUrl } = document.body.dataset;

const state = {
  constraint: new HealthConstraint(today),
  // [[Id, Name, MovementCategory, IsBodyWeight], ...] → objects
  catalogue: readJson("exercise-catalogue-data", []).map(([id, name, category, isBodyweight]) =>
    ({ id, name, category, isBodyweight })),
  selectedExerciseId: null,
  constraints: readJson("saved-constraints", []),
  touched: new Set(),
  submitting: false,
  resolvingId: null,
  status: null,
};

const render = () => draw(state);

function csrfToken() {
  return document.querySelector("[name=csrfmiddlewaretoken]").value;
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new Error(data.error || `Server responded ${response.status}`);
  return data;
}

// ===== Actions (change state, then re-render) =====

function setFlag(flag, checked) {
  state.constraint[flag] = checked;
  state.touched.add(flag === "isStructural" || flag === "isPsychological" ? "type" : "psych");
  state.status = null;
  render();
}

function updateField(field, value) {
  state.constraint[field] = value;
  state.status = null;
  render();
}

function touch(name) {
  state.touched.add(name);
  render();
}

function selectExercise(exerciseId) {
  state.selectedExerciseId = exerciseId;
  render();
}

function addExercise() {
  const exercise = state.catalogue.find(ex => ex.id === state.selectedExerciseId);
  if (!exercise)
    return;
  state.constraint.addRestriction(exercise);
  state.selectedExerciseId = null;
  render();
}

function removeExercise(exerciseId) {
  state.constraint.removeRestriction(exerciseId);
  render();
}

function setRestrictionLevel(exerciseId, level) {
  state.constraint.setRestrictionLevel(exerciseId, level);
  render();
}

function resetForm() {
  state.constraint = new HealthConstraint(today);
  state.selectedExerciseId = null;
  state.touched.clear();

  // Text and date inputs are only written here, so typing never loses the cursor
  document.getElementById("movement-limitation").value = "";
  document.getElementById("notes").value = "";
  document.getElementById("severity").value = "";
  document.getElementById("onset-date").value = today;
  document.getElementById("resolution-date").value = "";
  render();
}

async function submitConstraint() {
  if (state.submitting)
    return;

  if (!state.constraint.isValid) {
    ["type", "psych", "movement", "severity", "onset", "resolution", "notes"]
      .forEach(name => state.touched.add(name));       // show every error
    render();
    return;
  }

  state.submitting = true;
  state.status = null;
  render();

  try {
    const data = await postJson(submitUrl, state.constraint);
    if (data.constraint)
      state.constraints = [data.constraint, ...state.constraints];
    resetForm();
    state.status = { text: "Health constraint saved!", kind: "success" };
  } catch (err) {
    console.error(err);
    state.status = { text: `Could not save the constraint: ${err.message}`, kind: "error" };
  } finally {
    state.submitting = false;
    render();
  }
}

async function resolveConstraint(constraintId) {
  if (state.resolvingId !== null)
    return;
  if (!window.confirm("Mark this constraint as resolved? Exercises it hides will show up in your workouts again."))
    return;

  state.resolvingId = constraintId;
  render();

  try {
    const data = await postJson(resolveUrl.replace("/0/", `/${constraintId}/`));
    state.constraints = state.constraints.map(c =>
      c.id === constraintId ? { ...c, isActive: false, expectedResolutionDate: data.expectedResolutionDate } : c
    );
    state.status = null;
  } catch (err) {
    console.error(err);
    state.status = { text: `Could not resolve the constraint: ${err.message}`, kind: "error" };
  } finally {
    state.resolvingId = null;
    render();
  }
}

// ===== Events (read the page, call an action) =====

function bindEvents() {
  // Type and psychological-type pills
  document.querySelectorAll("[data-flag]").forEach(box =>
    box.addEventListener("change", () => setFlag(box.dataset.flag, box.checked))
  );

  // Text, select and date fields
  document.querySelectorAll("[data-field]").forEach(input => {
    input.addEventListener("input", () => {
      const field = input.dataset.field;
      const value = field === "severityLevel"
        ? (input.value === "" ? null : Number(input.value))
        : input.value;
      updateField(field, value);
    });
    input.addEventListener("blur", () => touch(input.dataset.touch));
  });

  // Catalogue
  document.getElementById("exercise-catalogue").addEventListener("change", (e) =>
    selectExercise(e.target.value ? Number(e.target.value) : null)
  );
  document.getElementById("add-exercise").addEventListener("click", addExercise);

  // Affected exercises: one listener for every row (event delegation)
  const list = document.getElementById("restriction-list");
  list.addEventListener("click", (e) => {
    const btn = e.target.closest('[data-action="remove"]');
    if (btn)
      removeExercise(Number(btn.dataset.exerciseId));
  });
  list.addEventListener("change", (e) => {
    if (e.target.dataset.action === "level")
      setRestrictionLevel(Number(e.target.dataset.exerciseId), Number(e.target.value));
  });

  // Saved constraints: Resolve buttons
  document.getElementById("constraint-list").addEventListener("click", (e) => {
    const btn = e.target.closest('[data-action="resolve"]');
    if (btn)
      resolveConstraint(Number(btn.dataset.constraintId));
  });

  // Save and clear
  document.getElementById("constraint-form").addEventListener("submit", (e) => {
    e.preventDefault();                   // stay on the page; send with fetch instead
    submitConstraint();
  });
  document.getElementById("clear-form").addEventListener("click", () => {
    resetForm();
    state.status = null;
    render();
  });
}

function init() {
  bindEvents();
  render();
}

init();