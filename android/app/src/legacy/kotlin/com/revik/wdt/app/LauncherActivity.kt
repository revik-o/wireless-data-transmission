package com.revik.wdt.app

import android.os.Bundle
import com.revik.wdt.uilegacy.LegacyHostActivity

class LauncherActivity : LegacyHostActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        (application as WdtApplication).applicationGraph.inject(this)
        super.onCreate(savedInstanceState)
    }
}
