const toIso = ms => (ms === null ? null : new Date(ms).toISOString());

class Timed {
  constructor() {
    this.startedAt = null;
    this.endedAt = null;
  }
  start() {
    if (this.startedAt === null)
      this.startedAt = Date.now();
  }
  end() {
    if (this.startedAt !== null && this.endedAt === null)
      this.endedAt = Date.now();
  }
  get status() {
    if (this.endedAt !== null)
      return "done";
    if (this.startedAt !== null)
      return "active";
    return "idle";
  }
}

export class WorkoutSet extends Timed {
  constructor(isWeight) {
    super();                       // sets up startedAt / endedAt
    this.id = crypto.randomUUID();
    this.reps = 10;
    this.weight = isWeight ? 0 : null;
  }

  toJSON() {
    return {
      reps: this.reps,
      weight: this.weight,
      startedAt: toIso(this.startedAt),
      endedAt: toIso(this.endedAt),
    };
  }

  get repsValid() {
    return Number.isInteger(this.reps) && this.reps >= 1;
  }

  get weightValid() {
    return this.weight === null ||                       // bodyweight exercise
           (Number.isFinite(this.weight) && this.weight > 0 && this.weight < 1000);
  }

  get isValid() {
    return this.repsValid && this.weightValid;
  }
}

export class WorkoutSession extends Timed {
  constructor() {
    super();
    this.notes = "";
    this.exercises = [];
  }

  addExercise(info) {
    this.exercises.push(new SessionExercise(info));
  }
  findExercise(id) {
    return this.exercises.find(e => e.id === id);
  }
  allSets() {
    return this.exercises.flatMap(ex => ex.sets);
  }

  get activeSet() {
    return this.allSets().find(s => s.status === "active") ?? null;
  }

  get allSetsDone() {
    const sets = this.allSets();
    return sets.length > 0 && sets.every(s => s.status === "done");
  }

  removeExercise(id) {
    const exercise = this.findExercise(id);
    if (!exercise || !exercise.canRemove)
      return false;
    this.exercises = this.exercises.filter(e => e.id !== id);
    return true;
  }

  toJSON() {
    return {
      notes: this.notes,
      startedAt: toIso(this.startedAt),
      endedAt: toIso(this.endedAt),
      exercises: this.exercises,   // each SessionExercise's toJSON runs
    };
  }
}

export class SessionExercise {
  constructor({ exerciseId, name, isWeight, warning = null }) {
    this.id = crypto.randomUUID();      // this entry in the session
    this.exerciseId = exerciseId;       // database id, for saving
    this.name = name;
    this.isWeight = isWeight;
    this.warning = warning;             // health constraint label, display only
    this.sets = [];

    this.addSet();                      // start with one set
  }
  addSet() {
    this.sets.push(new WorkoutSet(this.isWeight));
  }
  findSet(setId) {
    return this.sets.find(s => s.id === setId);
  }

  get canRemoveSet() {
    const last = this.sets.at(-1);
    return this.sets.length > 1 && last.status === "idle";
  }

  get canRemove() {
    return this.sets.every(s => s.status === "idle");
  }

  removeLastSet() {
    if (!this.canRemoveSet)
      return false;
    this.sets.pop();
    return true;
  }

  toJSON() {
    return {
      exerciseId: Number(this.exerciseId),
      sets: this.sets,          // stringify calls each WorkoutSet's toJSON automatically
    };
  }
}