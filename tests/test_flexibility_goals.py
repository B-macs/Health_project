"""The flexibility goals the athlete chooses between (2026-12-02).

The athlete: "Can I choose between pancake and Front split ?", then "As we keep
going, I want the final position to have lots of different goals. for now it
will be pancake and Front split". So the choice is a LIST the engine owns
(flexibility.GOAL_CLUSTERS), never two buttons written into the phone: a new
goal is one more cluster and one more key.
"""

from __future__ import annotations

from datetime import date

import pytest

from services import battery as btry
from services import flexibility as fx
from services import flexibility_screen as fxs

TODAY = date(2026, 12, 2)


def test_the_goals_are_front_split_then_side_split_and_pancake():
    assert fx.GOAL_CLUSTERS == ("front_split", "a")
    assert [g["label"] for g in fx.goals()] == ["Front split", "Side split & pancake"]


def test_every_goal_is_a_cluster_once_and_the_first_is_the_evening_sessions():
    assert all(k in fx.CLUSTERS for k in fx.GOAL_CLUSTERS)
    assert len(set(fx.GOAL_CLUSTERS)) == len(fx.GOAL_CLUSTERS)
    assert fx.GOAL_CLUSTERS[0] == fx.GOAL_CLUSTER, \
        "the screen opens on the goal the evening mobility session follows"


@pytest.mark.parametrize("asked,expected", [
    (None, "front_split"), ("", "front_split"), ("front_split", "front_split"), ("a", "a"),
    ("pancake", None), ("b", None),
])
def test_a_goal_named_is_taken_and_an_unknown_one_is_never_guessed(asked, expected):
    assert fx.goal_key(asked) == expected


class _Repo:
    """The four reads and writes the screen's capture path makes, in memory."""

    def __init__(self, assessments=()):
        self.assessments = list(assessments)
        self.draft = None

    def get_flexibility_assessments(self):
        return tuple(self.assessments)

    def save_flexibility_assessment(self, a):
        self.assessments = [x for x in self.assessments
                            if not (x.taken_on == a.taken_on and x.cluster == a.cluster)] + [a]

    def get_flexibility_draft(self):
        return self.draft

    def save_flexibility_draft(self, a):
        self.draft = a

    def clear_flexibility_draft(self):
        self.draft = None

    def get_recent_sessions(self, days=3, today=None):
        return []


def test_the_screen_shows_the_goal_chosen_with_its_own_guide_and_record():
    side = btry.Assessment(cluster="a", taken_on=date(2026, 10, 25), readings=(), cold=True)
    repo = _Repo([side])
    first = fxs.screen(repo, TODAY)
    assert first["goal"] == "front_split" and first["state"] == "empty"
    assert first["guide"]["cluster_label"] == "Front split"
    assert [g["key"] for g in first["goals"]] == ["front_split", "a"]
    pancake = fxs.screen(repo, TODAY, "a")
    assert pancake["goal"] == "a" and pancake["state"] == "populated" and pancake["count"] == 1
    assert pancake["guide"]["cluster_label"] == "Side split & pancake"
    assert pancake["report"]["cluster_label"] == "Side split & pancake"


def test_a_test_starts_for_the_goal_chosen_and_finishes_into_its_screen():
    repo = _Repo()
    capture = fxs.start_capture(repo, TODAY, True, "a")
    assert capture["cluster"] == "a"
    assert {t["key"] for t in capture["order"]} <= set(fx.CLUSTERS["a"]["battery"].TESTS)
    # A test in progress is answered whatever goal is asked, never replaced.
    assert fxs.start_capture(repo, TODAY, True, "front_split")["cluster"] == "a"
    # The front split screen carries the test in progress, with the test's own guide.
    shown = fxs.screen(repo, TODAY, "front_split")
    assert shown["capture"]["cluster"] == "a" and shown["guide"]["cluster_label"] == "Side split & pancake"
    first = capture["order"][0]
    fxs.record_step(repo, TODAY, first["key"],
                    {"left": 30.0, "right": 32.0} if first["bilateral"] else {"": 30.0},
                    setup_value=60.0 if first["setup_input"] else None)
    done = fxs.finish_capture(repo, TODAY)
    assert done["goal"] == "a" and done["state"] == "populated", "the result just measured"
    assert fxs.screen(repo, TODAY)["state"] == "empty", "the front split record is untouched"


