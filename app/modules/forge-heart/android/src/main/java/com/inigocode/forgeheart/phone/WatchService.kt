package com.inigocode.forgeheart.phone

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import android.os.SystemClock
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Waits for the PC's queue while the app is closed, and says so when it's done. It says how many, never what they show or what was
 * asked for, because it can be read on a locked phone. It ends by itself. */
class WatchService : Service() {
  private class Task(val urls: List<String>, val key: String, val ids: List<String>)

  private var thread: Thread? = null
  private var lock: PowerManager.WakeLock? = null
  @Volatile private var over = false

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    // Android wants this first, even when the app was opened again in the meantime.
    val type = if (Build.VERSION.SDK_INT >= 29) ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC else 0
    val shown = runCatching {
      if (Build.VERSION.SDK_INT >= 29) startForeground(MAKING, making(0), type) else startForeground(MAKING, making(0))
    }.isSuccess
    val now = task
    if (!shown || now == null) {
      end()
      return START_NOT_STICKY
    }
    if (thread == null) {
      running = this
      lock = (getSystemService(POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "ForgeHeart:queue").apply { acquire(LONGEST) }
      thread = Thread({ follow(now) }, "queue").apply { start() }
    }
    return START_NOT_STICKY
  }

  // Android's own limit for one day.
  override fun onTimeout(startId: Int, fgsType: Int) = end()

  override fun onDestroy() {
    over = true
    thread?.interrupt()
    lock?.let { if (it.isHeld) it.release() }
    if (running === this) running = null
    super.onDestroy()
  }

  private fun end() {
    over = true
    if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE)
    stopSelf()
  }

  private fun follow(task: Task) {
    val ids = LinkedHashSet(task.ids)
    var urls = task.urls
    var rev = ""
    val began = SystemClock.elapsedRealtime()
    var heard = began
    var moving = began
    var shown = -1
    try {
      while (!over) {
        val at = SystemClock.elapsedRealtime()
        val got = urls.firstNotNullOfOrNull { url -> ask(url, task.key, rev, ids)?.let { url to it } }
        if (over) return
        if (got == null) {
          if (at - heard > PATIENCE) return finish("Your PC stopped answering", "Open Forge Heart to look again.")
          Thread.sleep(8000)
          continue
        }
        heard = SystemClock.elapsedRealtime()
        urls = listOf(got.first) + urls.filter { it != got.first }
        val r = got.second
        rev = r.optString("rev")
        val left = r.optJSONArray("ids")
        val n = left?.length() ?: 0
        for (k in 0 until n) ids.add(left!!.getString(k))
        if (n == 0) return done(r.optInt("ready"), r.optInt("failed"))
        if (!r.optBoolean("held")) moving = heard
        if (heard - moving > PATIENCE) return finish("The queue is waiting", "Open Forge Heart to see why.")
        if (heard - began > LONGEST) return finish("The queue is still going", "Open Forge Heart to see how far it is.")
        if (n != shown) {
          shown = n
          notes(this).notify(MAKING, making(n))
        }
        // It answers late by itself when nothing changes. Quick answers are spaced out here.
        Thread.sleep(maxOf(0L, 1500 - (SystemClock.elapsedRealtime() - at)))
      }
    } catch (e: InterruptedException) {
      // The app is open again.
    } catch (e: Exception) {
      Log.w("ForgeHeart", "Waiting for the queue ended: ${e.javaClass.simpleName}")
      end()
    }
  }

  private fun ask(url: String, key: String, rev: String, ids: Set<String>): JSONObject? {
    var c: HttpURLConnection? = null
    return try {
      val of = URLEncoder.encode(ids.toList().takeLast(150).joinToString(","), "UTF-8")
      c = URL("$url/fh/watch?wait=25&rev=${URLEncoder.encode(rev, "UTF-8")}&of=$of").openConnection() as HttpURLConnection
      c.connectTimeout = 6000
      c.readTimeout = 40000
      c.instanceFollowRedirects = false
      c.setRequestProperty("Authorization", "Bearer $key")
      if (c.responseCode == 200) JSONObject(c.inputStream.bufferedReader().use { it.readText() }) else null
    } catch (e: InterruptedException) {
      throw e
    } catch (e: Exception) {
      null
    } finally {
      c?.disconnect()
    }
  }

  private fun done(ready: Int, failed: Int) {
    val wrong = if (failed == 1) "One went wrong. Open Forge Heart to see why." else "$failed went wrong. Open Forge Heart to see why."
    when {
      ready == 0 && failed == 0 -> end() // stopped or cleared by hand, so there is nothing to tell
      ready == 0 -> finish(if (failed == 1) "Your picture went wrong" else "Your pictures went wrong", "Open Forge Heart to see why.")
      else -> finish(if (ready == 1) "Your picture is ready" else "$ready pictures are ready", if (failed == 0) "Touch to see ${if (ready == 1) "it" else "them"}." else wrong)
    }
  }

  private fun finish(title: String, text: String) {
    if (over) return
    end()
    notes(this).notify(READY, note(this, ALERTS, title, text).setAutoCancel(true).setCategory(NotificationCompat.CATEGORY_STATUS).build())
  }

  private fun making(n: Int): Notification =
    note(this, QUIET, if (n > 1) "Making your pictures" else "Making your picture", if (n > 1) "$n to go" else null)
      .setOngoing(true).setOnlyAlertOnce(true).setCategory(NotificationCompat.CATEGORY_PROGRESS).setProgress(0, 0, true).build()

  companion object {
    private const val MAKING = 7101
    private const val READY = 7102
    private const val QUIET = "making"
    private const val ALERTS = "ready"
    private const val PATIENCE = 5 * 60_000L
    private const val LONGEST = 5 * 3_600_000L

    @Volatile private var task: Task? = null
    @Volatile private var running: WatchService? = null

    fun start(c: Context, urls: List<String>, key: String, ids: List<String>): Boolean {
      notes(c).cancel(READY)
      if (urls.isEmpty() || ids.isEmpty() || running != null) return false
      task = Task(urls, key, ids)
      return runCatching { ContextCompat.startForegroundService(c, Intent(c, WatchService::class.java)) }.isSuccess
    }

    fun stop(c: Context) {
      task = null // one that is only just starting sees this and ends
      running?.end()
      running = null
      notes(c).cancel(READY)
    }

    private fun notes(c: Context): NotificationManager {
      val m = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
      if (Build.VERSION.SDK_INT >= 26) {
        m.createNotificationChannel(NotificationChannel(ALERTS, "Pictures that are ready", NotificationManager.IMPORTANCE_DEFAULT))
        m.createNotificationChannel(NotificationChannel(QUIET, "While they’re being made", NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) })
      }
      return m
    }

    private fun note(c: Context, channel: String, title: String, text: String?): NotificationCompat.Builder {
      notes(c)
      val open = c.packageManager.getLaunchIntentForPackage(c.packageName)
      return NotificationCompat.Builder(c, channel).setSmallIcon(R.drawable.forge_heart_note).setColor(0xFF24394A.toInt()).setContentTitle(title).setContentText(text)
        .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
        .setContentIntent(open?.let { PendingIntent.getActivity(c, 0, it, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT) })
    }
  }
}
