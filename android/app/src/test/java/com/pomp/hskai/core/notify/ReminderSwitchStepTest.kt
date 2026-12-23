package com.pomp.hskai.core.notify

import org.junit.Assert.assertEquals
import org.junit.Test

/** The reminder switch of Settings: turning it on always leads somewhere (owner's report, 2026-12-23). */
class ReminderSwitchStepTest {
    @Test
    fun turningItOffIsSavedWhateverThePhoneSays() {
        ReminderPermission.entries.forEach {
            assertEquals(ReminderSwitchStep.SAVE, ReminderSwitchStep.of(enabled = false, permission = it))
        }
    }

    @Test
    fun turningItOnIsSavedAskedOrLedToThePhonesSettings() {
        val steps = ReminderPermission.entries.associateWith { ReminderSwitchStep.of(enabled = true, permission = it) }
        assertEquals(
            mapOf(
                ReminderPermission.GRANTED to ReminderSwitchStep.SAVE,
                ReminderPermission.ASKABLE to ReminderSwitchStep.ASK,
                ReminderPermission.BLOCKED to ReminderSwitchStep.PHONE_SETTINGS,
            ),
            steps,
        )
    }
}