def test_a_test_with_no_goal_named_is_the_first_goals():
    repo = _Repo()
    assert fxs.start_capture(repo, TODAY, True)["cluster"] == fx.GOAL_CLUSTERS[0]


@pytest.mark.parametrize("call", [
    lambda repo: fxs.screen(repo, TODAY, "pancake"),
    lambda repo: fxs.start_capture(repo, TODAY, True, "pancake"),
    lambda repo: fxs.add_missing(repo, TODAY, [], "pancake"),
])
def test_an_unknown_goal_is_refused(call):
    repo = _Repo()
    with pytest.raises(fxs.CaptureRefused) as exc:
        call(repo)
    assert exc.value.code == "unknown_goal"
    assert repo.draft is None, "nothing is started for a goal that does not exist"


# ── the goal he trains (2026-12-02) ──────────────────────────────────────────
#
# "Once a goal is picked it only gives training for that"; what picks it: "A
# button" ("Train this goal"); and "the most up to date pattern is the pattern
# to train". The evening mobility session trains that one goal, at the pattern
# of its newest test.

import cluster_a_prescription as cap  # noqa: E402
import goal_block as gb  # noqa: E402
import training_constants as tc  # noqa: E402
from services import mobility_session as mob  # noqa: E402
from services import rules, sessions  # noqa: E402


def _pancake_d(taken_on):
    """A side split & pancake test that stops at pattern D (the worse side's
    bent-knee reading fails), as both of his stored tests do."""
    return btry.Assessment(cluster="a", taken_on=taken_on, readings=(
        btry.Reading("leverage_bent", 8.0, "cm", side="left"),
        btry.Reading("leverage_bent", 22.0, "cm", side="right"),
        btry.Reading("leverage_straight", 95.0, "cm", side="left"),
        btry.Reading("leverage_straight", 94.0, "cm", side="right")))


class _Store(_Repo):
    def __init__(self, assessments=(), goal=None):
        super().__init__(assessments)
        self.config = {} if goal is None else {fx.TRAINING_GOAL_KEY: goal}

    def get_config_value(self, key):
        return self.config.get(key)

    def set_config(self, key, value):
        self.config[key] = value


@pytest.mark.parametrize("stored,expected", [
    (None, "front_split"), ("", "front_split"), ("a", "a"), ("front_split", "front_split"),
    ("b", "front_split"),
])
def test_the_goal_trained_is_the_pick_or_the_first_goal(stored, expected):
    assert fx.training_goal(stored) == expected


def test_the_newest_pattern_skips_a_newer_test_that_stopped_before_one():
    older = _pancake_d(date(2026, 8, 12))
    newer = btry.Assessment(cluster="a", taken_on=date(2026, 10, 25), readings=())
    assert fx.assess(newer, TODAY).pattern is None
    assert fx.newest_pattern([older, newer], "a", TODAY) == "D"
    assert fx.newest_pattern([older, newer], "front_split", TODAY) is None


def test_train_this_goal_stores_the_pick_and_every_screen_names_it():
    repo = _Store()
    assert fxs.screen(repo, TODAY, "a")["training_goal"] == "front_split", "no pick: the first"
    shown = fxs.set_training_goal(repo, TODAY, "a")
    assert repo.config[fx.TRAINING_GOAL_KEY] == "a"
    assert shown["goal"] == "a" and shown["training_goal"] == "a"
    assert fxs.screen(repo, TODAY)["training_goal"] == "a", "the first goal's screen says so too"
    assert fxs.set_training_goal(repo, TODAY, "a")["training_goal"] == "a", "sent again: the same"


@pytest.mark.parametrize("goal", ["pancake", "", None])
def test_a_pick_that_is_not_a_goal_is_refused_and_nothing_is_stored(goal):
    repo = _Store()
    with pytest.raises(fxs.CaptureRefused) as exc:
        fxs.set_training_goal(repo, TODAY, goal)
    assert exc.value.code == "unknown_goal" and repo.config == {}


