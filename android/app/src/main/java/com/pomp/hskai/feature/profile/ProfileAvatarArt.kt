package com.pomp.hskai.feature.profile

import androidx.annotation.DrawableRes
import com.pomp.hskai.R

/** The same preset art as pwaAvatarArt in the shared PWA and Mini App document. */
@DrawableRes
internal fun profileAvatarDrawable(key: String): Int? = when (key) {
    "panda_cheer" -> R.drawable.profile_avatar_panda_cheer
    "panda_streak" -> R.drawable.profile_avatar_panda_streak
    "panda_worried" -> R.drawable.profile_avatar_panda_worried
    else -> null
}
