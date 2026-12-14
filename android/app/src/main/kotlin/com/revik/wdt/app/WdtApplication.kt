package com.revik.wdt.app

import dev.zacsweers.metro.createGraphFactory

class WdtApplication : ApplicationBase() {
    val applicationGraph: WdtApplicationGraph by lazy {
        createGraphFactory<WdtApplicationGraph.Factory>().create(applicationContext)
    }
}
