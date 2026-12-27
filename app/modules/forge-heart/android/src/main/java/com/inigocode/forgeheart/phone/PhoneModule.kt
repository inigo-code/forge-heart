package com.inigocode.forgeheart.phone

import android.app.Activity
import android.os.Build
import android.view.WindowManager
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

/** The few things only Android itself can do for the app. */
class PhoneModule : Module() {
  override fun definition() = ModuleDefinition {
    Name("ForgeHeartPhone")

    // Called as the app is left, while Android still lets it start something that goes on without it.
    Function("watch") { urls: List<String>, key: String, ids: List<String> ->
      appContext.reactContext?.let { WatchService.start(it, urls, key, ids) } ?: false
    }
    Function("unwatch") {
      appContext.reactContext?.let { WatchService.stop(it) }
      Unit
    }

    // Keeps the pictures out of the list of recent apps. Before Android 13 that also turns screenshots off.
    Function("hide") { on: Boolean ->
      appContext.currentActivity?.let { a -> a.runOnUiThread { hide(a, on) } }
      Unit
    }
  }

  private fun hide(a: Activity, on: Boolean) {
    if (Build.VERSION.SDK_INT >= 33) a.setRecentsScreenshotEnabled(!on)
    else if (on) a.window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
    else a.window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
  }
}
