package com.hextrak.app

import android.Manifest
import android.app.Activity
import android.content.ContentUris
import android.content.ContentValues
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import com.hextrak.core.AudioEntry
import com.hextrak.core.NativeAudio
import com.hextrak.core.Platform
import java.io.BufferedOutputStream
import java.io.File
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

class AndroidPlatform(private val act: Activity) : Platform {
    private val dir: File by lazy {
        val base = act.getExternalFilesDir(null) ?: act.filesDir
        File(base, "projects").apply { mkdirs() }
    }

    private fun clean(name: String) = name.trim().replace(Regex("[^A-Za-z0-9 _#!.-]"), "_").ifEmpty { "SONG" }

    override fun listProjects(): List<String> =
        dir.listFiles { f -> f.isFile && f.name.endsWith(".htk") }?.map { it.nameWithoutExtension }?.sorted() ?: emptyList()

    override fun saveProject(name: String, data: String): Boolean = try {
        val f = File(dir, clean(name) + ".htk")
        val tmp = File(dir, clean(name) + ".tmp")
        tmp.writeText(data)
        tmp.renameTo(f) || run { f.writeText(data); tmp.delete(); true }
    } catch (e: Exception) { false }

    override fun loadProject(name: String): String? = try {
        File(dir, clean(name) + ".htk").takeIf { it.exists() }?.readText()
    } catch (e: Exception) { null }

    override fun deleteProject(name: String): Boolean = File(dir, clean(name) + ".htk").delete()

    override fun renderWav(name: String, onDone: (String) -> Unit) {
        Thread {
            val msg = try {
                val tmp = File(act.cacheDir, "render.wav")
                val secs = NativeAudio.renderWav(tmp.absolutePath, 20 * 60)
                if (secs < 0) "RENDER FAILED" else "SAVED ${export(tmp, clean(name))} (${secs}s)"
            } catch (e: Exception) {
                "RENDER FAILED: ${e.message}"
            }
            act.runOnUiThread { onDone(msg.take(40)) }
        }.apply { setName("hextrak-render") }.start()
    }

