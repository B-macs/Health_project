"""
training_constants.py — Deterministic training reference data.

Moved from pages/1_Training_Entry.py — these are data, not display logic.
Import from here in any page or module that needs exercise lists or enums.
"""

# Exercise catalogue grouped by movement type
EXERCISES: dict[str, list[str]] = {
    "Rehab": [
        "Cat-Cow",
        "Bird-Dog",
        "Dead Bug",
        "McGill Curl-Up",
        "McGill Side Bridge",
        "Glute Bridge",
        "Single-Leg Glute Bridge",
        "Hip Flexor Stretch",
        "Piriformis Stretch (Figure 4)",
        "Child's Pose",
        "Knee-to-Chest",
        "Pallof Press",
        "Clamshell",
        "Lateral Band Walk",
        "Standing Hip Flexor Hold (Isometric)",
        "Wall Sit",
        "Prone Hip Extension",
    ],
    "Weight": [
        "Romanian Deadlift",
        "Hip Hinge",
        "Goblet Squat",
        "Bulgarian Split Squat",
        "Step-Up",
        "Good Morning",
        "Face Pull",
        "Reverse Hyper",
    ],
    "Conditioning": [
        "Walking",
        "Swimming",
        "Stationary Cycling",
        "Rowing (Light)",
    ],
    "Stretch": [
        "Hip Flexor Stretch",
        "Hamstring Stretch",
        "Piriformis Stretch",
        "Thoracic Rotation",
        "Child's Pose",
        "Doorway Pec Stretch",
    ],
}

# Flat list for selectboxes
ALL_EXERCISES: list[str] = [ex for exs in EXERCISES.values() for ex in exs]

MOVEMENT_TYPES: list[str] = list(EXERCISES.keys())

# Movement velocity — proxy for execution quality; fed into trend analysis
VELOCITY_OPTIONS: list[str] = [
    "Smooth/Controlled",
    "Explosive",
    "Sluggish",
    "Compensated",
]

# Anatomical location picker — injury-specific (L-spine → hip kinetic chain from MRI)
ANATOMICAL_LOCATIONS: list[str] = [
    "Lumbar — L3/L4 (Left)",
    "Lumbar — L4/L5 (Left)",
    "Lumbar — L5/S1 (Right — Primary)",
    "Lumbar — L5/S1 (Left)",
    "Central Lower Back",
    "Sacroiliac Joint — Right",
    "Sacroiliac Joint — Left",
    "Hip Flexor / Psoas — Right",
    "Hip Flexor / Psoas — Left",
    "Glute — Right",
    "Glute — Left",
    "Glute Medius — Right",
    "Glute Medius — Left",
    "Piriformis — Right",
    "Piriformis — Left",
    "Hamstring — Right",
    "Hamstring — Left",
    "Calf — Right",
    "Calf — Left",
    "Thoracic / Mid Back",
    "Upper Back — General",
    "Upper Back — Rhomboids",
    "Upper Back — Trapezius",
    "Other",
]

# Sensation tags for daily readiness
SENSATION_TAGS: list[str] = [
    "Normal",
    "Tight",
    "Stiff",
    "Dull Ache",
    "Sharp",
    "Neural",
    "Mild Tiredness",
    "Very Tight",
    "Slightly Tired",
]

# ─────────────────────────────────────────────────────────────────────────────
#  Exercise → body region — feeds services/strength.py (which region an
#  estimated 1RM belongs to) and services/tonnage.py (which sector a week's
#  kilograms are credited to). ONE primary region per exercise: that is what
#  makes upper + core + lower == overall an identity in tonnage rather than an
#  approximation, so a compound lift's whole tonnage goes to its primary sector
#  and is never split. Every exercise name that appears in training_plan.py's
#  PLAN is listed once below.
#  training_plan.py is a self-contained exercise universe (doesn't reference
#  EXERCISES above), so this map is scoped to its names, not EXERCISES'.
#
#  Maintenance: Stage 2 (training_plan.PLAN_STAGE2) is now built and its new
#  exercise names are included below. Any *future* block's new exercise names
#  need an entry here too, or services.strength and services.tonnage will
#  silently skip them (an exercise absent from this map counts toward no region
#  at all, rather than raising). services.tonnage.weekly_tonnage returns the
#  names it could not map as its second value, which is the cheapest way to
#  notice; "Week 1 Self-Assessment" is the only expected member of that set.
#
#  "Week 1 Self-Assessment" is deliberately absent — it's a subjective
#  checkpoint (pain/tightness self-rating), not a physical exercise with a
#  muscle target, so it shouldn't count toward any region.
# ─────────────────────────────────────────────────────────────────────────────

#: The 12-week block's flexibility retest, one entry per test of the battery
#: (WP-33, 2026-10-26: "Always split a retest into its individual items"), as
#: goal_block.FLEXIBILITY_TEST_NAMES names them; tests/test_measurement_entries.py
#: keeps the two equal. Written out here because this file imports nothing.
FLEXIBILITY_TEST_NAMES: tuple[str, ...] = (
    "Flexibility Test: Knees fully bent (Test)",
    "Flexibility Test: Knees fully straight (Test)",
    "Flexibility Test: Tilt — under your own power (Test)",
    "Flexibility Test: Tilt — with help (Test)",
    "Flexibility Test: Active — leg raise to the side (Test)",
    "Flexibility Test: Isometric — split, hands off (Test)",
    "Flexibility Test: Passive — split, supported (Test)",
)


_UPPER_BODY_EXERCISES: tuple[str, ...] = (
    "Scapular Wall Slide",
    "Prone Y-Raise (Scapular)",
    "Prone Y-Raise Hold (Timed Test)",
    "Thoracic Extension (Rolled Towel)",
    "Thread-the-Needle (Thoracic Rotation)",
    # Stage 2A additions
    "Incline DB Press",
    "Face Pull (Cable)",
    "Lat Pulldown",
    "Single-Arm DB Row",
    # Stage 2B additions. The four band pulls/presses are the twelve travel
    # days' whole upper-body universe; the isometric is the scapular work
    # dosed as four 3-second efforts rather than one long hold.
    "Band Chest Press",
    "Band Lat Pulldown",
    "Band Single-Arm Row",
    "Band Face Pull",
    "Scapular Retraction Isometric",
    # The accessory session (services/accessory.py). Hangs are upper body by
    # sector even though the whole body is on the bar — the grip, the lats and
    # the shoulder girdle are what is working, and the legs are cargo. The two
    # releases are the right shoulder's own protocol.
    "Dead Hang (Feet Supported)",
    "Active Hang",
    "Passive Dead Hang",
    "Pec & Scar Release (Right)",
    "Anterior Shoulder Reciprocation (Right)",
    # The 12-week block (goal_block.py, phase 5, 2026-10-16): the machine and
    # cable picks for the upper body, and the neck's working stretch, done at
    # home on the core days.
    "Single-Arm Cable Y Raise",
    "Machine Chest Press",
    "Machine Shoulder Press",
    "Reverse Cable Crossover",
    # A loaded carry (WP-47): grip and upper back hold the weight.
    "Farmer Walk (DB)",
    "Cable Lateral Raise",
    "Neck Working Stretch (Right)",
    # The daily tendon session (WP-40, 2026-10-28). Active Hang is above.
    "Half Push-Up Hold",
)

_CORE_EXERCISES: tuple[str, ...] = (
    # Finding-test measurements (2026-08-17): unloaded diagnostic counts.
    "Seated Fold Release Count (Test)",
    "Seated Forward Fold Exposure (Trial)",
    "Seated Forward Fold Exposure — Loaded (Trial)",
    "Wide-Stance Rotation Count (Test)",
    "Reassessment Wrap-Up (Notes)",
    "Race Debrief (Notes)",
    "Bunkie — Anterior Power Line (Timed)",
    # Stage 2B addition
    "Band Pallof Press",
    "Supine Knee-to-Chest",
    "Supine Knee-to-Chest (Bilateral)",
    "Cat-Cow",
    "Cat-Cow (Slow Flow)",
    "Prone Decompression Breathing",
    "Supine Knees-to-Chest (Bilateral Rock)",
    "McGill Modified Curl-Up",
    "Bird-Dog",
    "Bird-Dog (Extended Hold)",
    "Bird-Dog with Full Reach",
    "Side Bridge (Modified — Bent Knee)",
    "Dead Bug",
    "Dead Bug (Progression — 3s Hold)",
    "Diaphragmatic Breathing",
    "Supine Full-Body Stretch",
    "McGill Curl-Up (Progressed)",
    "Full Side Bridge",
    "Pallof Press Hold (Doorframe)",
    "Side Bridge with Hip Dip",
    "Forearm Plank",
    # Block B posture item, 2026-10-05: the heel press is a hamstring effort,
    # but the job is the ribs coming down on the breath out — core.
    "90/90 Hip Lift",
    "McGill Big 3 — Quality Screen",
    "Child's Pose",
    # Stage 2A additions
    "Pallof Press (Cable)",
    # The 12-week block: the four abs picks; the back extension, whose hips
    # move but whose job is the back muscles that hold the spine; and the rib
    # and pelvis test.
    "Lat-Pulldown Cable Crunch (Facing Away)",
    "Reverse Crunch (Ab Mat)",
    "High-to-Low Cable Woodchop",
    "Side Plank with Hip Raises",
    "45° Back Extension",
    "Rib and Pelvis Test (Test)",
)

