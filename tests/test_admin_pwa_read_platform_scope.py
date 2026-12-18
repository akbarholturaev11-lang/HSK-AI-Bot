"""Pure D22 scope contract; no new read authorization or metric attribution."""
from itertools import combinations, permutations
import unittest

from pydantic import ValidationError

from app.admin_api.pwa_read import (
    READ_PLATFORM_LEAVES, ReadPlatformScope, StatisticsExportRequest,
    StatisticsRequest, UsersRequest, resolve_read_platform_scope,
)


ALL_LEAVES = frozenset(READ_PLATFORM_LEAVES)


def resolve(selection, *, supported=ALL_LEAVES, permitted=ALL_LEAVES, **unknown):
    return resolve_read_platform_scope(selection, supported=supported, permitted=permitted, **unknown)


class ReadPlatformScopeTests(unittest.TestCase):
    def test_exact_five_leaves_and_all_32_subsets_are_order_independent(self):
        self.assertEqual(READ_PLATFORM_LEAVES, (
            "pwa", "android_play", "android_direct", "telegram_miniapp", "telegram_bot",
        ))
        for size in range(len(READ_PLATFORM_LEAVES) + 1):
            for subset in combinations(READ_PLATFORM_LEAVES, size):
                with self.subTest(subset=subset):
                    expected = ReadPlatformScope(subset, subset, (), False)
                    self.assertEqual(resolve(subset), expected)
                    self.assertEqual(resolve(list(reversed(subset))), expected)

    def test_parents_expand_exactly_and_duplicate_children_once(self):
        original = ("pwa", "android", "android_play", "telegram", "telegram_bot")
        for variant in permutations(original):
            self.assertEqual(resolve(variant).leaves, READ_PLATFORM_LEAVES)
        self.assertEqual(resolve(["android_direct", "android_direct"]).leaves, ("android_direct",))
        self.assertEqual(resolve(["telegram"]).leaves, ("telegram_miniapp", "telegram_bot"))

    def test_all_is_not_empty_and_unknown_is_metric_and_permission_opt_in(self):
        no_leaves = frozenset()
        self.assertEqual(resolve([], supports_unknown=True, permits_unknown=True),
                         ReadPlatformScope((), (), (), False))
        self.assertEqual(resolve(["all"], supported=no_leaves, permitted=no_leaves),
                         ReadPlatformScope(("all",), (), (), False))
        supported = frozenset({"pwa", "android_direct", "android_play"})
        permitted = frozenset({"pwa", "android_direct", "telegram_miniapp"})
        for available in (False, True):
            for allowed in (False, True):
                with self.subTest(available=available, allowed=allowed):
                    self.assertEqual(resolve(["all"], supported=supported, permitted=permitted,
                                             supports_unknown=available, permits_unknown=allowed),
                        ReadPlatformScope(("all",), ("pwa", "android_direct"), (), available and allowed))
                    self.assertFalse(resolve(["pwa"], supports_unknown=available, permits_unknown=allowed).include_unknown)

    def test_explicit_unsupported_selection_never_returns_partial_or_neutral_results(self):
        available = frozenset({"pwa", "android_direct", "telegram_miniapp"})
        actual = resolve(["android", "pwa"], supported=available)
        self.assertEqual(actual, ReadPlatformScope(
            ("pwa", "android_play", "android_direct"), (), ("android_play",), False))
        self.assertEqual(resolve(["telegram_bot"], supported=available),
                         ReadPlatformScope(("telegram_bot",), (), ("telegram_bot",), False))

    def test_explicit_forbidden_leaves_and_parents_do_not_report_capability(self):
        permitted = frozenset({"pwa", "android_direct"})
        for selection in (["android"], ["pwa", "android_play"], ["telegram_bot"]):
            with self.subTest(selection=selection):
                with self.assertRaises(PermissionError):
                    resolve(selection, permitted=permitted, supported=frozenset())

    def test_invalid_is_never_an_alias_for_all_unknown_or_a_write(self):
        cases = (None, {}, "", "all", ["overall"], ["unknown"], ["iphone_pwa"],
                 ["macos"], ["desktop"], ["pwa", "all"], ["all", "all"], ["Android"],
                 [" pwa"], [None], [True], [["android"]], ["pwa"] * 9)
        for value in cases:
            with self.subTest(selection=value):
                with self.assertRaises(ValueError):
                    resolve(value)
        for invalid in (
            {"supported": frozenset({"unknown"})}, {"permitted": frozenset({"android"})},
            {"supported": {"pwa"}}, {"permits_unknown": "yes"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    resolve(["all"], **invalid)

    def test_existing_typed_routes_do_not_accept_multiselect_or_change_defaults(self):
        self.assertEqual(StatisticsRequest().platform, "overall")
        self.assertEqual(StatisticsExportRequest(format="json", platform="iphone_pwa").platform, "iphone_pwa")
        self.assertEqual(StatisticsRequest(platform="windows").platform, "windows")
        with self.assertRaises(ValidationError):
            UsersRequest(platform=["pwa", "android_direct"])
        with self.assertRaises(ValidationError):
            StatisticsRequest(platform=["iphone_pwa", "android"])
        with self.assertRaises(ValidationError):
            StatisticsExportRequest(format="json", platform=["iphone_pwa", "android"])
