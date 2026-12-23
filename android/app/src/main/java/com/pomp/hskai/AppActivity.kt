package com.pomp.hskai

/**
 * The activity the manifest declares and every explicit intent starts.
 *
 * `com.pomp.hskai.MainActivity` is the component every shipped version put on
 * the home screen, and a launcher drops an icon whose component is gone. That
 * name therefore stays the launcher entry: it is now the default
 * `activity-alias` of this class, so an update keeps the learner's icon where
 * it is, while the home presence variants are aliases beside it.
 *
 * The alias can be disabled while a state icon is shown, so nothing inside the
 * app may start `MainActivity::class.java`; `tests/test_home_presence.py`
 * enforces that.
 */
class AppActivity : MainActivity()