_LOWER_BODY_EXERCISES: tuple[str, ...] = (
    "Upper Glute / TFL Self-Release",
    "Upper Glute Grip Grade (Test)",
    # Front-of-hip STRENGTH, added 2026-08-24. Lower body rather than core
    # even though all three carry a real anti-arch demand: the tissue being
    # trained is the hip flexor group, and the argmax test binds this to the
    # shares triple below.
    "Half-Kneeling Knee-Hover Isometric",
    "End-Range Psoas Isometric",
    "Standing Psoas March",
    "Straddle lift-offs from a flat back",
    # Block B posture item, 2026-10-05: single-leg stance, the standing hip's
    # rotators turning the pelvis.
    "Hip Airplane",
    # Cluster A pattern-D stack, broken out of the single session 2026-08-18
    "Tailor's pose, unloaded",
    'Frog rocks',
    'Butterfly PIR',
    '90/90 hip rotations with lift-offs',
    'Triangle side split, external-rotation cue',
    # The front split stack (2026-11-11, front_split_mechanics.LIBRARY): the
    # hamstrings and hip flexors at length, so lower body.
    "Straight-leg raise lifts",
    "Straight-leg lowers from the top",
    "Half split contract-relax",
    "Kneeling hip flexor stretch, pelvis tucked",
    "Kneeling front-of-thigh stretch, heel to hand",
    "Back-knee hover hold",
    "Front split slides, hips square",
    "Front split on blocks, hips square",
    "Front split heel-press holds",
    # The rest of the side split & pancake stacks (2026-12-02): the evening
    # trains the goal he picks, at the newest pattern of its test, so every
    # pattern's stack is mapped (cluster_a_mechanics.LIBRARY). Lower body: the
    # tissue worked is the adductors, the hamstrings and the hip muscles.
    "Elevated flat-back straddle hinge",
    "Isometric side split, hands off",
    "Supine wall straddle, unloaded",
    "Seated pelvic rock, mid-range",
    "Flat-back hip hinge, legs together",
    "Flat-back straddle hinge holding a light weight at the chest",
    "Pancake, own power, arms crossed",
    "Adductor squeezes at width",
    "Copenhagen plank",
    "Standing side leg raises",
    "Banded end-range abduction",
    "Side leg raises with eccentric overload",
    "Bunkie — Posterior Power Line (Timed)",
    "Bunkie — Posterior Stabilizing Line (Timed)",
    "Bunkie — Lateral Stabilizing Line (Timed)",
    "Bunkie — Medial Stabilizing Line (Timed)",
    # Block B's adductor ladder, 2026-10-13 (training_plan.ADDUCTOR_LADDER).
    # Lower body: the tissue trained is the adductor group, which also makes
    # the day it runs a leg-loading day — the reason it is a Tuesday item.
    "Adductor Squeeze (Ball)",
    "Adductor Lift (Side-Lying)",
    "Copenhagen Plank (Short Lever)",
    "Copenhagen Plank (Long Lever)",
    "Right Posterior Hip Capsule Stretch",
    "Piriformis Contract-Relax (PNF)",
    "Ischial Tuberosity Hamstring Release",
    "Right Hip Tendon Path Drill (Coxa Saltans)",
    "Right Posterior Hip Capsule Stretch (Revised Cue)",
    # Supersedes (Revised Cue) in Stage 2B from 2026-08-17 — same structure,
    # same sector, quadruped instead of supine. Both stay mapped: the older
    # names are still on 15 logged sessions.
    "Right Posterior Hip Capsule Stretch (Quadruped)",
    "Standing Hip Flexor Release",
    "90/90 Hip Flexor Hold",
    "Side-Lying Hip Abduction",
    "Supine Hip Flexion (Marching)",
    "Supine Glute Bridge (Bilateral)",
    "Clamshell",
    "Prone Hip Extension (Single Leg)",
    "Standing Hip Hinge (Wall Glute Touch)",
    "Wall Sit (Isometric Quad)",
    "Wall Sit (Extended Duration)",
    "Wall Sit",
    "Lateral Step Walk",
    "Supine Knee Fallout (Butterfly)",
    "Controlled Walking",
    "Assessment Walk + Stair Check",
    "Glute Bridge (Eccentric Single Load)",
    "Glute Bridge",
    "Glute Bridge March",
    "Single-Leg Glute Bridge",
    "RDL Hip Hinge to Wall",
    "Single-Leg RDL (Wall Support)",
    "Single-Leg Balance",
    "Single-Leg Balance (Eyes Closed)",
    "Lateral Step-Up (Single Stair)",
    "Forward Step-Up (Stair)",
    "Reverse Lunge",
    "Lateral Lunge",
    "Sciatic Nerve Floss",
    "Standing Calf Raise (Eccentric Focus)",
    "Prone Hip Extension (Slow Tempo — 4-3-5)",
    "Hip 90/90 Flow",
    "Chair Sit-to-Stand",
    "Walking — Gait Focus",
    "Hip Hinge Full Range Assessment",
    "5-Minute Walk + Stair Assessment",
    "Wall-Supported Hip Hinge",
    # Stage 2A additions
    "Goblet Squat",
    "Goblet Squat (Heavy Top Set)",
    "Romanian Deadlift (DB)",
    "Romanian Deadlift (Heavy Top Set)",
    "Hip Thrust (Loaded)",
    "Bulgarian Split Squat",
    "Lateral Band Walk",
    # Garmin-imported outdoor activities (services/sessions.py
    # OUTDOOR_EXERCISE_BY_TYPE) — lower_body so an imported hike counts as
    # a leg day everywhere one definition of "a leg day" is read
    # (flexibility retest spacing, sector tonnage).
    "Outdoor Hike",
    "Outdoor Walk",
    "Outdoor Trail Run",
    "Outdoor Run",
    "Outdoor Activity",
    # -- Stage 2B additions ----------------------------------------------
    # The three running names are lower_body so a run counts as a LEG DAY
    # everywhere one definition of that is read -- which is what keeps a
    # flexibility retest off the morning after one.
    "Running Intervals (Run/Walk)",
    "Easy Running",
    "Long Easy Running",
    "Long Running (Run/Walk)",
    "Race Day — 10 km Running (Run/Walk)",
    "Band Front Squat",
    "Band Romanian Deadlift",
    "Band Hip Thrust",
    # The two ramp sets sit with the lifts they prepare. They carry
    # warmup=True, so weekly tonnage and every 1RM estimate skip their sets
    # anyway -- but the region still has to be right, or the SECONDS they
    # take go to no sector at all.
    "Goblet Squat (Ramp Set)",
    "Romanian Deadlift (Ramp Set)",
    # Four minutes of incline walking as the phase-2 raise. Lower body
    # honestly, and listed in services/flexibility.RELEASE_EXERCISES so it
    # does not turn every session into a leg day for retest purposes.
    "Walking Raise (Incline)",
    # The Cluster A session, placed lower_body because that is what the
    # cluster loads. It DOES count as a leg day, deliberately -- a retest
    # the morning after a flexibility session is a contaminated reading.
    "Cluster A Flexibility Session",
    # Sustained pressure at the front of the hip. A release, not loading — it
    # is in services/flexibility.RELEASE_EXERCISES for exactly that reason.
    "Anterior Hip Pressure Release",
    # The 12-week block (goal_block.py). Its Romanian deadlift ramp is Block
    # B's name, already above. The flexibility test only reserves its time in
    # the plan; the readings are taken on the flexibility screen.
    "Walking Lunge (DB)",
    "Hack Squat",
    "Hack Squat (Ramp Set)",
    # The hack squat's swap when its machine is in use (goal_block.ALTERNATIVES).
    "V Squat",
    "V Squat (Ramp Set)",
    "Seated Leg Curl",
    "Adductor Machine (Seated)",
    "Standing Cable Hip Flexion",
    "Hip Airplane (Weighted)",
    "Flexibility Retest (Test)",
    *FLEXIBILITY_TEST_NAMES,
    # The daily tendon session (WP-40, 2026-10-28).
    "Single-Leg Calf Hold",
    "Single-Leg Calf Hold (Bent Knee)",
)

