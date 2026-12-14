package com.revik.wdt.app

import android.content.Context
import com.revik.wdt.session.CurrentSessionStatus
import dev.zacsweers.metro.AppScope
import dev.zacsweers.metro.DependencyGraph
import dev.zacsweers.metro.Provides

@DependencyGraph(AppScope::class)
interface WdtApplicationGraph {
    val currentSessionStatus: CurrentSessionStatus

    fun inject(launcherActivity: LauncherActivity)

    @DependencyGraph.Factory
    fun interface Factory {
        fun create(
            @Provides context: Context,
        ): WdtApplicationGraph
    }
}
