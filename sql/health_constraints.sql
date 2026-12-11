-- =====================================================================
-- AdaptLift (CPSC 471, Group 7): health constraints
--
-- Run once against the app's database:
--     mysql -u root -p pr_fitness_tracker < sql/health_constraints.sql
--
-- Needs MySQL 8.0.16 or later (CHECK constraints are enforced from 8.0.16;
-- recursive CTEs, used by the app's queries, from 8.0).
--
-- Key style matches the existing tables: surrogate Id columns,
-- MemberId -> MEMBER(Id), ExerciseId -> EXERCISE(Id).
-- If MEMBER.Id or EXERCISE.Id is not INT (check with SHOW CREATE TABLE MEMBER;),
-- change MemberId / ExerciseId below to the same type, or the foreign keys fail.
--
-- Safe to run twice: tables use IF NOT EXISTS and seed rows use INSERT IGNORE.
-- =====================================================================


-- ---------------------------------------------------------------------
-- Body regions (assumption 22: regions form a hierarchy)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS BODY_REGION (
    Id             INT AUTO_INCREMENT PRIMARY KEY,
    ParentRegionId INT NULL,                       -- NULL for top-level regions
    CONSTRAINT fk_region_parent
        FOREIGN KEY (ParentRegionId) REFERENCES BODY_REGION (Id)
        ON DELETE RESTRICT
);

-- Multivalued attribute (assumption 8): a region can have several names.
CREATE TABLE IF NOT EXISTS BODY_REGION_NAME (
    RegionId INT         NOT NULL,
    Name     VARCHAR(50) NOT NULL,
    PRIMARY KEY (RegionId, Name),
    UNIQUE KEY uq_region_name (Name),              -- one name means one region
    CONSTRAINT fk_region_name_region
        FOREIGN KEY (RegionId) REFERENCES BODY_REGION (Id)
        ON DELETE CASCADE
);

-- M:N exercise <-> region (assumption 9), primary or secondary target.
CREATE TABLE IF NOT EXISTS TARGETS (
    ExerciseId INT     NOT NULL,
    RegionId   INT     NOT NULL,
    IsPrimary  BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (ExerciseId, RegionId),
    CONSTRAINT fk_targets_exercise
        FOREIGN KEY (ExerciseId) REFERENCES EXERCISE (Id) ON DELETE CASCADE,
    CONSTRAINT fk_targets_region
        FOREIGN KEY (RegionId) REFERENCES BODY_REGION (Id) ON DELETE CASCADE
);


-- ---------------------------------------------------------------------
-- Health constraints (superclass)
-- Specialization: overlapping and total (assumption 19). A constraint is
-- structural, psychological, or both, and at least one. The app enforces
-- "at least one" when it inserts (report 2, note 4).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS HEALTH_CONSTRAINT (
    Id                     INT AUTO_INCREMENT PRIMARY KEY,
    MemberId               INT          NOT NULL,
    OnsetDate              DATE         NOT NULL,
    ExpectedResolutionDate DATE         NULL,
    SeverityLevel          TINYINT      NOT NULL,
    Notes                  VARCHAR(500) NULL,
    IsActive               BOOLEAN      NOT NULL DEFAULT TRUE,   -- FALSE once resolved; kept as history
    CONSTRAINT fk_constraint_member
        FOREIGN KEY (MemberId) REFERENCES MEMBER (Id) ON DELETE CASCADE,
    CONSTRAINT chk_constraint_severity
        CHECK (SeverityLevel BETWEEN 1 AND 5),
    CONSTRAINT chk_constraint_dates
        CHECK (ExpectedResolutionDate IS NULL OR ExpectedResolutionDate >= OnsetDate),
    INDEX idx_constraint_member_active (MemberId, IsActive)
);

-- Subclass: a physical limitation on one body region (assumption 21).
CREATE TABLE IF NOT EXISTS STRUCTURAL_CONSTRAINT (
    ConstraintId       INT          NOT NULL PRIMARY KEY,
    RegionId           INT          NOT NULL,
    MovementLimitation VARCHAR(255) NULL,
    CONSTRAINT fk_structural_constraint
        FOREIGN KEY (ConstraintId) REFERENCES HEALTH_CONSTRAINT (Id) ON DELETE CASCADE,
    CONSTRAINT fk_structural_region
        FOREIGN KEY (RegionId) REFERENCES BODY_REGION (Id) ON DELETE RESTRICT
);

-- Subclass: psychological constraint.
CREATE TABLE IF NOT EXISTS PSYCHOLOGICAL_CONSTRAINT (
    ConstraintId INT          NOT NULL PRIMARY KEY,
    Description  VARCHAR(500) NULL,
    CONSTRAINT fk_psychological_constraint
        FOREIGN KEY (ConstraintId) REFERENCES HEALTH_CONSTRAINT (Id) ON DELETE CASCADE
);

-- Multivalued attribute (assumption 20): intrapersonal, interpersonal, or both.
CREATE TABLE IF NOT EXISTS PSYCHOLOGICAL_TYPE (
    ConstraintId INT                                   NOT NULL,
    Type         ENUM ('INTRAPERSONAL', 'INTERPERSONAL') NOT NULL,
    PRIMARY KEY (ConstraintId, Type),
    CONSTRAINT fk_psych_type_constraint
        FOREIGN KEY (ConstraintId) REFERENCES PSYCHOLOGICAL_CONSTRAINT (ConstraintId)
        ON DELETE CASCADE
);

-- M:N constraint <-> exercise the member chose (assumption 23).
CREATE TABLE IF NOT EXISTS RESTRICTS (
    ConstraintId     INT                           NOT NULL,
    ExerciseId       INT                           NOT NULL,
    RestrictionLevel ENUM ('EXCLUDED', 'MODIFIED') NOT NULL,
    PRIMARY KEY (ConstraintId, ExerciseId),
    CONSTRAINT fk_restricts_constraint
        FOREIGN KEY (ConstraintId) REFERENCES HEALTH_CONSTRAINT (Id) ON DELETE CASCADE,
    CONSTRAINT fk_restricts_exercise
        FOREIGN KEY (ExerciseId) REFERENCES EXERCISE (Id) ON DELETE CASCADE
);


-- =====================================================================
-- Seed data
-- =====================================================================

-- Region hierarchy. Fixed Ids so the TARGETS rows below can refer to them.
INSERT IGNORE INTO BODY_REGION (Id, ParentRegionId) VALUES
    (1,  NULL),  -- Upper Body
    (2,  NULL),  -- Lower Body
    (3,  NULL),  -- Core
    (4,  1),     --   Shoulder
    (5,  1),     --   Chest
    (6,  1),     --   Back
    (7,  3),     --   Lower Back
    (8,  1),     --   Arm
    (9,  8),     --     Elbow
    (10, 8),     --     Wrist
    (11, 2),     --   Hip
    (12, 2),     --   Leg
    (13, 12),    --     Knee
    (14, 12);    --     Ankle

-- The app shows the alphabetically first name, so list the everyday name
-- first alphabetically (e.g. 'Knee' before 'Patella').
INSERT IGNORE INTO BODY_REGION_NAME (RegionId, Name) VALUES
    (1, 'Upper Body'),
    (2, 'Lower Body'),
    (3, 'Core'),       (3, 'Trunk'),
    (4, 'Shoulder'),   (4, 'Shoulders'),
    (5, 'Chest'),      (5, 'Pectorals'),
    (6, 'Back'),       (6, 'Upper Back'),
    (7, 'Lower Back'), (7, 'Lumbar Spine'),
    (8, 'Arm'),        (8, 'Arms'),
    (9, 'Elbow'),      (9, 'Elbows'),
    (10, 'Wrist'),     (10, 'Wrists'),
    (11, 'Hip'),       (11, 'Hips'),
    (12, 'Leg'),       (12, 'Legs'),
    (13, 'Knee'),      (13, 'Patella'),
    (14, 'Ankle'),     (14, 'Ankles');

-- Which regions common exercises target. Rows are matched to EXERCISE by name,
-- so names that aren't in your catalogue are skipped. Add rows for the rest of
-- your exercises the same way.
INSERT IGNORE INTO TARGETS (ExerciseId, RegionId, IsPrimary)
SELECT e.Id, t.RegionId, t.IsPrimary
FROM EXERCISE e
JOIN (
              SELECT 'Squat' AS ExerciseName, 13 AS RegionId, TRUE AS IsPrimary
    UNION ALL SELECT 'Squat',                    11, TRUE
    UNION ALL SELECT 'Squat',                     7, FALSE
    UNION ALL SELECT 'Back Squat',               13, TRUE
    UNION ALL SELECT 'Back Squat',               11, TRUE
    UNION ALL SELECT 'Back Squat',                7, FALSE
    UNION ALL SELECT 'Lunge',                    13, TRUE
    UNION ALL SELECT 'Lunge',                    11, FALSE
    UNION ALL SELECT 'Leg Press',                13, TRUE
    UNION ALL SELECT 'Deadlift',                  7, TRUE
    UNION ALL SELECT 'Deadlift',                 11, TRUE
    UNION ALL SELECT 'Deadlift',                 13, FALSE
    UNION ALL SELECT 'Bench Press',               5, TRUE
    UNION ALL SELECT 'Bench Press',               4, FALSE
    UNION ALL SELECT 'Bench Press',               9, FALSE
    UNION ALL SELECT 'Push-up',                   5, TRUE
    UNION ALL SELECT 'Push-up',                   4, FALSE
    UNION ALL SELECT 'Push-up',                  10, FALSE
    UNION ALL SELECT 'Overhead Press',            4, TRUE
    UNION ALL SELECT 'Overhead Press',            9, FALSE
    UNION ALL SELECT 'Overhead Press',            7, FALSE
    UNION ALL SELECT 'Standing Overhead Press',   4, TRUE
    UNION ALL SELECT 'Standing Overhead Press',   7, FALSE
    UNION ALL SELECT 'Standing Overhead Press',  13, FALSE
    UNION ALL SELECT 'Seated Dumbbell Press',     4, TRUE
    UNION ALL SELECT 'Seated Dumbbell Press',     9, FALSE
    UNION ALL SELECT 'Pull-up',                   6, TRUE
    UNION ALL SELECT 'Pull-up',                   9, FALSE
    UNION ALL SELECT 'Barbell Row',               6, TRUE
    UNION ALL SELECT 'Barbell Row',               7, FALSE
    UNION ALL SELECT 'Bicep Curl',                8, TRUE
    UNION ALL SELECT 'Bicep Curl',                9, FALSE
    UNION ALL SELECT 'Plank',                     3, TRUE
    UNION ALL SELECT 'Plank',                     4, FALSE
    UNION ALL SELECT 'Running',                  13, TRUE
    UNION ALL SELECT 'Running',                  14, TRUE
) AS t ON t.ExerciseName = e.Name;
