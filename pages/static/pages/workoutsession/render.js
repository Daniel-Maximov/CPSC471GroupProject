const UNITS = document.body.dataset.units || "kg";

const SET_BUTTON = {
  idle:   { text: "Start",  className: "button set-toggle" },
  active: { text: "Finish", className: "button set-toggle is-active" },
  done:   { text: "Done", className: "button set-toggle is-done" },
};

const WORKOUT_BUTTON = {
  idle:   { text: "Start workout", className: "button" },
  active: { text: "End workout",   className: "button set-toggle is-active" },
  done: { text: "Retry submit", className: "button set-toggle is-done" },
};

function renderStartButton(session) {
  const btn = document.getElementById("start-session");
  const look = WORKOUT_BUTTON[session.status];
  const noExercises = session.exercises.length === 0;
  const unfinished = session.status === "active" && !session.allSetsDone;

  btn.textContent = look.text;
  btn.className = look.className;
  btn.disabled = (session.status === "idle" && noExercises) || unfinished;
  btn.title = noExercises && session.status === "idle" ? "Add an exercise first"
            : unfinished ? "Complete all of your sets first"
            : "";
}

function el(tag, props = {}, ...children) {
  const { dataset, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  if (dataset)
      Object.assign(node.dataset, dataset);
  node.append(...children.filter(Boolean));
  return node;
}

function isFieldInvalid(fieldName, set) {
  return fieldName === "reps" ? !set.repsValid : !set.weightValid;
}

function numberField(label, fieldName, value, min, step, exercise, set) {
  const id = `set-${set.id}-${fieldName}`;
  return el("div", { className: "field" },
    el("label", { htmlFor: id, textContent: label }),
    el("input", {
      id, type: "number", min, step, value,
      ariaInvalid: String(isFieldInvalid(fieldName, set)),
      dataset: { exerciseId: exercise.id, setId: set.id, field: fieldName },
    }),
  );
}

function renderSet(exercise, set, index, sessionActive, runningId) {
  const btn = SET_BUTTON[set.status];
  const seconds = set.status === "done"
    ? Math.round((set.endedAt - set.startedAt) / 1000)
    : null;

  // Another set is running, and this one hasn't started yet
  const blocked = runningId !== null && runningId !== set.id && set.status === "idle";

  return el("fieldset", { className: "set-object", disabled: set.status === "done" },
    el("legend", { textContent: seconds !== null
      ? `Set ${index + 1} · ${seconds}s`
      : `Set ${index + 1}` }),
    el("div", { className: "set-fields" },
      numberField("Reps", "reps", set.reps, 1, 1, exercise, set),
      exercise.isWeight && numberField(`Weight (${UNITS})`, "weight", set.weight || "", 0, 0.5, exercise, set),
      el("div", { className: "field set-action" },
        el("button", {
          type: "button",
          className: btn.className,
          textContent: btn.text,
          disabled: !sessionActive || blocked || !set.isValid,
          title: !sessionActive ? "Start the workout first"
               : blocked        ? "Finish the current set first"
               : !set.isValid   ? "Reps must be at least 1 and weight above 0"
               : "",
          dataset: { exerciseId: exercise.id, setId: set.id },
        }),
      ),
    ),
  );
}

function renderExercise(exercise, sessionActive, runningId) {
  return el("article", { className: "exercise-object" },
    el("div", { className: "exercise-header" },
      el("div", {},
        el("h4", { textContent: exercise.name }),
        el("p", { className: "exercise-category",
                  textContent: exercise.isWeight ? "Weighted" : "Bodyweight" }),
        exercise.warning && el("p", { className: "exercise-warning",
                                      textContent: `⚠ ${exercise.warning}` }),
      ),
      el("button", {
        type: "button",
        className: "button button-secondary remove-exercise",
        textContent: "Remove",
        disabled: !exercise.canRemove,
        title: exercise.canRemove ? "" : "Exercises with started or completed sets can't be removed",
        dataset: { exerciseId: exercise.id },
      }),
    ),
    el("div", { className: "set-list" },
      ...exercise.sets.map((set, i) => renderSet(exercise, set, i, sessionActive, runningId))),
    el("div", { className: "set-buttons" },
      el("button", {
        type: "button",
        className: "button button-secondary add-set",
        textContent: "Add set",
        dataset: { exerciseId: exercise.id },
      }),
      el("button", {
        type: "button",
        className: "button button-secondary remove-set",
        textContent: "Remove set",
        disabled: !exercise.canRemoveSet,
        title: exercise.canRemoveSet ? "" : "Only an unstarted last set can be removed",
        dataset: { exerciseId: exercise.id },
      }),
    ),
  );
}

function fill(container, items, emptyText) {
  container.replaceChildren(
    ...(items.length ? items : [el("div", { className: "empty-state", textContent: emptyText })])
  );
}

export function render(currentSession) {
  renderStartButton(currentSession);
  const active = currentSession.status === "active";
  const runningId = currentSession.activeSet?.id ?? null;
  fill(document.querySelector(".exercise-entries"),
       currentSession.exercises.map(ex => renderExercise(ex, active, runningId)),
       "No exercises added yet.");
}