def test_the_evening_trains_the_picked_goal_at_its_newest_pattern():
    repo = _Store([_pancake_d(date(2026, 10, 25))], goal="a")
    goal, pattern = mob.training_pattern(repo, TODAY)
    assert (goal, pattern) == ("a", "D")
    day = mob.build_day(pattern, goal)
    assert [e["name"] for e in day["exercises"]] == [e["name"] for e in gb.CLUSTER_A_STACKS["D"]]
    assert day["objective"] == "Evening mobility — Side split & pancake: Short adductors and rotators"
    assert not {e["name"] for e in day["exercises"]} & {
        e["name"] for stack in gb.FRONT_SPLIT_STACKS.values() for e in stack}, \
        "only the picked goal is trained"
    assert mob.note(pattern, goal) == mob.NOTE


def test_with_no_pick_the_evening_trains_the_front_split():
    repo = _Store([_pancake_d(date(2026, 10, 25))])
    goal, pattern = mob.training_pattern(repo, TODAY)
    assert (goal, pattern) == ("front_split", None)
    assert mob.build_day(pattern, goal)["exercises"] == gb.evening_mobility_day()["exercises"]


def test_a_pick_that_cannot_be_read_trains_the_first_goal():
    class Broken(_Store):
        def get_config_value(self, key):
            raise RuntimeError("store unreachable")
    assert mob.training_pattern(Broken(goal="a"), TODAY) == ("front_split", None)


def test_before_the_pancakes_first_test_the_evening_runs_its_expected_stack():
    goal, pattern = mob.training_pattern(_Store(goal="a"), TODAY)
    assert (goal, pattern) == ("a", None)
    day = mob.build_day(pattern, goal)
    assert [e["name"] for e in day["exercises"]] == [
        e["name"] for e in gb.CLUSTER_A_STACKS[gb.EVENING_GOALS["a"][3]]]
    assert "side split & pancake test" in mob.note(None, "a")


@pytest.mark.parametrize("pattern", list(cap.STACKS))
def test_every_pancake_stack_runs_as_an_evening_inside_the_flexibility_limits(pattern):
    day = gb.evening_mobility_day(pattern, "a")
    assert sessions.session_shape_violations(day) == [], pattern
    assert sessions.session_seconds(day["exercises"]) <= 30 * 60, pattern
    assert [e["name"] for e in day["exercises"]] == [
        i.exercise for i in cap.prescribe(pattern).live_items], "the prescription's order"


def test_pattern_i_runs_its_split_hold_twice_between_the_abductor_sets():
    names = [e["name"] for e in gb.CLUSTER_A_STACKS["I"]]
    split = "Triangle side split, external-rotation cue"
    assert names.count(split) == 2 and names.index(split) == 1 and names[3] == split
    holds = [e for e in gb.CLUSTER_A_STACKS["I"] if e["name"] == split]
    assert all(e["sets"] == 1 and e["hold_seconds"] == 60 for e in holds), "the '60 s' dose"


def test_every_pancake_stack_exercise_is_safe_mapped_and_a_leg_day():
    names = {e["name"] for stack in gb.CLUSTER_A_STACKS.values() for e in stack}
    for name in names:
        assert rules.check_movement(name, 2)["severity"] in ("cleared", "caution"), name
        assert tc.EXERCISE_BODY_REGION.get(name) == "lower_body", name
        assert name in tc.EXERCISE_REGION_SHARES and name in tc.EXERCISE_MOVEMENT_WEIGHT, name
        assert name not in fx.RELEASE_EXERCISES, name
    from services import models as m
    for pattern, stack in gb.CLUSTER_A_STACKS.items():
        session = m.SessionRecord(session_date="2026-12-04", session_duration_minutes=20.0,
                                  session_rpe=4.0, session_au=80.0,
                                  exercises=[m.ExerciseEntry(name=e["name"], movement_type="Mobility")
                                             for e in stack])
        assert fx.leg_loading_days([session]) == {date(2026, 12, 4)}, \
            f"pattern {pattern}: an evening of it dirties the next morning's test"
