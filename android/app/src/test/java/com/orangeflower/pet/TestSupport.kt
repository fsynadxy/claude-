package com.orangeflower.pet

import android.content.Context
import android.content.ContextWrapper
import android.content.SharedPreferences

/** In-memory SharedPreferences, enough for the stores under test. */
class MemPrefs : SharedPreferences {
    val map = HashMap<String, Any?>()
    override fun getAll(): MutableMap<String, *> = HashMap(map)
    override fun getString(key: String, defValue: String?) = map[key] as String? ?: defValue
    override fun getStringSet(key: String, defValues: MutableSet<String>?) = defValues
    override fun getInt(key: String, defValue: Int) = map[key] as Int? ?: defValue
    override fun getLong(key: String, defValue: Long) = map[key] as Long? ?: defValue
    override fun getFloat(key: String, defValue: Float) = map[key] as Float? ?: defValue
    override fun getBoolean(key: String, defValue: Boolean) = map[key] as Boolean? ?: defValue
    override fun contains(key: String) = map.containsKey(key)
    override fun registerOnSharedPreferenceChangeListener(l: SharedPreferences.OnSharedPreferenceChangeListener?) {}
    override fun unregisterOnSharedPreferenceChangeListener(l: SharedPreferences.OnSharedPreferenceChangeListener?) {}
    override fun edit(): SharedPreferences.Editor = object : SharedPreferences.Editor {
        val ops = mutableListOf<() -> Unit>()
        override fun putString(k: String, v: String?) = apply { ops += { map[k] = v } }
        override fun putStringSet(k: String, v: MutableSet<String>?) = apply { ops += { map[k] = v } }
        override fun putInt(k: String, v: Int) = apply { ops += { map[k] = v } }
        override fun putLong(k: String, v: Long) = apply { ops += { map[k] = v } }
        override fun putFloat(k: String, v: Float) = apply { ops += { map[k] = v } }
        override fun putBoolean(k: String, v: Boolean) = apply { ops += { map[k] = v } }
        override fun remove(k: String) = apply { ops += { map.remove(k) } }
        override fun clear() = apply { ops += { map.clear() } }
        override fun commit(): Boolean { ops.forEach { it() }; return true }
        override fun apply() { commit() }
    }
}

class FakeContext(private val files: java.io.File? = null) : ContextWrapper(null) {
    val prefs = HashMap<String, MemPrefs>()
    override fun getFilesDir(): java.io.File = files ?: error("no files dir in this test")
    override fun getApplicationContext(): Context = this
    override fun getSharedPreferences(name: String, mode: Int): SharedPreferences = prefs.getOrPut(name) { MemPrefs() }
}


/**
 * A pretend OpenAI-style chat server on localhost: answers every request with [reply] (or an error
 * [status]), and keeps each request body.
 */
class FakeModelServer {
    private val server = java.net.ServerSocket(0, 10, java.net.InetAddress.getLoopbackAddress())
    val requests = java.util.Collections.synchronizedList(mutableListOf<org.json.JSONObject>())
    @Volatile var reply = ""
    @Volatile var status = 200
    @Volatile var finish = "stop"
    val base get() = "http://127.0.0.1:${server.localPort}/v1"

    init {
        Thread {
            while (!server.isClosed) {
                val sock = try { server.accept() } catch (e: Exception) { break }
                sock.use {
                    val input = it.getInputStream().buffered()
                    fun line(): String {
                        val sb = StringBuilder()
                        while (true) { val b = input.read(); if (b < 0 || b == '\n'.code) break; if (b != '\r'.code) sb.append(b.toChar()) }
                        return sb.toString()
                    }
                    line()
                    val headers = HashMap<String, String>()
                    while (true) { val l = line(); if (l.isEmpty()) break; headers[l.substringBefore(':').trim().lowercase()] = l.substringAfter(':').trim() }
                    val body = ByteArray(headers["content-length"]?.toInt() ?: 0)
                    var read = 0
                    while (read < body.size) { val n = input.read(body, read, body.size - read); if (n < 0) break; read += n }
                    requests += org.json.JSONObject(String(body, Charsets.UTF_8))
                    val out = (if (status == 200) org.json.JSONObject().put("choices", org.json.JSONArray().put(org.json.JSONObject()
                        .put("finish_reason", finish)
                        .put("message", org.json.JSONObject().put("role", "assistant").put("content", reply))))
                    else org.json.JSONObject().put("error", org.json.JSONObject().put("message", "server trouble"))).toString().toByteArray()
                    it.getOutputStream().apply {
                        write("HTTP/1.1 $status X\r\nContent-Type: application/json\r\nContent-Length: ${out.size}\r\nConnection: close\r\n\r\n".toByteArray())
                        write(out); flush()
                    }
                }
            }
        }.apply { isDaemon = true; start() }
    }

    fun close() = server.close()

    /** The messages of request [i], as (role, content) pairs; content parts are joined. */
    fun messages(i: Int): List<Pair<String, String>> {
        val arr = requests[i].getJSONArray("messages")
        return (0 until arr.length()).map { k ->
            val o = arr.getJSONObject(k)
            val c = o.get("content")
            o.getString("role") to if (c is org.json.JSONArray) (0 until c.length()).joinToString("") { c.getJSONObject(it).optString("text") } else c.toString()
        }
    }
}

/** Runs the main looper until [done] says so (requests finish on a pool thread, then post back). */
fun waitFor(done: () -> Boolean) {
    for (i in 0 until 400) {
        org.robolectric.Shadows.shadowOf(android.os.Looper.getMainLooper()).idle()
        if (done()) return
        Thread.sleep(25)
    }
    error("timed out")
}
