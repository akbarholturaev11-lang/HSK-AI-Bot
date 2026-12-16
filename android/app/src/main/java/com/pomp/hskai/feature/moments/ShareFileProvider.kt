package com.pomp.hskai.feature.moments

import androidx.core.content.FileProvider

/**
 * ALR-30: the provider of the recap's share image. Its own class keeps it
 * apart from the Direct build's update provider in the merged manifest.
 */
class ShareFileProvider : FileProvider()