# ─── The EGYM circuit (2026-11-08, egym_circuit.py) ─────────────────────────
# His gym's fourteen EGYM machines: (region, shares, movement category). One
# table feeds the three maps below, so a machine cannot be in one and missing
# from another; tests/test_egym_circuit.py keeps the names equal to
# egym_circuit.names(). The splits and the categories follow the block's
# machine of the same kind where there is one (Machine Chest Press, Seated Leg
# Curl, Adductor Machine (Seated), V Squat, Lat Pulldown, Hip Thrust (Loaded)).
_EGYM_MACHINES: dict[str, tuple[str, dict[str, float], tuple[str, float]]] = {
    "EGYM Squat":            ("lower_body", {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90}, ("squat", 1.3)),
    "EGYM Lat Pulldown":     ("upper_body", {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00}, ("pull", 0.7)),
    "EGYM Leg Curl":         ("lower_body", {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95}, ("isolation", 0.3)),
    "EGYM Chest Press":      ("upper_body", {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00}, ("upper_push", 0.7)),
    "EGYM Leg Press":        ("lower_body", {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95}, ("squat", 1.3)),
    "EGYM Row":              ("upper_body", {"upper_body": 0.85, "core": 0.15, "lower_body": 0.00}, ("pull", 0.7)),
    "EGYM Glute Press":      ("lower_body", {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80}, ("hinge", 1.0)),
    "EGYM Triceps Dip":      ("upper_body", {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00}, ("upper_push", 0.7)),
    "EGYM Leg Extension":    ("lower_body", {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95}, ("isolation", 0.3)),
    "EGYM Biceps Curl":      ("upper_body", {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00}, ("isolation", 0.3)),
    "EGYM Hip Abductor":     ("lower_body", {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95}, ("isolation", 0.3)),
    "EGYM Hip Adductor":     ("lower_body", {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95}, ("isolation", 0.3)),
    "EGYM Back Extension":   ("core",       {"upper_body": 0.05, "core": 0.80, "lower_body": 0.15}, ("isolation", 0.3)),
    "EGYM Abdominal Crunch": ("core",       {"upper_body": 0.05, "core": 0.95, "lower_body": 0.00}, ("isolation", 0.3)),
}

#: Names whose stored set is a tonnage (one rep at the machine's tonnage, in kg),
#: never a lift: no strength reader estimates a 1RM from them
#: (services/strength.qualifying_rows).
TONNAGE_ONLY_EXERCISES: frozenset[str] = frozenset(_EGYM_MACHINES)

EXERCISE_BODY_REGION: dict[str, str] = {
    **{name: "upper_body" for name in _UPPER_BODY_EXERCISES},
    **{name: "core" for name in _CORE_EXERCISES},
    **{name: "lower_body" for name in _LOWER_BODY_EXERCISES},
    **{name: row[0] for name, row in _EGYM_MACHINES.items()},
}

# ─────────────────────────────────────────────────────────────────────────────
#  The regions' DISPLAY identity — one definition, read by views/insights.py's
#  Strength screen and by the Strain drill-down. Colour, label and faceplate
#  geometry live here beside EXERCISE_BODY_REGION because they name the same
#  three things; two copies would eventually disagree, and a core that is one
#  yellow on one screen and another yellow on the next is a bug the eye notices
#  long before any test does.
#
#  `ratio` is each faceplate's NATIVE aspect ratio
#  (background_templates/body_faceplates_v2/). The three plates stack into one
#  continuous figure ONLY where they render at the same displayed width — true
#  on the 1600px Strength screen, deliberately abandoned in the 480px Home
#  column, where the text block is taller than two of the three plates.
# ─────────────────────────────────────────────────────────────────────────────

REGION_DISPLAY: dict[str, dict] = {
    "upper_body": {"name": "Upper body", "short": "Upper",
                   "colour": "#FF8C42", "ratio": "893/640"},
    "core":       {"name": "Core",       "short": "Core",
                   "colour": "#E8B04B", "ratio": "893/428"},
    "lower_body": {"name": "Lower body", "short": "Lower",
                   "colour": "#D9663A", "ratio": "893/534"},
}

# ─────────────────────────────────────────────────────────────────────────────
#  Exercise → how its load DISTRIBUTES across the three regions.
#
#  A REFINEMENT of EXERCISE_BODY_REGION, never a replacement. That map answers
#  "which one sector owns this movement" and two things need exactly that
#  answer: services/tonnage.py (splitting a lift's kilograms across regions
#  would put fictional weight in a sector) and services/strength.py (an e1RM is
#  a property of one movement pattern). A third, services/flexibility.py's
#  leg_loading_days, reads == "lower_body" as ONE HALF of the boolean that sets
#  the retest calendar — sector says which region, EXERCISE_MOVEMENT_WEIGHT
#  below says whether it was load or release, and only both together make a
#  morning dirty (the release block is lower_body by sector and runs before
#  every session). This map answers a different question — "where did the
#  STRAIN of this movement land" — and only services/strain_regions.py reads it.
#
#  The two are bound by test, not by convention: tests/test_region_shares_
#  coverage.py asserts that every entry's dominant region equals its
#  EXERCISE_BODY_REGION value, with a STRICT winner. They cannot drift.
#
#  ⚠ EVERY NUMBER BELOW IS INVENTED. No source supplies them; there is no
#  per-region load measurement anywhere in this system to validate them
#  against, and there is no ground truth to acquire (that is the same blocking
#  problem services/sleep_fusion.py records for the quiet-wake rule). So they
#  are flagged REGION_SHARES_BASIS = "provisional" in the
#  services/battery.py BASIS_PROVISIONAL sense, the flag reaches the screen,
#  and the REVERT CONDITION is written in the HRV_GARMIN_HOLD idiom:
#  revise on the athlete's review of this table, or on
#  measured per-region evidence — never on a date.
#
#  Three authoring rules, all enforced by test:
#
#  1. ALL THREE KEYS ALWAYS PRESENT, explicit zeros. A sparse dict makes
#     "0.00 because this genuinely does not load that region" indistinguishable
#     from "the author forgot a key", and an unexplained absence must never be
#     indistinguishable from an oversight (cluster_a_mechanics.REMOVED's rule).
#  2. EVERY VALUE IS A MULTIPLE OF 0.05, and nothing lies strictly between 0.00
#     and 0.05. A 0.02 in an invented table is false precision — it claims a
#     resolution nobody has. 0.00 is permitted and MEANS something: "this does
#     not load that region in any way worth counting". 0.05 is the floor for
#     any non-zero claim.
#  3. EVERY ENTRY SUMS TO 1.0 EXACTLY. That is what keeps
#     upper + core + lower == the session's whole AU an identity rather than an
#     approximation — the same property tonnage.py protects by never splitting
#     a lift. services/strain_regions.py renormalises a non-unit vector at read
#     time AND reports the name, so a typo degrades rather than crashing a
#     health page; the test is what stops it living there forever.
#
#  A MOVEMENT FAMILY SHARES ONE TRIPLE. Both Right Posterior Hip Capsule
#  Stretch entries, the three Wall Sits, the two Cat-Cows, the three Bird-Dogs,
#  the two Dead Bugs, the two Single-Leg Balances, and the whole walking family
#  (Controlled Walking / Walking — Gait Focus / the two walk assessments /
#  Outdoor Walk) are identical, so the same movement never changes its split
#  because a training block renamed it. Pinned by test.
#
#  "Week 1 Self-Assessment" is deliberately absent, exactly as it is absent
#  from EXERCISE_BODY_REGION — it is a subjective checkpoint, not a movement.
#  It falls to the even-thirds default and is NAMED in the result's
#  unmapped_names, never silently zeroed.
# ─────────────────────────────────────────────────────────────────────────────

REGION_SHARES_BASIS: str = "provisional"
#: Bump on ANY numeric revision below, so a stored or cached figure can be told
#: apart from one computed under different weights.
REGION_SHARES_VERSION: int = 1

