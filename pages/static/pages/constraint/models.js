export const MAX_TEXT = 255;                 // MovementLimitation and Notes are VARCHAR(255)

export const RESTRICTION = { MODIFY: 1, AVOID: 2 };   // RESTRICTS.RestrictionLevel
export const RESTRICTION_LABELS = { 1: "Modify", 2: "Avoid" };
export const SEVERITY_LABELS = { 1: "Severe", 2: "Moderate", 3: "Mild", 4: "Minimal" };   // 1 = most severe

// One exercise the constraint affects
export class Restriction {
  constructor(exercise, level = RESTRICTION.AVOID) {
    this.exerciseId = exercise.id;
    this.exerciseName = exercise.name;
    this.category = exercise.category;
    this.isBodyweight = exercise.isBodyweight;
    this.level = level;
  }

  toJSON() {
    return { exerciseId: this.exerciseId, restrictionLevel: this.level };
  }
}

// The constraint being written in the form
export class HealthConstraint {
  constructor(today) {
    this.today = today;                       // "YYYY-MM-DD"
    this.isStructural = false;
    this.isPsychological = false;
    this.isIntrapersonal = false;
    this.isInterpersonal = false;
    this.movementLimitation = "";
    this.severityLevel = null;
    this.onsetDate = today;
    this.expectedResolutionDate = "";
    this.notes = "";
    this.restrictions = [];
  }

  // ----- Validation (mirrors validate_constraint_json on the server) -----

  get typeValid() {
    return this.isStructural || this.isPsychological;
  }

  get psychTypeValid() {
    return !this.isPsychological || this.isIntrapersonal || this.isInterpersonal;
  }

  get movementValid() {
    const text = this.movementLimitation.trim();
    return (!this.isStructural || text.length > 0) && text.length <= MAX_TEXT;
  }

  get severityValid() {
    return [1, 2, 3, 4].includes(this.severityLevel);
  }

  get onsetValid() {
    return this.onsetDate !== "" && this.onsetDate <= this.today;     // ISO dates compare as strings
  }

  get resolutionValid() {
    return this.expectedResolutionDate === "" ||
           (this.onsetValid && this.expectedResolutionDate >= this.onsetDate);
  }

  get notesValid() {
    return this.notes.trim().length <= MAX_TEXT;
  }

  get isValid() {
    return this.typeValid && this.psychTypeValid && this.movementValid && this.severityValid &&
           this.onsetValid && this.resolutionValid && this.notesValid;
  }

  // ----- Affected exercises -----

  hasExercise(exerciseId) {
    return this.restrictions.some(r => r.exerciseId === exerciseId);
  }

  addRestriction(exercise) {
    if (!this.hasExercise(exercise.id))
      this.restrictions = [...this.restrictions, new Restriction(exercise)];
  }

  removeRestriction(exerciseId) {
    this.restrictions = this.restrictions.filter(r => r.exerciseId !== exerciseId);
  }

  setRestrictionLevel(exerciseId, level) {
    const restriction = this.restrictions.find(r => r.exerciseId === exerciseId);
    if (restriction)
      restriction.level = level;
  }

  // ----- What gets sent to Django -----

  toJSON() {
    return {
      isStructural: this.isStructural,
      isPsychological: this.isPsychological,
      isIntrapersonal: this.isPsychological ? this.isIntrapersonal : null,
      isInterpersonal: this.isPsychological ? this.isInterpersonal : null,
      movementLimitation: this.isStructural ? this.movementLimitation.trim() : null,
      severityLevel: this.severityLevel,
      onsetDate: this.onsetDate,
      expectedResolutionDate: this.expectedResolutionDate || null,
      notes: this.notes.trim() || null,
      restrictions: this.restrictions,          // each Restriction has its own toJSON()
    };
  }
}