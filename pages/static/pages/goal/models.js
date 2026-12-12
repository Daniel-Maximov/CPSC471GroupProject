const GOAL_TYPES = ["WEIGHT", "TIME"];
const MAX_TARGET = 10000;          // DECIMAL(7,3) → below 10000

function todayIso() {
  // Local date as YYYY-MM-DD (the user's day, not UTC)
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export class Goal {
  constructor() {
    this.exerciseId = null;
    this.goalType = "WEIGHT";
    this.targetValue = null;        // number, in the member's units (weight) or seconds (time)
    this.dateCreated = todayIso();  // set when the goal is created
    this.deadline = "";             // "YYYY-MM-DD"
  }

  // --- Validation (mirrors the server-side checks) ---

  get exerciseValid() {
    return Number.isInteger(this.exerciseId) && this.exerciseId > 0;
  }

  get goalTypeValid() {
    return GOAL_TYPES.includes(this.goalType);
  }

  get targetValid() {
    return Number.isFinite(this.targetValue) &&
           this.targetValue > 0 && this.targetValue < MAX_TARGET;
  }

  get deadlineValid() {
    // ISO date strings compare correctly as text
    return /^\d{4}-\d{2}-\d{2}$/.test(this.deadline) && this.deadline >= this.dateCreated;
  }

  get isValid() {
    return this.exerciseValid && this.goalTypeValid && this.targetValid && this.deadlineValid;
  }

  // --- Changing the goal type clears the exercise (the lists differ) ---

  setGoalType(goalType) {
    if (this.goalType !== goalType) {
      this.goalType = goalType;
      this.exerciseId = null;
    }
  }

  // --- What gets sent to Django ---

  toJSON() {
    return {
      exerciseId: this.exerciseId,
      goalType: this.goalType,
      targetValue: this.targetValue,
      deadline: this.deadline,
    };
  }
}