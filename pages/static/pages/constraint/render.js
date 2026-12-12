import { MAX_TEXT, RESTRICTION, RESTRICTION_LABELS } from "./models.js";

// ===== Helpers =====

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

const $ = (id) => document.getElementById(id);

// ===== Form (the inputs are static HTML; render only updates their state) =====

function renderFlags(c) {
  document.querySelectorAll("[data-flag]").forEach(box => (box.checked = c[box.dataset.flag]));
  $("psych-fields").hidden = !c.isPsychological;
  $("movement-fields").hidden = !c.isStructural;
}

function renderCounters(c) {
  $("movement-limitation-count").textContent = `${c.movementLimitation.length} / ${MAX_TEXT}`;
  $("notes-count").textContent = `${c.notes.length} / ${MAX_TEXT}`;
}

function renderFieldError(id, isValid, touched, message) {
  const showError = touched && !isValid;
  $(id).setAttribute("aria-invalid", String(showError));
  $(`${id}-error`).textContent = showError ? message : "";
}

function renderFieldErrors(c, touched) {
  renderFieldError("type-group", c.typeValid, touched.has("type"),
    "Pick structural, psychological, or both.");
  renderFieldError("psych-group", c.psychTypeValid, touched.has("psych"),
    "Pick intrapersonal, interpersonal, or both.");
  renderFieldError("movement-limitation", c.movementValid, touched.has("movement"),
    "Describe what movements you can't do.");
  renderFieldError("severity", c.severityValid, touched.has("severity"),
    "Choose a severity.");
  renderFieldError("onset-date", c.onsetValid, touched.has("onset"),
    "Pick an onset date that isn't in the future.");
  renderFieldError("resolution-date", c.resolutionValid, touched.has("resolution"),
    "Expected resolution can't be before the onset date.");
  renderFieldError("notes", c.notesValid, touched.has("notes"),
    `Notes can be at most ${MAX_TEXT} characters.`);
}

// ===== Affected exercises =====

function renderCatalogue(c, catalogue, selectedId) {
  const select = $("exercise-catalogue");
  const available = catalogue.filter(ex => !c.hasExercise(ex.id));   // can't add the same one twice

  const placeholder = el("option", {
    value: "",
    textContent: available.length ? "Choose an exercise" : "All exercises added",
    disabled: true,
  });
  select.replaceChildren(
    placeholder,
    ...available.map(ex => el("option", { value: String(ex.id), textContent: ex.name }))
  );
  select.value = selectedId !== null && !c.hasExercise(selectedId) ? String(selectedId) : "";
  $("add-exercise").disabled = select.value === "";
}

function renderLevelToggle(r) {
  const name = `level-${r.exerciseId}`;
  const option = (level, className) => [
    el("input", {
      type: "radio",
      id: `${name}-${level}`,
      name,
      value: String(level),
      checked: r.level === level,
      dataset: { action: "level", exerciseId: String(r.exerciseId) },
    }),
    el("label", { htmlFor: `${name}-${level}`, className, textContent: RESTRICTION_LABELS[level] }),
  ];
  return el("div", { className: "segmented", role: "radiogroup",
                     ariaLabel: `Restriction for ${r.exerciseName}` },
    ...option(RESTRICTION.MODIFY, "is-modify"),
    ...option(RESTRICTION.AVOID, "is-avoid"),
  );
}

function renderRestriction(r) {
  return el("article", { className: "restriction" },
    el("div", {},
      el("h3", { textContent: r.exerciseName }),
      el("p", { className: "meta",
                textContent: `${r.category} · ${r.isBodyweight ? "Unloaded" : "Loaded"}` }),
    ),
    renderLevelToggle(r),
    el("button", { type: "button", className: "button button-secondary button-small",
                   textContent: "Remove",
                   dataset: { action: "remove", exerciseId: String(r.exerciseId) } }),
  );
}

function renderRestrictions(c) {
  fill($("restriction-list"), c.restrictions.map(renderRestriction),
       "No exercises added. Leave this empty if the constraint doesn't affect specific exercises.");
}

// ===== Save button and status =====

function renderSaveButton(c, submitting) {
  const btn = $("save-constraint");
  btn.disabled = submitting || !c.isValid;
  btn.textContent = submitting ? "Saving…" : "Save constraint";
}

function renderStatus(status) {
  const box = $("status-message");
  box.textContent = status?.text ?? "";
  box.className = "status-message" + (status ? ` is-${status.kind}` : "");
}

// ===== Saved constraints =====

function typeTitle(c) {
  const parts = [];
  if (c.isStructural)
    parts.push("Structural");
  if (c.isPsychological) {
    const kinds = [c.isIntrapersonal && "intrapersonal", c.isInterpersonal && "interpersonal"].filter(Boolean);
    parts.push(kinds.length ? `Psychological (${kinds.join(", ")})` : "Psychological");
  }
  return parts.join(" + ");
}

function renderConstraintCard(c, resolvingId) {
  const chips = c.restrictions.map(r =>
    el("span", { className: `chip ${r.restrictionLevel === RESTRICTION.AVOID ? "chip-avoid" : "chip-modify"}` },
      `${r.exerciseName} · `,
      el("b", { textContent: r.restrictionLabel }),
    )
  );

  const resolution = c.expectedResolutionDate
    ? `${c.isActive ? "Expected resolution" : "Resolved"} ${c.expectedResolutionDate}`
    : "No expected resolution date";

  return el("article", { className: "constraint-card" + (c.isActive ? "" : " is-resolved") },
    el("div", { className: "card-top" },
      el("h3", { textContent: typeTitle(c) }),
      el("div", { className: "badges" },
        el("span", { className: `badge badge-sev-${c.severityLevel}`,
                     textContent: `${c.severityLevel} · ${c.severityLabel}` }),
        el("span", { className: `badge ${c.isActive ? "badge-active" : "badge-resolved"}`,
                     textContent: c.isActive ? "Active" : "Resolved" }),
      ),
    ),
    c.movementLimitation &&
      el("p", { className: "card-text" }, el("strong", { textContent: "Limitation: " }), c.movementLimitation),
    c.notes &&
      el("p", { className: "card-text" }, el("strong", { textContent: "Notes: " }), c.notes),
    el("p", { className: "card-meta", textContent: `Onset ${c.onsetDate} · ${resolution}` }),
    chips.length ? el("div", { className: "chips" }, ...chips) : null,
    c.isActive
      ? el("div", { className: "card-actions" },
          el("button", { type: "button", className: "button button-secondary button-small",
                         textContent: resolvingId === c.id ? "Resolving…" : "Mark as resolved",
                         disabled: resolvingId === c.id,
                         dataset: { action: "resolve", constraintId: String(c.id) } }))
      : null,
  );
}

function renderConstraintList(constraints, resolvingId) {
  const sorted = [...constraints].sort((a, b) =>
    (Number(b.isActive) - Number(a.isActive)) ||
    (a.severityLevel - b.severityLevel) ||
    b.onsetDate.localeCompare(a.onsetDate)
  );
  fill($("constraint-list"), sorted.map(c => renderConstraintCard(c, resolvingId)),
       "No health constraints recorded.");
}

// ===== Entry point =====

export function render(state) {
  renderFlags(state.constraint);
  renderCounters(state.constraint);
  renderFieldErrors(state.constraint, state.touched);
  renderCatalogue(state.constraint, state.catalogue, state.selectedExerciseId);
  renderRestrictions(state.constraint);
  renderSaveButton(state.constraint, state.submitting);
  renderStatus(state.status);
  renderConstraintList(state.constraints, state.resolvingId);
}