EXERCISE_REGION_SHARES: dict[str, dict[str, float]] = {
    # ── Upper body ──────────────────────────────────────────────────────────
    # Scapular/thoracic work: the thoracic drills are half trunk and say so.
    "Scapular Wall Slide":                    {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Prone Y-Raise (Scapular)":               {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Prone Y-Raise Hold (Timed Test)":        {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Thoracic Extension (Rolled Towel)":      {"upper_body": 0.70, "core": 0.30, "lower_body": 0.00},
    "Thread-the-Needle (Thoracic Rotation)":  {"upper_body": 0.65, "core": 0.35, "lower_body": 0.00},
    # Loaded upper: bench-supported and pad-restrained lifts give the legs
    # nothing to do; the standing/unilateral ones are anti-rotation tasks.
    "Incline DB Press":                       {"upper_body": 0.85, "core": 0.15, "lower_body": 0.00},
    "Lat Pulldown":                           {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Face Pull (Cable)":                      {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Single-Arm DB Row":                      {"upper_body": 0.75, "core": 0.20, "lower_body": 0.05},

    # ── Core ────────────────────────────────────────────────────────────────
    # The only 1.00s in the table: single-region by design, nothing else works.
    "McGill Modified Curl-Up":                {"upper_body": 0.00, "core": 1.00, "lower_body": 0.00},
    "McGill Curl-Up (Progressed)":            {"upper_body": 0.00, "core": 1.00, "lower_body": 0.00},
    "Seated Fold Release Count (Test)":       {"upper_body": 0.00, "core": 0.90, "lower_body": 0.10},
    "Seated Forward Fold Exposure (Trial)":   {"upper_body": 0.00, "core": 0.90, "lower_body": 0.10},
    "Seated Forward Fold Exposure — Loaded (Trial)": {"upper_body": 0.00, "core": 0.90, "lower_body": 0.10},
    "Reassessment Wrap-Up (Notes)":           {"upper_body": 0.00, "core": 0.80, "lower_body": 0.20},
    "Race Debrief (Notes)":                   {"upper_body": 0.00, "core": 0.80, "lower_body": 0.20},
    "Upper Glute Grip Grade (Test)":          {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    # Front-of-hip strength, 2026-08-24. The knee-hover carries the most core
    # of the three because holding the back knee off the floor without letting
    # the lower back arch is a trunk job, and the arch is its named failure.
    "Half-Kneeling Knee-Hover Isometric":     {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "End-Range Psoas Isometric":              {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    # The Block B warm-up march (2026-09-22): the same hip as the isometric,
    # moving, and the Supine Hip Flexion (Marching) split for the same reason.
    "Standing Psoas March":                   {"upper_body": 0.00, "core": 0.30, "lower_body": 0.70},
    # Block B posture items (2026-10-05). The airplane is a standing hip doing
    # the work with the trunk held; the hip lift is a breath-out effort with
    # the hamstrings holding the pelvis.
    "Hip Airplane":                           {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "90/90 Hip Lift":                         {"upper_body": 0.00, "core": 0.60, "lower_body": 0.40},
    "Straddle lift-offs from a flat back":    {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Tailor's pose, unloaded":                     {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    'Frog rocks':                                  {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    'Butterfly PIR':                               {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    '90/90 hip rotations with lift-offs':          {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    'Triangle side split, external-rotation cue':  {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    # The front split stack (2026-11-11): the stretches are the legs alone with
    # a held trunk; the lifts and the hover carry the trunk's brace as well.
    "Straight-leg raise lifts":                    {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Straight-leg lowers from the top":            {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Half split contract-relax":                   {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Kneeling hip flexor stretch, pelvis tucked":  {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Kneeling front-of-thigh stretch, heel to hand": {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Back-knee hover hold":                        {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Front split slides, hips square":             {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "Front split on blocks, hips square":          {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "Front split heel-press holds":                {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    # The rest of the side split & pancake stacks (2026-12-02): the flat-back
    # items hold the trunk while the hips work, the pelvic rock moves the pelvis
    # on the spine, the Copenhagen plank shares the short-lever plank's split.
    "Elevated flat-back straddle hinge":           {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Isometric side split, hands off":             {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Supine wall straddle, unloaded":              {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Seated pelvic rock, mid-range":               {"upper_body": 0.00, "core": 0.40, "lower_body": 0.60},
    "Flat-back hip hinge, legs together":          {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Flat-back straddle hinge holding a light weight at the chest":
                                                   {"upper_body": 0.10, "core": 0.25, "lower_body": 0.65},
    "Pancake, own power, arms crossed":            {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Adductor squeezes at width":                  {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Copenhagen plank":                            {"upper_body": 0.10, "core": 0.30, "lower_body": 0.60},
    "Standing side leg raises":                    {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Banded end-range abduction":                  {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Side leg raises with eccentric overload":     {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Bunkie — Posterior Power Line (Timed)":  {"upper_body": 0.05, "core": 0.35, "lower_body": 0.60},
    "Bunkie — Anterior Power Line (Timed)":   {"upper_body": 0.20, "core": 0.60, "lower_body": 0.20},
    "Bunkie — Posterior Stabilizing Line (Timed)": {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Bunkie — Lateral Stabilizing Line (Timed)":   {"upper_body": 0.10, "core": 0.40, "lower_body": 0.50},
    "Bunkie — Medial Stabilizing Line (Timed)":    {"upper_body": 0.10, "core": 0.30, "lower_body": 0.60},
    # The adductor ladder: the two floor steps are the thigh alone; the two
    # Copenhagen planks share the medial Bunkie line's split (same position).
    "Adductor Squeeze (Ball)":                {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Adductor Lift (Side-Lying)":             {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Copenhagen Plank (Short Lever)":         {"upper_body": 0.10, "core": 0.30, "lower_body": 0.60},
    "Copenhagen Plank (Long Lever)":          {"upper_body": 0.10, "core": 0.30, "lower_body": 0.60},
    "Wide-Stance Rotation Count (Test)":      {"upper_body": 0.10, "core": 0.80, "lower_body": 0.10},
    "Diaphragmatic Breathing":                {"upper_body": 0.00, "core": 1.00, "lower_body": 0.00},
    "Prone Decompression Breathing":          {"upper_body": 0.05, "core": 0.95, "lower_body": 0.00},
    # Side bridges and planks: the SUPPORT SHOULDER takes real load — which is
    # why the full version is regressed to bent-knee rather than to a shorter
    # hold. A 0.00 upper here would deny the reason for the regression.
    "Full Side Bridge":                       {"upper_body": 0.20, "core": 0.75, "lower_body": 0.05},
    "Side Bridge with Hip Dip":               {"upper_body": 0.20, "core": 0.75, "lower_body": 0.05},
    "Side Bridge (Modified — Bent Knee)":     {"upper_body": 0.15, "core": 0.80, "lower_body": 0.05},
    "Forearm Plank":                          {"upper_body": 0.20, "core": 0.75, "lower_body": 0.05},
    # Contralateral reach genuinely loads a shoulder and a glute.
    "Bird-Dog":                               {"upper_body": 0.15, "core": 0.70, "lower_body": 0.15},
    "Bird-Dog (Extended Hold)":               {"upper_body": 0.15, "core": 0.70, "lower_body": 0.15},
    "Bird-Dog with Full Reach":               {"upper_body": 0.15, "core": 0.70, "lower_body": 0.15},
    "Dead Bug":                               {"upper_body": 0.05, "core": 0.90, "lower_body": 0.05},
    "Dead Bug (Progression — 3s Hold)":       {"upper_body": 0.05, "core": 0.90, "lower_body": 0.05},
    # It IS the anti-rotation exercise; the arms hold the handle, the stance
    # resists. Both Pallof variants share one triple.
    "Pallof Press (Cable)":                   {"upper_body": 0.15, "core": 0.75, "lower_body": 0.10},
    "Pallof Press Hold (Doorframe)":          {"upper_body": 0.15, "core": 0.75, "lower_body": 0.10},
    "Cat-Cow":                                {"upper_body": 0.10, "core": 0.85, "lower_body": 0.05},
    "Cat-Cow (Slow Flow)":                    {"upper_body": 0.10, "core": 0.85, "lower_body": 0.05},
    # Supine knee-to-chest is lumbar decompression driven by hip flexion.
    "Supine Knee-to-Chest":                   {"upper_body": 0.00, "core": 0.70, "lower_body": 0.30},
    "Supine Knee-to-Chest (Bilateral)":       {"upper_body": 0.00, "core": 0.75, "lower_body": 0.25},
    "Supine Knees-to-Chest (Bilateral Rock)": {"upper_body": 0.00, "core": 0.75, "lower_body": 0.25},
    # Genuinely whole-body positions. Argmax still core, which is what keeps
    # them agreeing with EXERCISE_BODY_REGION.
    "Supine Full-Body Stretch":               {"upper_body": 0.20, "core": 0.55, "lower_body": 0.25},
    "Child's Pose":                           {"upper_body": 0.20, "core": 0.55, "lower_body": 0.25},
    "McGill Big 3 — Quality Screen":          {"upper_body": 0.05, "core": 0.90, "lower_body": 0.05},

    # ── Lower body: the pre-session release protocol ────────────────────────
    # Direct pressure on one structure, on the floor. The 0.00 UPPER is an
    # assertion worth making. The 0.05-0.10 core is not a measurement — a hard
    # 0.00 would read as "no trunk involvement at all", and this protocol is
    # explicitly a lumbo-pelvic intervention, which is a stronger claim than
    # the evidence supports in either direction.
    "Upper Glute / TFL Self-Release":                    {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Piriformis Contract-Relax (PNF)":                   {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Right Posterior Hip Capsule Stretch":               {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Right Posterior Hip Capsule Stretch (Revised Cue)": {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Right Posterior Hip Capsule Stretch (Quadruped)":   {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Right Hip Tendon Path Drill (Coxa Saltans)":        {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    # The most local of the six: one tissue under direct pressure.
    "Ischial Tuberosity Hamstring Release":              {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95},

    # ── Lower body: hip mobility and activation ─────────────────────────────
    "Standing Hip Flexor Release":            {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "90/90 Hip Flexor Hold":                  {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Hip 90/90 Flow":                         {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Supine Knee Fallout (Butterfly)":        {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Supine Hip Flexion (Marching)":          {"upper_body": 0.00, "core": 0.30, "lower_body": 0.70},
    "Side-Lying Hip Abduction":               {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Clamshell":                              {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Lateral Band Walk":                      {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Lateral Step Walk":                      {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Sciatic Nerve Floss":                    {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Standing Calf Raise (Eccentric Focus)":  {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95},

    # ── Lower body: bridges and hip extension ───────────────────────────────
    # Unilateral bridging adds anti-rotation the bilateral version does not.
    "Supine Glute Bridge (Bilateral)":        {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Glute Bridge":                           {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Glute Bridge March":                     {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Glute Bridge (Eccentric Single Load)":   {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Single-Leg Glute Bridge":                {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Prone Hip Extension (Single Leg)":       {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Prone Hip Extension (Slow Tempo — 4-3-5)": {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},

    # ── Lower body: hinges, squats, steps ───────────────────────────────────
    # A hinge is where the erectors work, and this body carries two annulus
    # tears — the trunk share here is the highest of any lower-body family.
    "Romanian Deadlift (DB)":                 {"upper_body": 0.10, "core": 0.25, "lower_body": 0.65},
    "Romanian Deadlift (Heavy Top Set)":      {"upper_body": 0.10, "core": 0.25, "lower_body": 0.65},
    "RDL Hip Hinge to Wall":                  {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Single-Leg RDL (Wall Support)":          {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Standing Hip Hinge (Wall Glute Touch)":  {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Wall-Supported Hip Hinge":               {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Hip Hinge Full Range Assessment":        {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    # The front-rack goblet position is a genuine anterior-core brace, and is
    # most of why this squat variant is the one prescribed for this athlete.
    "Goblet Squat":                           {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Goblet Squat (Heavy Top Set)":           {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Bulgarian Split Squat":                  {"upper_body": 0.05, "core": 0.20, "lower_body": 0.75},
    # The most isolated loaded lift in the block.
    "Hip Thrust (Loaded)":                    {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Reverse Lunge":                          {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Lateral Lunge":                          {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Forward Step-Up (Stair)":                {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Lateral Step-Up (Single Stair)":         {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Chair Sit-to-Stand":                     {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Wall Sit":                               {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Wall Sit (Isometric Quad)":              {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    "Wall Sit (Extended Duration)":           {"upper_body": 0.00, "core": 0.15, "lower_body": 0.85},
    # Balance is a trunk task as much as a foot task.
    "Single-Leg Balance":                     {"upper_body": 0.00, "core": 0.30, "lower_body": 0.70},
    "Single-Leg Balance (Eyes Closed)":       {"upper_body": 0.00, "core": 0.30, "lower_body": 0.70},

    # ── Lower body: the walking family ──────────────────────────────────────
    # ONE triple across every name for the same movement, including the
    # Garmin-imported Outdoor Walk. A stroll does not change what it loads
    # because a training block called it something else.
    "Controlled Walking":                     {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "Walking — Gait Focus":                   {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "Assessment Walk + Stair Check":          {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "5-Minute Walk + Stair Assessment":       {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "Outdoor Walk":                           {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},

    # ── Lower body: the rest of the Garmin outdoor imports ──────────────────
    # The hike is the athlete's own worked example and is taken as given:
    # uneven ground and a pack make trunk stabilisation real, arm swing does
    # not. Trail running has the highest trunk demand of the five (impact plus
    # terrain plus rotation). "Outdoor Activity" is the catch-all — its name
    # means "we do not know what this was", so it is deliberately the LEAST
    # committed of the five, pulled toward even. Pinned by test.
    "Outdoor Hike":                           {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    "Outdoor Run":                            {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    "Outdoor Trail Run":                      {"upper_body": 0.05, "core": 0.20, "lower_body": 0.75},
    "Outdoor Activity":                       {"upper_body": 0.10, "core": 0.20, "lower_body": 0.70},

    # -- Stage 2B ---------------------------------------------------------
    # Running mirrors Outdoor Run exactly: it is the same activity under a
    # prescribed name rather than an imported one.
    "Running Intervals (Run/Walk)":           {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    "Easy Running":                           {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    "Long Easy Running":                      {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    "Long Running (Run/Walk)":                {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    "Race Day — 10 km Running (Run/Walk)":    {"upper_body": 0.05, "core": 0.15, "lower_body": 0.80},
    # Band versions carry the same distribution as the loaded lifts they
    # stand in for -- the movement is the same, only the resistance differs.
    "Band Front Squat":                       {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Band Romanian Deadlift":                 {"upper_body": 0.10, "core": 0.25, "lower_body": 0.65},
    "Band Hip Thrust":                        {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    "Band Pallof Press":                      {"upper_body": 0.15, "core": 0.75, "lower_body": 0.10},
    "Band Chest Press":                       {"upper_body": 0.85, "core": 0.15, "lower_body": 0.00},
    "Band Lat Pulldown":                      {"upper_body": 0.85, "core": 0.15, "lower_body": 0.00},
    "Band Single-Arm Row":                    {"upper_body": 0.80, "core": 0.20, "lower_body": 0.00},
    "Band Face Pull":                         {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    # Ramps share their parent lift's distribution exactly.
    "Goblet Squat (Ramp Set)":                {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Romanian Deadlift (Ramp Set)":           {"upper_body": 0.10, "core": 0.25, "lower_body": 0.65},
    "Walking Raise (Incline)":                {"upper_body": 0.05, "core": 0.10, "lower_body": 0.85},
    "Scapular Retraction Isometric":          {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    # The cluster is hip-dominant with a real trunk demand -- the F-stack's
    # whole subject is the pelvis, not the hamstrings.
    "Cluster A Flexibility Session":          {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    "Anterior Hip Pressure Release":          {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    # ── The accessory session ───────────────────────────────────────────────
    # A hang is the whole body on a bar, but only the top of it is working: the
    # grip, the lats and the shoulder girdle hold, the trunk resists the swing,
    # and the legs are cargo. The passive step gives the trunk less to do than
    # the active one, which is the entire difference between them. The two
    # releases are point pressure and low-arm active work at one shoulder, so
    # they sit where the other unloaded upper-body drills sit.
    "Dead Hang (Feet Supported)":             {"upper_body": 0.80, "core": 0.20, "lower_body": 0.00},
    "Active Hang":                            {"upper_body": 0.80, "core": 0.20, "lower_body": 0.00},
    "Passive Dead Hang":                      {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Pec & Scar Release (Right)":             {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00},
    "Anterior Shoulder Reciprocation (Right)": {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00},
    # ── The 12-week block (goal_block.py, phase 5) ──────────────────────────
    # A machine with a back pad gives the trunk little to do; standing cable
    # work one arm at a time is an anti-rotation task as well. Ramps share
    # their lift's triple exactly.
    "Single-Arm Cable Y Raise":               {"upper_body": 0.85, "core": 0.15, "lower_body": 0.00},
    "Machine Chest Press":                    {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00},
    "Machine Shoulder Press":                 {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00},
    "Reverse Cable Crossover":                {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    # Grip, shoulders and upper back hold the dumbbells, the trunk holds the
    # body still, the legs walk (WP-47).
    "Farmer Walk (DB)":                       {"upper_body": 0.50, "core": 0.35, "lower_body": 0.15},
    "Cable Lateral Raise":                    {"upper_body": 0.90, "core": 0.10, "lower_body": 0.00},
    "Neck Working Stretch (Right)":           {"upper_body": 0.95, "core": 0.05, "lower_body": 0.00},
    "Lat-Pulldown Cable Crunch (Facing Away)": {"upper_body": 0.05, "core": 0.95, "lower_body": 0.00},
    # The hips lift on a reverse crunch, so the hip flexors take a share.
    "Reverse Crunch (Ab Mat)":                {"upper_body": 0.00, "core": 0.85, "lower_body": 0.15},
    "High-to-Low Cable Woodchop":             {"upper_body": 0.20, "core": 0.70, "lower_body": 0.10},
    # The same movement as the side bridge with a hip dip: the same triple.
    "Side Plank with Hip Raises":             {"upper_body": 0.20, "core": 0.75, "lower_body": 0.05},
    # The back muscles hold the spine while the hips bend: core by a little.
    "45° Back Extension":                     {"upper_body": 0.05, "core": 0.50, "lower_body": 0.45},
    "Rib and Pelvis Test (Test)":             {"upper_body": 0.05, "core": 0.65, "lower_body": 0.30},
    "Walking Lunge (DB)":                     {"upper_body": 0.05, "core": 0.20, "lower_body": 0.75},
    "Hack Squat":                             {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Hack Squat (Ramp Set)":                  {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "V Squat":                                {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "V Squat (Ramp Set)":                     {"upper_body": 0.00, "core": 0.10, "lower_body": 0.90},
    "Seated Leg Curl":                        {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95},
    "Adductor Machine (Seated)":              {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95},
    "Standing Cable Hip Flexion":             {"upper_body": 0.00, "core": 0.20, "lower_body": 0.80},
    # The dumbbell held behind the back in both hands gives the arms a little.
    "Hip Airplane (Weighted)":                {"upper_body": 0.05, "core": 0.25, "lower_body": 0.70},
    "Flexibility Retest (Test)":              {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75},
    # The retest's entries, one per test (WP-33): the old entry's split, each.
    **{name: {"upper_body": 0.00, "core": 0.25, "lower_body": 0.75} for name in FLEXIBILITY_TEST_NAMES},
    # The daily tendon session (WP-40). The push-up hold is a plank on the hands:
    # the trunk holds the line. The calf holds are the lower leg, a little trunk
    # for the balance on one foot.
    "Half Push-Up Hold":                      {"upper_body": 0.70, "core": 0.30, "lower_body": 0.00},
    "Single-Leg Calf Hold":                   {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95},
    "Single-Leg Calf Hold (Bent Knee)":       {"upper_body": 0.00, "core": 0.05, "lower_body": 0.95},
    # The EGYM circuit (2026-11-08): _EGYM_MACHINES above.
    **{name: dict(row[1]) for name, row in _EGYM_MACHINES.items()},
}

# ─────────────────────────────────────────────────────────────────────────────
#  Movement-category weight table — content-aware AU weighting for Strain/ACWR
#  (extends the movement_multiplier sketch in docs/training/Training_System.md
#  :104-105, which was never implemented and was itself weight_kg-based --
#  impossible for bodyweight/isometric release-protocol work with no weight_kg
#  at all. Applied here instead as a TIME-weighting: see
#  services/content_weighting.py for how this becomes a day-level multiplier
#  on top of the existing raw Foster session_au, not a replacement formula.)
#
#  Every exercise name appearing anywhere in training_plan.PLAN_STAGE2 has an
#  explicit entry here, including every unloaded/mobility/assessment exercise
#  (weight 0.25) -- no fallback default, same completeness convention as
#  EXERCISE_BODY_REGION above (see tests/test_training_plan_stage2.py::
#  test_all_stage2_exercise_names_are_mapped_to_a_movement_weight).
#
#  Categories (docs/training/Training_System.md:105, extended):
#    squat=1.3, hinge=1.0, upper_push=0.7, pull=0.7 (NEW -- the doc only
#    covered pushing), isolation=0.3, mobility_core=0.25 (NEW -- release
#    protocol + core/scapular finishers + walking/assessment work the doc
#    never covered).
#
#  SECOND READER, added 2026-08-12: services/flexibility.py's leg_loading_days
#  asks this table whether a lower-body exercise was LOAD or RELEASE, because
#  the sector map alone called a piriformis PNF a leg day. It reads the
#  CATEGORY name (mobility_core), never the number, so the weights can be
#  retuned without moving the retest calendar. Its fail-safe direction matches
#  content_weighting's: an unmapped name counts as loaded.
#
#  Prone Y-Raise (Scapular): fixed at mobility_core/0.25 regardless of its
#  real weight_kg from Week 3 onward (1.0-2.5kg) -- NOT load-dependent. The
#  load involved is trivial (still a 2x8x3s-hold scapular activation drill),
#  a weight-based threshold has no natural physiological cliff, and it would
#  break the table's "one name -> one static weight, always" invariant for
#  one exercise. Update this entry directly if a future block genuinely
#  increases this exercise's load tier.
# ─────────────────────────────────────────────────────────────────────────────

EXERCISE_MOVEMENT_WEIGHT: dict[str, tuple[str, float]] = {
    # -- Loaded, Session A/B/C --
    "Goblet Squat":                ("squat", 1.3),
    "Goblet Squat (Heavy Top Set)": ("squat", 1.3),
    "Bulgarian Split Squat":       ("squat", 1.3),
    "Romanian Deadlift (DB)":      ("hinge", 1.0),
    "Romanian Deadlift (Heavy Top Set)": ("hinge", 1.0),
    "Hip Thrust (Loaded)":         ("hinge", 1.0),
    "Incline DB Press":            ("upper_push", 0.7),
    "Lat Pulldown":                ("pull", 0.7),
    "Single-Arm DB Row":           ("pull", 0.7),
    "Face Pull (Cable)":           ("isolation", 0.3),
    "Pallof Press (Cable)":        ("isolation", 0.3),
    # -- Release protocol (always-include, every loaded day) --
    "Upper Glute / TFL Self-Release":                    ("mobility_core", 0.25),
    "Piriformis Contract-Relax (PNF)":                   ("mobility_core", 0.25),
    "Right Posterior Hip Capsule Stretch (Revised Cue)": ("mobility_core", 0.25),
    "Right Posterior Hip Capsule Stretch (Quadruped)":   ("mobility_core", 0.25),
    "Ischial Tuberosity Hamstring Release":              ("mobility_core", 0.25),
    "Right Hip Tendon Path Drill (Coxa Saltans)":        ("mobility_core", 0.25),
    # -- Core / scapular finishers, Session A/B/C --
    "McGill Curl-Up (Progressed)":       ("mobility_core", 0.25),
    "Full Side Bridge":                  ("mobility_core", 0.25),
    "Dead Bug":                          ("mobility_core", 0.25),
    "Pallof Press Hold (Doorframe)":     ("mobility_core", 0.25),
    "Single-Leg Glute Bridge":           ("mobility_core", 0.25),
    "Scapular Wall Slide":               ("mobility_core", 0.25),
    "Prone Y-Raise (Scapular)":          ("mobility_core", 0.25),
    "Prone Y-Raise Hold (Timed Test)":   ("mobility_core", 0.25),
    "Seated Fold Release Count (Test)":  ("mobility_core", 0.25),
    "Seated Forward Fold Exposure (Trial)":          ("mobility_core", 0.25),
    "Seated Forward Fold Exposure — Loaded (Trial)": ("mobility_core", 0.25),
    "Wide-Stance Rotation Count (Test)": ("mobility_core", 0.25),
    "Upper Glute Grip Grade (Test)":     ("mobility_core", 0.25),
    # Front-of-hip strength, 2026-08-24. NOT mobility_core: these are training
    # and Strain, AU and ACWR have to see them as training, which is the whole
    # point of adding them. The knee-hover is bodyweight_compound, the tier
    # created for unloaded multi-joint work (step-ups, lunges, wall sits); the
    # other two are single-joint hip flexion under load.
    "Half-Kneeling Knee-Hover Isometric":   ("bodyweight_compound", 0.5),
    "End-Range Psoas Isometric":            ("isolation", 0.3),
    # Bodyweight, unloaded, a warm-up: the Supine Hip Flexion (Marching) tier.
    "Standing Psoas March":                 ("mobility_core", 0.25),
    # Block B posture items (2026-10-05): unloaded, slow, bodyweight.
    "Hip Airplane":                         ("mobility_core", 0.25),
    "90/90 Hip Lift":                       ("mobility_core", 0.25),
    "Straddle lift-offs from a flat back":  ("isolation", 0.3),
    "Tailor's pose, unloaded":                     ("mobility_core", 0.25),
    'Frog rocks':                                  ("mobility_core", 0.25),
    'Butterfly PIR':                               ("mobility_core", 0.25),
    '90/90 hip rotations with lift-offs':          ("mobility_core", 0.25),
    'Triangle side split, external-rotation cue':  ("mobility_core", 0.25),
    # The front split stack (2026-11-11): stretches and slides unloaded; the
    # lifts, lowers and presses are muscle work at length without a load; the
    # hover carries the back leg, as the Stage 2B knee-hover hold did.
    "Straight-leg raise lifts":                    ("isolation", 0.3),
    "Straight-leg lowers from the top":            ("isolation", 0.3),
    "Half split contract-relax":                   ("mobility_core", 0.25),
    "Kneeling hip flexor stretch, pelvis tucked":  ("mobility_core", 0.25),
    "Kneeling front-of-thigh stretch, heel to hand": ("mobility_core", 0.25),
    "Back-knee hover hold":                        ("bodyweight_compound", 0.5),
    "Front split slides, hips square":             ("mobility_core", 0.25),
    "Front split on blocks, hips square":          ("mobility_core", 0.25),
    "Front split heel-press holds":                ("isolation", 0.3),
    # The rest of the side split & pancake stacks (2026-12-02): stretches and
    # unloaded moves in the mobility tier; holds and raises under the body's own
    # power, the light weight and the band as muscle work at length; the
    # Copenhagen plank as the adductor ladder's planks.
    "Elevated flat-back straddle hinge":           ("mobility_core", 0.25),
    "Isometric side split, hands off":             ("isolation", 0.3),
    "Supine wall straddle, unloaded":              ("mobility_core", 0.25),
    "Seated pelvic rock, mid-range":               ("mobility_core", 0.25),
    "Flat-back hip hinge, legs together":          ("mobility_core", 0.25),
    "Flat-back straddle hinge holding a light weight at the chest": ("isolation", 0.3),
    "Pancake, own power, arms crossed":            ("isolation", 0.3),
    "Adductor squeezes at width":                  ("mobility_core", 0.25),
    "Copenhagen plank":                            ("bodyweight_compound", 0.5),
    "Standing side leg raises":                    ("isolation", 0.3),
    "Banded end-range abduction":                  ("isolation", 0.3),
    "Side leg raises with eccentric overload":     ("isolation", 0.3),
    "Reassessment Wrap-Up (Notes)":      ("mobility_core", 0.25),
    "Race Debrief (Notes)":              ("mobility_core", 0.25),
    "Bunkie — Posterior Power Line (Timed)":       ("bodyweight_compound", 0.5),
    "Bunkie — Anterior Power Line (Timed)":        ("bodyweight_compound", 0.5),
    "Bunkie — Posterior Stabilizing Line (Timed)": ("bodyweight_compound", 0.5),
    "Bunkie — Lateral Stabilizing Line (Timed)":   ("bodyweight_compound", 0.5),
    "Bunkie — Medial Stabilizing Line (Timed)":    ("bodyweight_compound", 0.5),
    # The adductor ladder (2026-10-13): the floor steps weigh what the lateral
    # band walk weighs; the planks what the medial Bunkie line weighs.
    "Adductor Squeeze (Ball)":                     ("mobility_core", 0.25),
    "Adductor Lift (Side-Lying)":                  ("mobility_core", 0.25),
    "Copenhagen Plank (Short Lever)":              ("bodyweight_compound", 0.5),
    "Copenhagen Plank (Long Lever)":               ("bodyweight_compound", 0.5),
    "Lateral Band Walk":                 ("mobility_core", 0.25),
    "Bird-Dog":                          ("mobility_core", 0.25),
    "Side Bridge with Hip Dip":          ("mobility_core", 0.25),
    # -- Active-recovery-day content (_s2_recovery_day, both templates) --
    "Cat-Cow":                               ("mobility_core", 0.25),
    "Thoracic Extension (Rolled Towel)":     ("mobility_core", 0.25),
    "Thread-the-Needle (Thoracic Rotation)": ("mobility_core", 0.25),
    "Child's Pose":                          ("mobility_core", 0.25),
    "Controlled Walking":                    ("mobility_core", 0.25),
    # -- Day 14 checkpoint / Day 28 reassessment (unloaded functional screens) --
    "Hip Hinge Full Range Assessment":     ("mobility_core", 0.25),
    "Single-Leg Balance (Eyes Closed)":    ("mobility_core", 0.25),
    "McGill Big 3 — Quality Screen":       ("mobility_core", 0.25),
    "5-Minute Walk + Stair Assessment":    ("mobility_core", 0.25),

    # ── Stage 1 (training_plan.PLAN) ────────────────────────────────────────
    # Added 2026-08-01. These 46 names were previously ABSENT from this table
    # and therefore scored at content_weighting.UNMAPPED_EXERCISE_WEIGHT (1.0)
    # -- i.e. every Supine Knee-to-Chest and Diaphragmatic Breathing drill was
    # counted as fully-loaded barbell work. 34 of the 63 exercise names in the
    # logged history were affected, all of them Stage 1 rehab content, which
    # inflated Strain and the ACWR chronic term for the entire Stage 1 era.
    # The 1.0 default is the safe direction for an UNKNOWN name (never
    # silently suppress load) but it is simply wrong for a KNOWN mobility
    # drill; the fix is coverage, not a smaller default.
    # bodyweight_compound (0.5) -- NEW tier. Multi-joint, bearing
    # bodyweight, genuinely fatiguing, but nowhere near a loaded lift.
    # Sits between isolation (0.3) and pull/upper_push (0.7): scoring a
    # bodyweight chair sit-to-stand at squat=1.3 would be as wrong in
    # the other direction as the 1.0 default it replaces.
    "Chair Sit-to-Stand":                       ("bodyweight_compound", 0.5),
    "Forward Step-Up (Stair)":                  ("bodyweight_compound", 0.5),
    "Glute Bridge (Eccentric Single Load)":     ("bodyweight_compound", 0.5),
    "Lateral Lunge":                            ("bodyweight_compound", 0.5),
    "Lateral Step-Up (Single Stair)":           ("bodyweight_compound", 0.5),
    "Reverse Lunge":                            ("bodyweight_compound", 0.5),
    "Single-Leg RDL (Wall Support)":            ("bodyweight_compound", 0.5),
    "Wall Sit":                                 ("bodyweight_compound", 0.5),
    "Wall Sit (Extended Duration)":             ("bodyweight_compound", 0.5),
    "Wall Sit (Isometric Quad)":                ("bodyweight_compound", 0.5),

    # isolation (0.3) -- single-joint activation work, banded or lightly
    # loaded.
    "Clamshell":                                ("isolation", 0.3),
    "Glute Bridge":                             ("isolation", 0.3),
    "Glute Bridge March":                       ("isolation", 0.3),
    "Prone Hip Extension (Single Leg)":         ("isolation", 0.3),
    "Prone Hip Extension (Slow Tempo — 4-3-5)": ("isolation", 0.3),
    "Side-Lying Hip Abduction":                 ("isolation", 0.3),
    "Standing Calf Raise (Eccentric Focus)":    ("isolation", 0.3),
    "Supine Glute Bridge (Bilateral)":          ("isolation", 0.3),

    # mobility_core (0.25) -- release, stretch, breathing, balance,
    # assessment, and core-stability holds. Stage 1 variants are pinned to
    # the same 0.25 as their already-mapped Stage 2 counterparts (Bird-Dog,
    # Dead Bug, McGill Curl-Up, Full Side Bridge) so the same movement never
    # changes weight just because the block changed.
    "90/90 Hip Flexor Hold":                    ("mobility_core", 0.25),
    "Assessment Walk + Stair Check":            ("mobility_core", 0.25),
    "Bird-Dog (Extended Hold)":                 ("mobility_core", 0.25),
    "Bird-Dog with Full Reach":                 ("mobility_core", 0.25),
    "Cat-Cow (Slow Flow)":                      ("mobility_core", 0.25),
    "Dead Bug (Progression — 3s Hold)":         ("mobility_core", 0.25),
    "Diaphragmatic Breathing":                  ("mobility_core", 0.25),
    "Forearm Plank":                            ("mobility_core", 0.25),
    "Hip 90/90 Flow":                           ("mobility_core", 0.25),
    "Lateral Step Walk":                        ("mobility_core", 0.25),
    "McGill Modified Curl-Up":                  ("mobility_core", 0.25),
    "Prone Decompression Breathing":            ("mobility_core", 0.25),
    "RDL Hip Hinge to Wall":                    ("mobility_core", 0.25),
    "Right Posterior Hip Capsule Stretch":      ("mobility_core", 0.25),
    "Sciatic Nerve Floss":                      ("mobility_core", 0.25),
    "Side Bridge (Modified — Bent Knee)":       ("mobility_core", 0.25),
    "Single-Leg Balance":                       ("mobility_core", 0.25),
    "Standing Hip Flexor Release":              ("mobility_core", 0.25),
    "Standing Hip Hinge (Wall Glute Touch)":    ("mobility_core", 0.25),
    "Supine Full-Body Stretch":                 ("mobility_core", 0.25),
    "Supine Hip Flexion (Marching)":            ("mobility_core", 0.25),
    "Supine Knee Fallout (Butterfly)":          ("mobility_core", 0.25),
    "Supine Knee-to-Chest":                     ("mobility_core", 0.25),
    "Supine Knee-to-Chest (Bilateral)":         ("mobility_core", 0.25),
    "Supine Knees-to-Chest (Bilateral Rock)":   ("mobility_core", 0.25),
    "Walking — Gait Focus":                     ("mobility_core", 0.25),
    "Wall-Supported Hip Hinge":                 ("mobility_core", 0.25),
    "Week 1 Self-Assessment":                   ("mobility_core", 0.25),

    # ── Garmin-imported outdoor activities (never authored in any PLAN;
    #    logged only by the hike/walk importer, services/sessions.py
    #    OUTDOOR_EXERCISE_BY_TYPE). bodyweight_compound 0.5, NOT the
    #    mobility 0.25 of the plan's short recovery strolls: a multi-hour
    #    hike is sustained unloaded lower-body work — step-ups at scale —
    #    and Foster AU already carries intensity via RPE and duration.
    #    tests/test_movement_weight_coverage.py pins every importer name
    #    into this dict, because no PLAN iteration will ever ask for them. ──
    "Outdoor Hike":                             ("bodyweight_compound", 0.5),
    "Outdoor Walk":                             ("bodyweight_compound", 0.5),
    "Outdoor Trail Run":                        ("bodyweight_compound", 0.5),
    "Outdoor Run":                              ("bodyweight_compound", 0.5),
    "Outdoor Activity":                         ("bodyweight_compound", 0.5),

    # -- Stage 2B ---------------------------------------------------------
    # Running sits at the same tier as the imported outdoor names, which is
    # the point: a prescribed run and an imported one are the same activity
    # and must not weigh differently depending on which door they came in.
    "Running Intervals (Run/Walk)":             ("bodyweight_compound", 0.5),
    "Easy Running":                             ("bodyweight_compound", 0.5),
    "Long Easy Running":                        ("bodyweight_compound", 0.5),
    "Long Running (Run/Walk)":                  ("bodyweight_compound", 0.5),
    "Race Day — 10 km Running (Run/Walk)":      ("bodyweight_compound", 0.5),
    # BAND WORK SITS AT bodyweight_compound, NOT AT ITS LOADED TIER. A band
    # front squat is not a 1.3 squat -- scoring it there would repeat the
    # Stage 1 over-count in the other direction, inflating a maintenance
    # fortnight into a loaded block. 0.5 is the tier that exists for exactly
    # this: multi-joint work without real external load.
    "Band Front Squat":                         ("bodyweight_compound", 0.5),
    "Band Romanian Deadlift":                   ("bodyweight_compound", 0.5),
    "Band Hip Thrust":                          ("bodyweight_compound", 0.5),
    "Band Chest Press":                         ("bodyweight_compound", 0.5),
    "Band Lat Pulldown":                        ("bodyweight_compound", 0.5),
    "Band Single-Arm Row":                      ("bodyweight_compound", 0.5),
    # Single-joint band work stays at the isolation tier its cable twin uses.
    "Band Pallof Press":                        ("isolation", 0.3),
    "Band Face Pull":                           ("isolation", 0.3),
    # Ramp sets carry their parent lift's tier -- they really are that
    # movement, just lighter, and their SETS are already excluded from
    # tonnage and 1RM by is_warmup rather than by a weight fiddle here.
    "Goblet Squat (Ramp Set)":                  ("squat", 1.3),
    "Romanian Deadlift (Ramp Set)":             ("hinge", 1.0),
    # Preparation and mobility, not training.
    "Walking Raise (Incline)":                  ("mobility_core", 0.25),
    "Scapular Retraction Isometric":            ("isolation", 0.3),
    "Cluster A Flexibility Session":            ("mobility_core", 0.25),
    "Anterior Hip Pressure Release":            ("mobility_core", 0.25),
    # ── The accessory session ───────────────────────────────────────────────
    # The two full-bodyweight hangs are the athlete's own mass held by the
    # shoulder girdle across several joints, which is what bodyweight_compound
    # describes -- the same tier the step-ups and wall sits sit at. The
    # feet-supported step is deliberately a tier lower: the feet are carrying
    # enough of the weight that calling it the same work would overstate it,
    # and it is the step that runs on the heavy days when the session shrinks.
    # The two releases are unloaded point pressure and half-effort active work.
    "Dead Hang (Feet Supported)":               ("mobility_core", 0.25),
    "Active Hang":                              ("bodyweight_compound", 0.5),
    "Passive Dead Hang":                        ("bodyweight_compound", 0.5),
    "Pec & Scar Release (Right)":               ("mobility_core", 0.25),
    "Anterior Shoulder Reciprocation (Right)":  ("mobility_core", 0.25),
    # ── The 12-week block (goal_block.py, phase 5) ──────────────────────────
    # The loaded lifts at their pattern's tier, the ramps at their lift's.
    "Walking Lunge (DB)":                       ("squat", 1.3),
    "Hack Squat":                               ("squat", 1.3),
    "Hack Squat (Ramp Set)":                    ("squat", 1.3),
    "V Squat":                                  ("squat", 1.3),
    "V Squat (Ramp Set)":                       ("squat", 1.3),
    # A hip hinge with a plate held: the hinge tier, as the hip thrust.
    "45° Back Extension":                       ("hinge", 1.0),
    "Machine Chest Press":                      ("upper_push", 0.7),
    "Machine Shoulder Press":                   ("upper_push", 0.7),
    # Single-joint and loaded: the isolation tier.
    "Single-Arm Cable Y Raise":                 ("isolation", 0.3),
    "Reverse Cable Crossover":                  ("isolation", 0.3),
    # A loaded carry: two heavy dumbbells held by the grip and the upper back,
    # the pull tier (WP-47).
    "Farmer Walk (DB)":                         ("pull", 0.7),
    "Cable Lateral Raise":                      ("isolation", 0.3),
    "Seated Leg Curl":                          ("isolation", 0.3),
    "Adductor Machine (Seated)":                ("isolation", 0.3),
    "Standing Cable Hip Flexion":               ("isolation", 0.3),
    "Lat-Pulldown Cable Crunch (Facing Away)":  ("isolation", 0.3),
    "High-to-Low Cable Woodchop":               ("isolation", 0.3),
    # Trained to failure without a load: the reverse crunch weighs what the
    # straddle lift-offs weigh; the side plank what its twin, the side bridge
    # with a hip dip, weighs.
    "Reverse Crunch (Ab Mat)":                  ("isolation", 0.3),
    "Side Plank with Hip Raises":               ("mobility_core", 0.25),
    # One leg, the body's weight and a dumbbell: the single-leg RDL's tier.
    "Hip Airplane (Weighted)":                  ("bodyweight_compound", 0.5),
    # Not training: a stretch at home and two measurements.
    "Neck Working Stretch (Right)":             ("mobility_core", 0.25),
    "Rib and Pelvis Test (Test)":               ("mobility_core", 0.25),
    "Flexibility Retest (Test)":                ("mobility_core", 0.25),
    **{name: ("mobility_core", 0.25) for name in FLEXIBILITY_TEST_NAMES},
    # The daily tendon session (WP-40): body weight only. The push-up hold is a
    # multi-joint hold, the active hang's tier; a calf hold is one joint.
    "Half Push-Up Hold":                        ("bodyweight_compound", 0.5),
    "Single-Leg Calf Hold":                     ("isolation", 0.3),
    "Single-Leg Calf Hold (Bent Knee)":         ("isolation", 0.3),
    # The EGYM circuit (2026-11-08): _EGYM_MACHINES above.
    **{name: row[2] for name, row in _EGYM_MACHINES.items()},
}


# ─── Machines that show stack units, not kilograms (the owner, 2026-10-20) ───
# The plans mark these exercises increment_unit="unit" (sessions.exercise_traits
# reads it). Their logged weight is a number on the stack, so it is never added
# to kilograms and never compared with a kilogram baseline: the face pull read
# about 30% of its 2025 kilograms on units alone, and kept the upper-body region
# calibrating for good. A machine's kilograms per unit goes here once it is
# known; until then the lift is left out of the strength estimate, and tonnage
# counts its reps on their own line.
MACHINE_UNIT_KG: dict[str, float] = {}
