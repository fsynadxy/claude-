package com.orangeflower.pet

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.net.Uri
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.util.UUID
import java.util.zip.ZipInputStream
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * A look for the pet: a set of frames named "<anim>_NN" on a shared 640x800 canvas with the feet
 * on the line 780 px down. Built-in skins live in assets; imported ones in files/skins/<id>.
 */
class Skin(
    val id: String,
    val name: String,
    val blurb: String,
    /** Asset folder for built-in skins, or null for imported ones (then [dir] is used). */
    val assetDir: String?,
    val dir: File?,
    /** Whether she carries a book (some idle lines mention it). */
    val book: Boolean,
    /** Full illustration in assets, shown from the look screen. */
    val art: String? = null,
    /** Asset folder of the earlier drawing of this look, when it was redrawn (see [Skins.setClassic]). */
    val classicDir: String? = null,
) {
    val builtin get() = assetDir != null

    fun open(c: Context, name: String): InputStream? = try {
        if (assetDir != null) c.assets.open("$assetDir/$name") else File(dir, name).takeIf { it.exists() }?.inputStream()
    } catch (e: IOException) {
        null
    }

    /** Frame file for "<anim>_NN": .webp for built-ins, .png or .webp for imported skins. */
    fun frameStream(c: Context, frame: String): InputStream? =
        open(c, "$frame.webp") ?: if (assetDir == null) open(c, "$frame.png") else null
}

object Skins {
    const val DEFAULT = "clau"
    const val CLAUDETTE = "whitedress"
    const val CLAURIE = "claurie"

    /** Every animation the pet uses, with what it is for (also shown in the import tutorial). */
    val ANIMS: List<Pair<String, String>> = listOf(
        "idle" to "站着待机（必需）", "blink" to "眨眼", "talk" to "说话张嘴", "walk" to "走路（侧面，面朝左）",
        "drag" to "被拎起来", "fall" to "下落", "land" to "落地", "sit" to "坐下", "sleep" to "打瞌睡",
        "poke" to "被戳", "pat" to "被摸头", "read" to "发呆小动作", "tea" to "喝茶", "yawn" to "打哈欠",
        "curtsy" to "行礼", "wave" to "挥手", "think" to "思考", "happy" to "开心", "angry" to "生气",
        "shy" to "害羞", "sad" to "委屈", "dizzy" to "晕", "bored" to "无聊", "hair" to "整理头发",
        "climb" to "爬墙（侧面，面朝左）", "fly" to "起飞", "hang" to "挂在屏幕顶上",
    )
    private val animNames = ANIMS.map { it.first }.toSet()

    private val shipped = listOf(
        Skin(DEFAULT, "Claude", "抱着书、穿长裙的 Claude。", "skins/claude", null, book = true,
            art = "art/clau.webp", classicDir = "pet"),
        Skin(CLAUDETTE, "Claudette", "穿着轻飘飘的白色荷叶边长裙、光着脚的 Claudette。", "skins/claudette", null, book = false,
            art = "art/claudette.webp", classicDir = "skins/whitedress"),
        Skin(CLAURIE, "Claurie", "卫衣、百褶裙、球鞋，没睡醒的 Claurie。", "skins/claurie", null, book = false,
            art = "art/claurie.webp"),
    )

    private fun prefs(c: Context) = c.getSharedPreferences("pet", Context.MODE_PRIVATE)
    private fun root(c: Context) = File(c.filesDir, "skins")

    /** The looks that ship with the app, each in the drawing that was chosen for it. */
    private fun builtins(c: Context): List<Skin> = shipped.map { s ->
        if (isClassic(c, s)) Skin(s.id, s.name, s.blurb, s.classicDir, null, s.book, s.art, s.classicDir) else s
    }

    /**
     * Whether [skin] is shown in its earlier drawing. Both drawings are the same look: they share the id,
     * so her card, voice and chats stay the same whichever one is on.
     */
    fun isClassic(c: Context, skin: Skin) = skin.classicDir != null && prefs(c).getBoolean("classic_${skin.id}", false)
    fun setClassic(c: Context, skin: Skin, on: Boolean) = prefs(c).edit().putBoolean("classic_${skin.id}", on).apply()

