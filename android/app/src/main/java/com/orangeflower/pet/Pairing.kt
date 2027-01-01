package com.orangeflower.pet

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities

/**
 * Each look can bring its own character card and voice. The built-in looks start with a matching pair
 * (Claude: 华燕; Claudette: Melo; Claurie: a voice of her own; each with her own card). Whatever card and voice were in use
 * when leaving a look are remembered and come back with it, so they can still be changed freely.
 */
object Pairing {
    private val defaults = mapOf(
        Skins.DEFAULT to (CardStore.BUILTIN_ID to VoicePacks.BUILTIN),
        Skins.CLAUDETTE to (CardStore.CLAUDETTE_ID to DefaultVoices.MELO),
        Skins.CLAURIE to (CardStore.CLAURIE_ID to VoicePacks.CLAURIE),
    )

    private fun prefs(c: Context) = c.getSharedPreferences("pet", Context.MODE_PRIVATE)

    fun enabled(c: Context) = prefs(c).getBoolean("pair_looks", true)
    fun setEnabled(c: Context, on: Boolean) = prefs(c).edit().putBoolean("pair_looks", on).apply()

    /** What changed with a look switch. [waitingFor] is a paired voice that is not downloaded yet. */
    class Outcome(val card: Card? = null, val voice: VoicePack? = null, val waitingFor: VoicePack? = null) {
        val changed get() = card != null || voice != null || waitingFor != null
    }

    /** Voice a look wants but which is still downloading; it is switched to once installed. */
    private fun pending(c: Context) = prefs(c).getString("pair_voice_pending", null)
    fun clearPending(c: Context) = prefs(c).edit().remove("pair_voice_pending").apply()

    /** Makes [to] the current look and, with pairing on, brings its card and voice along. */
    fun switchLook(c: Context, to: Skin): Outcome {
        val from = Skins.active(c)
        Skins.setActive(c, to.id)
        if (!enabled(c) || from.id == to.id) return Outcome()
        val p = prefs(c)
        // remember what the old look was using (a voice still downloading counts as chosen)
        p.edit().putString("pair_card_${from.id}", CardStore.active(c).id)
            .putString("pair_voice_${from.id}", pending(c) ?: VoiceSettings.packId(c))
            .remove("pair_voice_pending")
            .apply()

        val cardId = p.getString("pair_card_${to.id}", null) ?: defaults[to.id]?.first
        val voiceId = p.getString("pair_voice_${to.id}", null) ?: defaults[to.id]?.second
        var card: Card? = null
        val target = cardId?.let { id -> CardStore.all(c).firstOrNull { it.id == id } }
        if (target != null && target.id != CardStore.active(c).id) {
            CardStore.setActive(c, target.id)
            card = target
        }
        var voice: VoicePack? = null
        var waiting: VoicePack? = null
        val pack = voiceId?.let { VoicePacks.find(c, it) }
        if (pack != null && pack.kind != VoiceKind.ASR) {
            if (VoicePacks.isInstalled(c, pack)) {
                if (pack.id != VoiceSettings.packId(c)) {
                    VoiceSettings.setPack(c, pack.id)
                    voice = pack
                }
            } else {
                p.edit().putString("pair_voice_pending", pack.id).apply()
                waiting = pack
            }
        }
        return Outcome(card, voice, waiting)
    }

    /** A voice finished installing: switch to it if the current look was waiting for it. Returns whether it did. */
    fun onInstalled(c: Context, packId: String): Boolean {
        if (pending(c) != packId) return false
        clearPending(c)
        VoiceSettings.setPack(c, packId)
        return true
    }
}

/**
 * Voices fetched by themselves after installing: 华燕 ships inside the app; Melo (Claudette's voice)
 * is downloaded once, by itself on Wi-Fi, and after asking on mobile data.
 */
object DefaultVoices {
    const val MELO = "melo"
    private const val RETRY_MS = 30 * 60 * 1000L

    private fun prefs(c: Context) = c.getSharedPreferences("pet", Context.MODE_PRIVATE)

    /** Starts the Melo download when it is due; calls [askOnMobileData] instead when only mobile data is around. */
    fun check(c: Context, askOnMobileData: (VoicePack) -> Unit) {
        val pack = VoicePacks.find(c, MELO) ?: return
        val p = prefs(c)
        if (VoicePacks.isInstalled(c, pack) || p.getBoolean("auto_melo_off", false)) return
        val st = VoiceDownloads.state(MELO)
        if (st is VoiceDownloads.State.Queued || st is VoiceDownloads.State.Running) return
        if (System.currentTimeMillis() - p.getLong("auto_melo_at", 0L) < RETRY_MS) return
        when (network(c)) {
            Net.NONE -> return
            Net.FREE -> start(c)
            Net.METERED -> if (!p.getBoolean("auto_melo_wait_wifi", false)) askOnMobileData(pack)
        }
    }

    fun start(c: Context) {
        prefs(c).edit().putLong("auto_melo_at", System.currentTimeMillis()).apply()
        try {
            VoiceDownloadService.start(c, MELO)
        } catch (e: Exception) {
            Diagnostics.note(c, "Melo 自动下载没能开始：${e.message}")
        }
    }

    fun waitForWifi(c: Context) = prefs(c).edit().putBoolean("auto_melo_wait_wifi", true).apply()
    fun decline(c: Context) = prefs(c).edit().putBoolean("auto_melo_off", true).apply()

    private enum class Net { NONE, FREE, METERED }

    private fun network(c: Context): Net {
        val cm = c.getSystemService(ConnectivityManager::class.java) ?: return Net.NONE
        val caps = cm.getNetworkCapabilities(cm.activeNetwork ?: return Net.NONE) ?: return Net.NONE
        if (!caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)) return Net.NONE
        return if (cm.isActiveNetworkMetered) Net.METERED else Net.FREE
    }
}
