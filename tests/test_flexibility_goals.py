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