    fun all(c: Context): List<Skin> = builtins(c) + custom(c)

    fun custom(c: Context): List<Skin> {
        val dirs = root(c).listFiles()?.filter { it.isDirectory && File(it, "manifest.json").exists() } ?: return emptyList()
        return dirs.sortedBy { it.lastModified() }.map { d ->
            val meta = try { JSONObject(File(d, "skin.json").readText()) } catch (e: Exception) { JSONObject() }
            Skin(d.name, meta.optString("name").ifBlank { "我的形象" }, meta.optString("blurb").ifBlank { "自己导入的形象。" },
                null, d, book = false)
        }
    }

    fun find(c: Context, id: String?) = all(c).firstOrNull { it.id == id }

    fun active(c: Context): Skin = find(c, prefs(c).getString("skin", DEFAULT)) ?: builtins(c)[0]
    fun setActive(c: Context, id: String) = prefs(c).edit().putString("skin", id).apply()

    fun delete(c: Context, skin: Skin) {
        if (skin.builtin) return
        skin.dir?.deleteRecursively()
        if (prefs(c).getString("skin", DEFAULT) == skin.id) setActive(c, DEFAULT)
    }

    fun rename(c: Context, skin: Skin, name: String) {
        val d = skin.dir ?: return
        val meta = try { JSONObject(File(d, "skin.json").readText()) } catch (e: Exception) { JSONObject() }
        File(d, "skin.json").writeText(meta.put("name", name.trim().take(20)).toString())
    }

    /** Frame counts from a skin's manifest.json. */
    fun counts(c: Context, skin: Skin): Map<String, Int> = try {
        val text = skin.open(c, "manifest.json")?.bufferedReader()?.use { it.readText() } ?: "{}"
        val json = JSONObject(text)
        json.keys().asSequence().associateWith { json.getInt(it) }
    } catch (e: Exception) {
        emptyMap()
    }

    // ------------------------------------------------------------------ importing

    const val CANVAS_W = 640
    const val CANVAS_H = 800
    const val FEET_Y = 780
    private const val MAX_FILES = 400
    private const val MAX_BYTES = 120L * 1024 * 1024
    private val FRAME = Regex("""^([a-z]+)_(\d{1,3})\.(png|webp|jpg|jpeg)$""", RegexOption.IGNORE_CASE)

    /** Parses "walk_03.png" into ("walk", 3); null for other names. */
    fun parseFrameName(file: String): Pair<String, Int>? {
        val m = FRAME.matchEntire(file.substringAfterLast('/')) ?: return null
        val anim = m.groupValues[1].lowercase()
        val n = m.groupValues[2].toInt()
        return if (anim in animNames && n >= 1) anim to n else null
    }

    /**
     * Imports one picture: the background is removed if it is a plain light colour, the figure is
     * scaled to stand on the shared canvas, and every animation falls back to it.
     */
    fun importImage(c: Context, uri: Uri, name: String): Skin {
        val bmp = c.contentResolver.openInputStream(uri)?.use { decodeBounded(it) } ?: throw IOException("读不出这张图片")
        val clean = if (hasTransparency(bmp)) bmp else removePlainBackground(bmp)
        val dir = newDir(c)
        try {
            val figure = cropToContent(clean) ?: throw IOException("图片里没有找到人物（整张都是背景色？）")
            save(placeStanding(figure), File(dir, "idle_01.png"))
            File(dir, "manifest.json").writeText(JSONObject().put("idle", 1).toString())
            File(dir, "skin.json").writeText(JSONObject().put("name", name.take(20)).toString())
        } catch (e: Exception) {
            dir.deleteRecursively(); throw e
        }
        return find(c, dir.name)!!
    }