    /** Copies the rendered file into the shared Music folder; falls back to app storage. */
    private fun export(tmp: File, name: String): String {
        if (Build.VERSION.SDK_INT >= 29) {
            try {
                val resolver = act.contentResolver
                val values = ContentValues().apply {
                    put(MediaStore.Audio.Media.DISPLAY_NAME, "$name.wav")
                    put(MediaStore.Audio.Media.MIME_TYPE, "audio/wav")
                    put(MediaStore.Audio.Media.RELATIVE_PATH, Environment.DIRECTORY_MUSIC + "/Hextrak")
                    put(MediaStore.Audio.Media.IS_PENDING, 1)
                }
                val uri = resolver.insert(MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), values)
                if (uri != null) {
                    resolver.openOutputStream(uri)?.use { out -> tmp.inputStream().use { it.copyTo(out) } }
                    values.clear()
                    values.put(MediaStore.Audio.Media.IS_PENDING, 0)
                    resolver.update(uri, values, null, null)
                    tmp.delete()
                    return "Music/Hextrak/$name.wav"
                }
            } catch (_: Exception) { }
        }
        val outDir = File(act.getExternalFilesDir(null) ?: act.filesDir, "renders").apply { mkdirs() }
        val f = File(outDir, "$name.wav")
        tmp.copyTo(f, overwrite = true)
        tmp.delete()
        return "renders/$name.wav"
    }

    override fun exit() { act.finishAndRemoveTask() }

    private val sampleDir: File by lazy {
        val base = act.getExternalFilesDir(null) ?: act.filesDir
        File(base, "samples").apply { mkdirs() }
    }

    override fun samplePath(name: String): String = File(sampleDir, clean(name) + ".wav").absolutePath

    override fun background(work: () -> Unit, done: () -> Unit) {
        Thread {
            try { work() } finally { act.runOnUiThread { done() } }
        }.apply { setName("hextrak-work") }.start()
    }

    // ================================================================== sample import
    private val audioExt = setOf("wav", "mp3", "flac", "ogg", "oga", "opus", "m4a", "aac", "aif", "aiff", "3gp", "mp4", "webm")
    private val importDir: File by lazy {
        File(act.getExternalFilesDir(null) ?: act.filesDir, "import").apply { mkdirs() }
    }
    private val audioPerm = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_AUDIO else Manifest.permission.READ_EXTERNAL_STORAGE
    private fun hasAudioPerm() = act.checkSelfPermission(audioPerm) == PackageManager.PERMISSION_GRANTED

    override fun requestAudioPermission() { act.requestPermissions(arrayOf(audioPerm), PERM_REQUEST) }

    override fun previewPath(): String = File(act.cacheDir, "preview.wav").absolutePath

    private class Media(val id: Long, val name: String, val rel: String, val durMs: Long, val size: Long)
    private var mediaCache: List<Media> = emptyList()

    private fun queryMedia(): List<Media> {
        if (!hasAudioPerm()) return emptyList()
        val out = ArrayList<Media>()
        val cols = arrayOf(MediaStore.Audio.Media._ID, MediaStore.Audio.Media.DISPLAY_NAME, MediaStore.Audio.Media.RELATIVE_PATH,
            MediaStore.Audio.Media.DURATION, MediaStore.Audio.Media.SIZE)
        try {
            act.contentResolver.query(MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL), cols, null, null, null)?.use { c ->
                while (c.moveToNext()) {
                    val name = c.getString(1) ?: continue
                    if (name.substringAfterLast('.', "").lowercase() !in audioExt) continue
                    out += Media(c.getLong(0), name, c.getString(2) ?: "", c.getLong(3), c.getLong(4))
                }
            }
        } catch (_: Exception) { }
        return out
    }

    override fun browseAudio(dirId: String?): List<AudioEntry> {
        val dirs = ArrayList<AudioEntry>()
        val files = ArrayList<AudioEntry>()
        when {
            dirId == null -> {
                mediaCache = queryMedia()
                if (!hasAudioPerm()) dirs += AudioEntry("ALLOW ACCESS TO MUSIC / AUDIO FILES", "perm", false)
                dirs += AudioEntry("HEXTRAK IMPORT FOLDER", "file:" + importDir.absolutePath, true)
                mediaCache.map { it.rel.substringBefore('/') }.filter { it.isNotEmpty() }.distinct().sortedBy { it.lowercase() }
                    .forEach { dirs += AudioEntry(it, "ms:$it/", true) }
                mediaCache.filter { it.rel.isEmpty() }.forEach { files += AudioEntry(it.name, "msf:${it.id}", false, it.durMs, it.size) }
            }
            dirId.startsWith("ms:") -> {
                val prefix = dirId.removePrefix("ms:")
                mediaCache.filter { it.rel.startsWith(prefix) && it.rel.length > prefix.length }
                    .map { it.rel.removePrefix(prefix).substringBefore('/') }.distinct().sortedBy { it.lowercase() }
                    .forEach { dirs += AudioEntry(it, "ms:$prefix$it/", true) }
                mediaCache.filter { it.rel == prefix }.sortedBy { it.name.lowercase() }
                    .forEach { files += AudioEntry(it.name, "msf:${it.id}", false, it.durMs, it.size) }
            }
            dirId.startsWith("file:") -> {
                val d = File(dirId.removePrefix("file:"))
                d.listFiles()?.sortedBy { it.name.lowercase() }?.forEach { f ->
                    if (f.isDirectory) dirs += AudioEntry(f.name, "file:" + f.absolutePath, true)
                    else if (f.extension.lowercase() in audioExt) files += AudioEntry(f.name, "file:" + f.absolutePath, false, 0, f.length())
                }
            }
        }
        return dirs + files
    }

    private fun source(e: AudioEntry): Pair<Uri?, File?> = when {
        e.id.startsWith("msf:") -> ContentUris.withAppendedId(
            MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL), e.id.removePrefix("msf:").toLong()) to null
        e.id.startsWith("file:") -> null to File(e.id.removePrefix("file:"))
        else -> null to null
    }

    override fun importAudio(entry: AudioEntry, outPath: String): String? {
        val (uri, file) = source(entry)
        if (uri == null && file == null) return "BAD FILE"
        val out = File(outPath)
        out.parentFile?.mkdirs()
        if (entry.name.lowercase().endsWith(".wav")) {
            // plain copy: the engine reads 8/16/24/32-bit int and 32/64-bit float WAV directly
            val input = if (uri != null) act.contentResolver.openInputStream(uri) else file!!.inputStream()
            input?.use { i -> out.outputStream().use { o -> i.copyTo(o) } } ?: return "CANNOT OPEN FILE"
            if (wavSupported(out)) return null
        }
        return decode(uri, file, out)
    }

    /** True if this WAV is a format the native loader understands. */
    private fun wavSupported(f: File): Boolean = try {
        RandomAccessFile(f, "r").use { r ->
            val h = ByteArray(12); r.readFully(h)
            if (String(h, 0, 4) != "RIFF" || String(h, 8, 4) != "WAVE") return false
            var ok = false
            val hdr = ByteArray(8)
            while (r.filePointer + 8 <= r.length()) {
                r.readFully(hdr)
                val id = String(hdr, 0, 4)
                val len = ByteBuffer.wrap(hdr, 4, 4).order(ByteOrder.LITTLE_ENDIAN).int.toLong() and 0xFFFFFFFFL
                if (id == "fmt ") {
                    val fmt = ByteArray(minOf(len, 40L).toInt()); r.readFully(fmt)
                    val bb = ByteBuffer.wrap(fmt).order(ByteOrder.LITTLE_ENDIAN)
                    var code = bb.getShort(0).toInt() and 0xFFFF
                    val bits = bb.getShort(14).toInt() and 0xFFFF
                    if (code == 0xFFFE && fmt.size >= 26) code = bb.getShort(24).toInt() and 0xFFFF
                    ok = (code == 1 && bits in intArrayOf(8, 16, 24, 32)) || (code == 3 && (bits == 32 || bits == 64))
                    r.seek(r.filePointer + len - fmt.size + (len and 1))
                } else if (id == "data") return ok
                else r.seek(r.filePointer + len + (len and 1))
            }
            false
        }
    } catch (_: Exception) { false }

    /** Decodes any Android-supported audio format to a 32-bit float stereo WAV (max 5 minutes). */
    private fun decode(uri: Uri?, file: File?, out: File): String? {
        val ex = MediaExtractor()
        var codec: MediaCodec? = null
        try {
            if (uri != null) ex.setDataSource(act, uri, null) else ex.setDataSource(file!!.absolutePath)
            var track = -1
            for (i in 0 until ex.trackCount) {
                if (ex.getTrackFormat(i).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true) { track = i; break }
            }
            if (track < 0) return "NO AUDIO IN FILE"
            ex.selectTrack(track)
            val fmt = ex.getTrackFormat(track)
            var sr = fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE)
            var ch = fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
            var isFloat = false
            val c = MediaCodec.createDecoderByType(fmt.getString(MediaFormat.KEY_MIME)!!)
            codec = c
            c.configure(fmt, null, null, 0)
            c.start()
            val info = MediaCodec.BufferInfo()
            val os = BufferedOutputStream(FileOutputStream(out), 1 shl 16)
            os.write(ByteArray(44))
            var frames = 0L
            val maxFrames = sr * 300L
            var inDone = false
            var outDone = false
            var idle = 0
            var scratch = ByteBuffer.allocate(1 shl 16).order(ByteOrder.LITTLE_ENDIAN)
            os.use {
                while (!outDone) {
                    if (!inDone) {
                        val ii = c.dequeueInputBuffer(10000)
                        if (ii >= 0) {
                            val n = ex.readSampleData(c.getInputBuffer(ii)!!, 0)
                            if (n < 0) { c.queueInputBuffer(ii, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); inDone = true }
                            else { c.queueInputBuffer(ii, 0, n, ex.sampleTime, 0); ex.advance() }
                        }
                    }
                    val oi = c.dequeueOutputBuffer(info, 10000)
                    if (oi == MediaCodec.INFO_TRY_AGAIN_LATER) { if (inDone && ++idle > 300) outDone = true; continue }
                    idle = 0
                    if (oi == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                        val of = c.outputFormat
                        sr = of.getInteger(MediaFormat.KEY_SAMPLE_RATE)
                        ch = of.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
                        isFloat = of.containsKey(MediaFormat.KEY_PCM_ENCODING) && of.getInteger(MediaFormat.KEY_PCM_ENCODING) == AudioFormat.ENCODING_PCM_FLOAT
                    } else if (oi >= 0) {
                        val buf = c.getOutputBuffer(oi)!!.order(ByteOrder.LITTLE_ENDIAN)
                        buf.position(info.offset); buf.limit(info.offset + info.size)
                        val bps = if (isFloat) 4 else 2
                        val n = info.size / (bps * maxOf(1, ch))
                        if (scratch.capacity() < n * 8) scratch = ByteBuffer.allocate(n * 8).order(ByteOrder.LITTLE_ENDIAN)
                        scratch.clear()
                        for (f in 0 until n) {
                            if (frames >= maxFrames) break
                            val base = info.offset + f * bps * ch
                            val l = if (isFloat) buf.getFloat(base) else buf.getShort(base) / 32768f
                            val r = if (ch < 2) l else if (isFloat) buf.getFloat(base + 4) else buf.getShort(base + 2) / 32768f
                            scratch.putFloat(l); scratch.putFloat(r)
                            frames++
                        }
                        os.write(scratch.array(), 0, scratch.position())
                        c.releaseOutputBuffer(oi, false)
                        if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0 || frames >= maxFrames) outDone = true
                    }
                }
            }
            if (frames == 0L) return "COULD NOT DECODE FILE"
            writeFloatWavHeader(out, sr, frames)
            return null
        } catch (e: Exception) {
            return "UNSUPPORTED FILE"
        } finally {
            try { codec?.stop() } catch (_: Exception) { }
            codec?.release()
            ex.release()
        }
    }

    private fun writeFloatWavHeader(f: File, sr: Int, frames: Long) {
        val bytes = (frames * 8).toInt()
        val h = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN)
        h.put("RIFF".toByteArray()); h.putInt(36 + bytes); h.put("WAVE".toByteArray())
        h.put("fmt ".toByteArray()); h.putInt(16); h.putShort(3); h.putShort(2); h.putInt(sr); h.putInt(sr * 8); h.putShort(8); h.putShort(32)
        h.put("data".toByteArray()); h.putInt(bytes)
        RandomAccessFile(f, "rw").use { it.seek(0); it.write(h.array()) }
    }

    companion object { const val PERM_REQUEST = 42 }
}
