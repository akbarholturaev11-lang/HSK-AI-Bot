"""The order and the way out of Lenta by interest: pure rules, without a database (the numbers are read in test_story_series.py)."""
import unittest
from types import SimpleNamespace

from app.services import story_interest as rules
from app.services.story_interest import Interest, Interests


def series(name, *, levels=("hsk2", "nhsk2"), keep=False):
    return SimpleNamespace(id=name, levels=list(levels), keep=keep)


def interests(average=0.6, **known):
    return Interests({name: Interest(voices, share, (voices * share + rules.CAUTION * average) / (voices + rules.CAUTION))
                      for name, (voices, share) in known.items()}, average)


def names(found):
    return [one.id for one in found]


class InterestTests(unittest.TestCase):
    def test_few_voices_prove_little(self):
        found = interests(two=(2, 0.0), five=(5, 0.25), ten=(10, 0.25), liked=(5, 0.8))
        self.assertEqual({name: found.of(name).state for name in ("none", "two", "five", "ten", "liked")},
                         {"none": "new", "two": "new", "five": "fair", "ten": "dull", "liked": "good"})
        self.assertEqual(found.of("none").score, 0.6, "a series nobody has met is expected to be like the others")

    def test_every_third_place_belongs_to_a_new_one(self):
        known = {f"good-{n}": (20, 0.9) for n in range(6)}
        order = names(rules.arranged([series(name) for name in (*known, "new-1", "new-2", "new-3")], interests(**known), lambda one: ()))
        self.assertEqual([order.index(f"new-{n}") for n in (1, 2, 3)], [2, 5, 8])

    def test_a_new_one_goes_before_what_is_known_to_be_worse_than_most(self):
        found = interests(0.7, middling=(20, 0.45), boring=(20, 0.1))
        order = names(rules.arranged([series(name) for name in ("boring", "middling", "new-1", "new-2")], found, lambda one: ()))
        self.assertEqual(order, ["new-1", "new-2", "middling", "boring"])

    def test_the_words_decide_between_nearly_the_same(self):
        found = interests(a=(30, 0.91), b=(30, 0.93), c=(30, 0.7))
        fit = {"a": 0, "b": 1, "c": 0}
        self.assertEqual(names(rules.arranged([series(name) for name in "abc"], found, lambda one: (fit[one.id],))), ["a", "b", "c"])

    def test_nothing_is_lost_or_doubled(self):
        known = {f"s{n}": (n, n / 30) for n in range(30)}
        order = names(rules.arranged([series(name) for name in (*known, "x", "y")], interests(**known), lambda one: ()))
        self.assertEqual(sorted(order), sorted((*known, "x", "y")))

    def test_only_the_surplus_of_a_full_level_goes_the_worst_first(self):
        boring = {f"bad-{n}": (20, n / 100) for n in range(5)}
        found = interests(**boring, few=(rules.CERTAIN - 1, 0.0))
        level = [series(name) for name in (*boring, "few")] + [series(f"other-{n}") for n in range(rules.MANY - 6)]
        self.assertEqual(rules.taken_out(level, found), set(), "a level that is not full keeps everything")
        self.assertEqual(rules.taken_out([*level, series("one-more")], found), {"bad-0"})
        self.assertEqual(rules.taken_out([*level, *(series(f"more-{n}") for n in range(9))], found), set(boring), "never one that is not proved boring")
        self.assertEqual(rules.taken_out([*level, series("one-more"), series("else", levels=("hsk3",))], found), {"bad-0"}, "every level by itself")
        next(one for one in level if one.id == "bad-0").keep = True
        self.assertEqual(rules.taken_out([*level, series("one-more")], found), {"bad-1"})


if __name__ == "__main__":
    unittest.main()
