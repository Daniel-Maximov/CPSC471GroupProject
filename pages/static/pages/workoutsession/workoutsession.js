import { WorkoutSession } from "./models.js";
import { render as draw } from "./render.js";

let currentSession = new WorkoutSession();

const render = () => draw(currentSession);

// Actions (change data, then re-render)

function addExerciseToSession(info) {
  currentSession.addExercise(info);
  render();
}

function removeExerciseFromSession(exerciseId) {
  currentSession.removeExercise(exerciseId);
  render();
}

function addSetToExercise(exerciseId) {
  currentSession.findExercise(exerciseId)?.addSet();
  render();
}

function updateSetField(exerciseId, setId, field, value) {
  const set = currentSession.findExercise(exerciseId)?.findSet(setId);
  if (set)
    set[field] = Number(value);
}

function advanceSet(exerciseId, setId) {
  const s = currentSession.findExercise(exerciseId)?.findSet(setId);
  console.log("advanceSet", { reps: s?.reps, weight: s?.weight,
                              repsValid: s?.repsValid, weightValid: s?.weightValid,
                              isValid: s?.isValid });


  if (currentSession.status !== "active")
    return;

  const set = currentSession.findExercise(exerciseId)?.findSet(setId);
  if (!set || !set.isValid)
    return;

  if (set.status === "idle") {
    if (currentSession.activeSet)
      return;                      // another set is still running
    set.start();
  } else if (set.status === "active") {
    set.end();
  }
  render();
}

function removeSetFromExercise(exerciseId) {
  currentSession.findExercise(exerciseId)?.removeLastSet();
  render();
}

function toggleWorkout() {
  if (currentSession.status === "idle") {
    if (currentSession.exercises.length === 0)
      return;
    currentSession.start();
  } else if (currentSession.status === "active") {
    if (!currentSession.allSetsDone)
      return alert("Complete all of your sets before ending the workout.");
    currentSession.end();
    submitSession();
  } else if (currentSession.status === "done"){
    submitSession();
  }
  render();
}

function bindEvents() {
  // Add the selected exercise from the dropdown
  document.querySelector(".add-exercise").addEventListener("click", () => {
    const select = document.getElementById("exercise-catalogue");
    const option = select.selectedOptions[0];
    if (!option || !option.value)
      return;

    addExerciseToSession({
      exerciseId: option.value,
      name: option.textContent.trim(),
      isWeight: option.dataset.bodyweight === "Weighted",
      warning: option.dataset.warning ?? null,     // e.g. "Modify · 2 Moderate · Structural"
    });
    select.selectedIndex = 0;
  });

  // Start / end the workout
  document.getElementById("start-session").addEventListener("click", toggleWorkout);

  // Exercise cards are created by render(), so listen on their container
  const entriesEl = document.querySelector(".exercise-entries");

  // Buttons inside the cards: "Add set" and each set's Start / Finish
  entriesEl.addEventListener("click", (e) => {
    const addBtn = e.target.closest(".add-set");
    if (addBtn)
      addSetToExercise(addBtn.dataset.exerciseId);

    const toggle = e.target.closest(".set-toggle");
    if (toggle)
      advanceSet(toggle.dataset.exerciseId, toggle.dataset.setId);

    const removeBtn = e.target.closest(".remove-set");
    if (removeBtn)
      removeSetFromExercise(removeBtn.dataset.exerciseId);

    const removeExBtn = e.target.closest(".remove-exercise");
    if (removeExBtn)
      removeExerciseFromSession(removeExBtn.dataset.exerciseId);
  });

  entriesEl.addEventListener("input", (e) => {
    const { exerciseId, setId, field } = e.target.dataset;
    if (!setId)
      return;
    updateSetField(exerciseId, setId, field, e.target.value);

    // Update this field and its set's button straight away, without a full re-render
    const set = currentSession.findExercise(exerciseId)?.findSet(setId);
    if (!set)
      return;
    e.target.setAttribute("aria-invalid", String(field === "reps" ? !set.repsValid : !set.weightValid));
    const btn = e.target.closest(".set-object")?.querySelector(".set-toggle");
    if (btn && !set.isValid)
      btn.disabled = true;
  });

  entriesEl.addEventListener("change", (e) => {
    if (!e.target.dataset.setId)
      return;

    setTimeout(() => {
      const focusedId = document.activeElement?.id;
      render();
      if (focusedId)
        document.getElementById(focusedId)?.focus();
    }, 0);
  });
}

let submitting = false;

async function submitSession() {
  if (submitting)
    return;
  submitting = true;

  currentSession.notes = document.getElementById("session-notes").value.trim();

  try {
    const response = await fetch("/workout-session/submit/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value,
      },
      body: JSON.stringify(currentSession),
    });

    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.error || `Server responded ${response.status}`);
    }

    alert("Workout saved!");
    resetPage();
  } catch (err) {
    console.error(err);
    alert(`Could not save the workout: ${err.message}`);
  } finally {
    submitting = false;
  }
}

function resetPage() {
  currentSession = new WorkoutSession();
  document.getElementById("session-notes").value = "";
  document.getElementById("exercise-catalogue").selectedIndex = 0;
  render();
}

function init(){
  bindEvents();
  render();
}

init();   // initial paint