    /**
     * Imports a .zip of frames named "<anim>_NN.png" (or .webp), all drawn on one canvas size.
     * Unknown files are ignored; missing animations fall back to idle. An optional skin.json
     * gives the name.
     */
    fun importZip(c: Context, uri: Uri, fallbackName: String): Skin {
        val dir = newDir(c)
        try {
            val frames = mutableMapOf<String, MutableSet<Int>>()
            var name = fallbackName
            var scale = 0f
            var offX = 0
            var offY = 0
            var files = 0
            var bytes = 0L
            val input = c.contentResolver.openInputStream(uri) ?: throw IOException("打不开这个文件")
            ZipInputStream(input.buffered()).use { zip ->
                while (true) {
                    val e = zip.nextEntry ?: break
                    if (e.isDirectory) continue
                    if (++files > MAX_FILES) throw IOException("素材包里的文件太多了（最多 $MAX_FILES 个）")
                    val base = e.name.substringAfterLast('/')
                    if (base.equals("skin.json", true)) {
                        val text = zip.readBytes().also { bytes += it.size }.toString(Charsets.UTF_8)
                        runCatching { JSONObject(text).optString("name") }.getOrNull()?.takeIf { it.isNotBlank() }?.let { name = it }
                        continue
                    }
                    val (anim, n) = parseFrameName(base) ?: continue
                    val data = zip.readBytes()
                    bytes += data.size
                    if (bytes > MAX_BYTES) throw IOException("素材包太大了（解压后超过 120 MB）")
                    val bmp = decodeBounded(data.inputStream()) ?: continue
                    if (scale == 0f) {
                        // every frame shares the first frame's canvas: fit it into 640x800, bottom-aligned
                        scale = min(CANVAS_W.toFloat() / bmp.width, CANVAS_H.toFloat() / bmp.height)
                        offX = ((CANVAS_W - bmp.width * scale) / 2).roundToInt()
                        offY = (CANVAS_H - bmp.height * scale).roundToInt()
                    }
                    val out = Bitmap.createBitmap(CANVAS_W, CANVAS_H, Bitmap.Config.ARGB_8888)
                    Canvas(out).drawBitmap(bmp, null,
                        Rect(offX, offY, offX + (bmp.width * scale).roundToInt(), offY + (bmp.height * scale).roundToInt()),
                        Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG))
                    save(out, File(dir, "%s_%02d.png".format(java.util.Locale.US, anim, n)))
                    frames.getOrPut(anim) { sortedSetOf() } += n
                }
            }
            if (frames.isEmpty()) throw IOException("没有找到命名正确的帧图片（例如 idle_01.png）")
            // renumber each animation 1..n in order, so gaps in numbering don't matter
            val manifest = JSONObject()
            for ((anim, nums) in frames) {
                nums.sorted().forEachIndexed { i, n ->
                    val from = File(dir, "%s_%02d.png".format(java.util.Locale.US, anim, n))
                    val to = File(dir, "%s_%02d.png.tmp".format(java.util.Locale.US, anim, i + 1))
                    from.renameTo(to)
                }
                dir.listFiles { f -> f.name.startsWith("${anim}_") && f.name.endsWith(".tmp") }?.forEach { it.renameTo(File(dir, it.name.removeSuffix(".tmp"))) }
                manifest.put(anim, nums.size)
            }
            if (!manifest.has("idle")) {
                // no idle: use the first frame of the first animation
                val first = frames.keys.first()
                File(dir, "${first}_01.png").copyTo(File(dir, "idle_01.png"))
                manifest.put("idle", 1)
            }
            File(dir, "manifest.json").writeText(manifest.toString())
            File(dir, "skin.json").writeText(JSONObject().put("name", name.take(20)).toString())
        } catch (e: Exception) {
            dir.deleteRecursively(); throw e
        }
        return find(c, dir.name)!!
    }

    private fun newDir(c: Context) = File(root(c), UUID.randomUUID().toString().take(8)).apply { mkdirs() }

    private fun save(b: Bitmap, f: File) = FileOutputStream(f).use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

    /** Decodes, downsampling very large pictures so the longest side stays within 2048 px. */
    private fun decodeBounded(input: InputStream): Bitmap? {
        val bytes = input.readBytes()
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, o)
        if (o.outWidth <= 0 || o.outHeight <= 0) return null
        var sample = 1
        while (max(o.outWidth, o.outHeight) / sample > 2048) sample *= 2
        val opts = BitmapFactory.Options().apply { inSampleSize = sample; inPreferredConfig = Bitmap.Config.ARGB_8888 }
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)?.let {
            if (it.config == Bitmap.Config.ARGB_8888 && it.isMutable) it else it.copy(Bitmap.Config.ARGB_8888, true)
        }
    }

    private fun hasTransparency(b: Bitmap): Boolean {
        if (!b.hasAlpha()) return false
        val w = b.width; val h = b.height
        val px = IntArray(w)
        for (y in listOf(0, h / 2, h - 1)) {
            b.getPixels(px, 0, w, 0, y, w, 1)
            if (px.any { (it ushr 24) < 250 }) return true
        }
        return false
    }

    /** Clears the background colour flooding in from the borders (works for plain white or light backgrounds). */
    fun removePlainBackground(src: Bitmap): Bitmap {
        val w = src.width; val h = src.height
        val px = IntArray(w * h)
        src.getPixels(px, 0, w, 0, 0, w, h)
        val bg = px[0]
        fun near(p: Int): Boolean {
            val dr = ((p shr 16) and 255) - ((bg shr 16) and 255)
            val dg = ((p shr 8) and 255) - ((bg shr 8) and 255)
            val db = (p and 255) - (bg and 255)
            return dr * dr + dg * dg + db * db < 30 * 30
        }
        val seen = BooleanArray(w * h)
        val stack = IntArray(w * h)
        var top = 0
        fun push(i: Int) { if (!seen[i] && near(px[i])) { seen[i] = true; stack[top++] = i } }
        for (x in 0 until w) { push(x); push((h - 1) * w + x) }
        for (y in 0 until h) { push(y * w); push(y * w + w - 1) }
        while (top > 0) {
            val i = stack[--top]
            px[i] = 0
            val x = i % w; val y = i / w
            if (x > 0) push(i - 1)
            if (x < w - 1) push(i + 1)
            if (y > 0) push(i - w)
            if (y < h - 1) push(i + w)
        }
        return Bitmap.createBitmap(px, w, h, Bitmap.Config.ARGB_8888)
    }

    private fun cropToContent(b: Bitmap): Bitmap? {
        val w = b.width; val h = b.height
        val px = IntArray(w * h)
        b.getPixels(px, 0, w, 0, 0, w, h)
        var x0 = w; var y0 = h; var x1 = -1; var y1 = -1
        for (y in 0 until h) for (x in 0 until w) {
            if ((px[y * w + x] ushr 24) > 16) {
                if (x < x0) x0 = x; if (x > x1) x1 = x
                if (y < y0) y0 = y; if (y > y1) y1 = y
            }
        }
        if (x1 < 0) return null
        return Bitmap.createBitmap(b, x0, y0, x1 - x0 + 1, y1 - y0 + 1)
    }

    /** Scales a cropped figure to the standing height and puts its feet on the baseline. */
    private fun placeStanding(fig: Bitmap): Bitmap {
        val s = min(640f / fig.height, 600f / fig.width)
        val w = (fig.width * s).roundToInt(); val h = (fig.height * s).roundToInt()
        val out = Bitmap.createBitmap(CANVAS_W, CANVAS_H, Bitmap.Config.ARGB_8888)
        val left = (CANVAS_W - w) / 2
        Canvas(out).drawBitmap(fig, null, Rect(left, FEET_Y - h, left + w, FEET_Y), Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG))
        return out
    }

    /** What to show for an animation a skin does not have (always ends at idle). */
    fun fallback(anim: String): String = when (anim) {
        "fall" -> "drag"
        "sleep" -> "sit"
        else -> "idle"
    }
}
