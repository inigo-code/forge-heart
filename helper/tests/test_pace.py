"""The time a picture still takes is counted from its own steps, never from the time the model took to load."""
from forge_heart.jobs import Pace


def test_loading_the_model_does_not_count():
    p = Pace()
    assert p.left("a", 0, 0, 0) is None
    assert p.left("a", 0, .05, 30) is None  # one step says nothing yet
    assert round(p.left("a", 0, .10, 32)) == 36  # 2 seconds a step, 18 to go


def test_it_counts_down_between_steps_and_never_below_nothing():
    p = Pace()
    p.left("a", 0, .5, 0), p.left("a", 0, .6, 2)
    assert round(p.left("a", 0, .6, 3)) == 7
    assert p.left("a", 0, .6, 60) == 0


def test_a_slower_pass_is_timed_by_itself():
    p = Pace()
    p.left("a", 0, .1, 0), p.left("a", 0, .5, 4)
    assert p.left("a", 1, .5, 5) is not None  # the last pace, until this one has a step behind it
    p.left("a", 1, .5, 6)
    assert round(p.left("a", 1, .6, 15)) == 40


def test_another_picture_starts_over():
    p = Pace()
    p.left("a", 0, .1, 0), p.left("a", 0, .5, 4)
    assert p.left("b", 0, .05, 40) is None
