package com.revik.wdt.uilegacy

import android.view.View
import android.widget.TextView
import com.revik.wdt.localization.UserTextResolver
import com.revik.wdt.presentation.home.HomeViewState

class HomeViewRenderer(
    private val homeView: View,
    private val userTextResolver: UserTextResolver,
) {
    fun render(homeViewState: HomeViewState) {
        homeView.findViewById<TextView>(R.id.home_title).text = userTextResolver.resolve(homeViewState.title)
        homeView.findViewById<TextView>(R.id.home_session_status).text =
            userTextResolver.resolve(homeViewState.sessionStatus)
    }
}
