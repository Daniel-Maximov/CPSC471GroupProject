const GOAL_TYPE_INFO = {
  WEIGHT: { hint: "Weight goals are measured as your best one-rep max.", empty: "No weighted exercises available" },
  TIME:   { hint: "Time goals are measured as your longest set, in seconds.", empty: "No bodyweight exercises available" },
};

function el(tag, props = {}, ...children) {
  const { dataset, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  if (dataset)
    Object.assign(node.dataset, dataset);
  node.append(...children.filter(Boolean));
  return node;
}

function fill(container, items, emptyText) {
  container.replaceChildren(
    ...(items.length ? items : [el("div", { className: "empty-state", textContent: emptyText })])
  );
}

function unitFor(goalType, units) {
  return goalType === "TIME" ? "s" : units;
}

function renderGoalType(goal, units) {
  document.getElementById("goal-target-unit").textContent = unitFor(goal.goalType, units);
  document.getElementById("goal-type-hint").textContent = GOAL_TYPE_INFO[goal.goalType].hint;
  document.querySelector(`input[name="goal_type"][value="${goal.goalType}"]`).checked = true;
}

function renderExerciseOptions(goal, exercises) {
  const select = document.getElementById("goal-exercise");
  const list = exercises[goal.goalType];

  const placeholder = el("option", { value: "", textContent: "Choose an exercise", disabled: true });
  const options = list.length
    ? list.map(([id, name]) => el("option", { value: String(id), textContent: name }))
    : [el("option", { value: "", textContent: GOAL_TYPE_INFO[goal.goalType].empty, disabled: true })];

  select.replaceChildren(placeholder, ...options);
  select.value = goal.exerciseId === null ? "" : String(goal.exerciseId);
}

function renderFieldError(inputId, isValid, touched, message) {
  const input = document.getElementById(inputId);
  const error = document.getElementById(`${inputId}-error`);
  const showError = touched && !isValid;
  input.setAttribute("aria-invalid", String(showError));
  error.textContent = showError ? message : "";
}

function renderFieldErrors(goal, touched, units) {
  renderFieldError("goal-exercise", goal.exerciseValid, touched.has("exercise"),
    "Choose an exercise.");
  renderFieldError("goal-target", goal.targetValid, touched.has("target"),
    `Enter a target above 0 (${unitFor(goal.goalType, units)}).`);
  renderFieldError("goal-deadline", goal.deadlineValid, touched.has("deadline"),
    "Pick a deadline today or later.");
}

function renderSaveButton(goal, submitting) {
  const btn = document.getElementById("goal-submit");
  btn.disabled = submitting || !goal.isValid;
  btn.textContent = submitting ? "Saving…" : "Save goal";
}

function renderStatus(status) {
  const box = document.getElementById("goal-status-message");
  box.textContent = status?.text ?? "";
  box.className = "status-message" + (status ? ` is-${status.kind}` : "");
}

function formatTarget(goal, units) {
  return goal.goalType === "TIME" ? `${goal.targetValue} s` : `${goal.targetValue} ${units}`;
}

function renderGoalCard(goal, units) {
  return el("article", { className: "goal-card" + (goal.isActive ? "" : " is-inactive") },
    el("div", {},
      el("h3", { textContent: `${goal.exerciseName}: ${formatTarget(goal, units)}` }),
      el("p", { className: "goal-meta",
                textContent: `Created ${goal.dateCreated} · Deadline ${goal.deadline}` }),
    ),
    el("div", {},
      el("span", { className: `badge badge-${goal.goalType === "TIME" ? "time" : "weight"}`,
                   textContent: goal.goalType === "TIME" ? "Time" : "Weight" }),
      " ",
      el("span", { className: `badge badge-${goal.isActive ? "active" : "inactive"}`,
                   textContent: goal.isActive ? "Active" : "Inactive" }),
    ),
  );
}

function renderGoalList(goals, units) {
  // Active goals first, then by nearest deadline
  const sorted = [...goals].sort((a, b) =>
    (b.isActive - a.isActive) || a.deadline.localeCompare(b.deadline)
  );
  fill(document.getElementById("goal-list"),
       sorted.map(g => renderGoalCard(g, units)),
       "No goals yet. Create your first one above.");
}


export function render(state) {
  renderGoalType(state.goal, state.units);
  renderExerciseOptions(state.goal, state.exercises);
  renderFieldErrors(state.goal, state.touched, state.units);
  renderSaveButton(state.goal, state.submitting);
  renderStatus(state.status);
  renderGoalList(state.goals, state.units);
}