package com.hextrak.core

import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.sin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ImportTest {
    private val out = File(System.getProperty("hextrak.out") ?: "build/host").also { it.mkdirs() }
    private val lib = File(System.getProperty("hextrak.native") ?: "build/host/libhextrak_host.so")

    /** Writes a sine test file in the given PCM format (bits 16/24 int, 32 = float). */
    private fun writeWav(f: File, sr: Int, ch: Int, bits: Int, hz: Double, secs: Double, amp: Double) {
        val frames = (sr * secs).toInt()
        val bps = bits / 8
        val bb = ByteBuffer.allocate(44 + frames * ch * bps).order(ByteOrder.LITTLE_ENDIAN)
        bb.put("RIFF".toByteArray()); bb.putInt(36 + frames * ch * bps); bb.put("WAVE".toByteArray())
        bb.put("fmt ".toByteArray()); bb.putInt(16); bb.putShort(if (bits == 32) 3 else 1); bb.putShort(ch.toShort())
        bb.putInt(sr); bb.putInt(sr * ch * bps); bb.putShort((ch * bps).toShort()); bb.putShort(bits.toShort())
        bb.put("data".toByteArray()); bb.putInt(frames * ch * bps)
        for (i in 0 until frames) {
            val v = amp * sin(2 * PI * hz * i / sr)
            for (c in 0 until ch) when (bits) {
                16 -> bb.putShort((v * 32767).toInt().toShort())
                24 -> { val x = (v * 8388607).toInt(); bb.put(x.toByte()); bb.put((x shr 8).toByte()); bb.put((x shr 16).toByte()) }
                else -> bb.putFloat(v.toFloat())
            }
        }
        f.parentFile.mkdirs()
        f.writeBytes(bb.array())
    }

    private fun pcm(f: File): DoubleArray {
        val raf = RandomAccessFile(f, "r"); val b = ByteArray((raf.length() - 44).toInt()); raf.seek(44); raf.readFully(b); raf.close()
        return DoubleArray(b.size / 4) { ((b[it * 4 + 1].toInt() shl 8) or (b[it * 4].toInt() and 0xFF)).toShort() / 32768.0 } // left channel
    }

    @Test
    fun importPlayAndReuse() {
        if (!HostTest.loadNative(lib)) return
        val plat = MemPlatform()
        plat.importRoot = File(out, "import").also { it.deleteRecursively(); it.mkdirs() }
        writeWav(File(plat.importRoot, "Breaks/amen_like_44k.wav"), 44100, 1, 16, 440.0, 1.0, 0.5)
        writeWav(File(plat.importRoot, "tone24_stereo.wav"), 48000, 2, 24, 1000.0, 0.5, 0.25)
        writeWav(File(plat.importRoot, "float32.wav"), 22050, 2, 32, 220.0, 2.0, 0.7)
        File(plat.importRoot, "song.mp3").writeBytes(ByteArray(100))

        val app = Tracker(NativeAudio, plat)
        app.newSong()
        val g = Grid()
        fun tap(b: Btn) { app.press(b); app.release(b); app.update(System.currentTimeMillis()) }
        // browser rows: [Breaks], float32.wav, song.mp3, tone24_stereo.wav
        fun pick(i: Int) { repeat(6) { tap(Btn.UP) }; repeat(i) { tap(Btn.DOWN) } }

        // browse: root shows the folder first, then files
        app.browserScreen.open(-1)
        app.render(g)
        Shots.save(g, File(out, "screen_import_browser.png"))
        assertEquals("IMPORT", app.screen.name)
        tap(Btn.A) // open [Breaks]
        tap(Btn.A) // import amen_like_44k.wav as new instrument
        assertEquals("INSTRUMENT", app.screen.name, "import jumps to the new instrument (status: ${app.status})")
        val i1 = app.viewInstr
        val ins = app.song.instruments[i1]
        assertEquals(K.ENG_SAMPLE, ins.engine)
        assertEquals("AMEN_LIK", ins.name)
        val slot1 = ins.p[K.SM_SLOT]
        val info = IntArray(2); NativeAudio.sampleInfo(slot1, info)
        assertEquals(44100, info[0]); assertEquals(44100, info[1])
        assertTrue(File(plat.samplePath(app.song.samples[slot1]!!)).exists(), "copied into the samples folder")

        // play C-4 once: 1 s of 440 Hz despite the 44.1k file in a 48k engine
        val ph = app.song.phrases[0]; ph.note[0] = 48; ph.inst[0] = i1
        app.song.chains[0].phrase[0] = 0; app.song.song[0][0] = 0
        app.song.globals[K.G_M_RAT] = 0; app.song.globals[K.G_M_MAK] = 0
        app.pushAll()
        val f = File(out, "import_play.wav")
        NativeAudio.renderWav(f.absolutePath, 10)
        val x = pcm(f)
        val active = x.indices.filter { abs(x[it]) > 0.01 }
        val durS = (active.last() - active.first()) / 48000.0
        var zc = 0
        for (i in active.first() + 1000 until active.first() + 1000 + 24000) if (x[i - 1] <= 0 && x[i] > 0) zc++
        val hz = zc * 2.0
        println("imported 44.1k sine: plays %.3fs at ~%.0f Hz".format(durS, hz))
        assertTrue(abs(durS - 1.0) < 0.02, "duration $durS")
        assertTrue(abs(hz - 440) < 6, "pitch $hz")

        // re-import into the same instrument: slot is reused, slices reset
        ins.p[K.SM_SLICES] = 4; ins.marks = intArrayOf(0, 100)
        app.browserScreen.open(i1)
        tap(Btn.B) // up to root
        pick(3)
        tap(Btn.A)
        assertEquals(slot1, app.song.instruments[i1].p[K.SM_SLOT], "slot reused")
        assertEquals(0, app.song.instruments[i1].p[K.SM_SLICES])
        NativeAudio.sampleInfo(slot1, info)
        assertEquals(24000, info[0]); assertEquals(48000, info[1])
        val ov = FloatArray(2 * 8); NativeAudio.sampleOverview(slot1, 0, info[0], ov)
        val pk = ov.maxOf { abs(it) }
        assertTrue(abs(pk - 0.25f) < 0.01f, "24-bit data read correctly (peak $pk)")

        // float WAV as new instrument, then an undecodable file reports an error and changes nothing
        app.browserScreen.open(-1)
        pick(1)
        tap(Btn.A)
        NativeAudio.sampleInfo(app.song.instruments[app.viewInstr].p[K.SM_SLOT], info)
        assertEquals(44100, info[0]); assertEquals(22050, info[1])
        val before = app.song.serialize()
        app.browserScreen.open(-1)
        pick(2)
        tap(Btn.A)
        assertTrue(app.status.contains("UNSUPPORTED"), "error shown: ${app.status}")
        assertEquals(before, app.song.serialize())

        // preview plays without touching the song
        app.browserScreen.open(-1); pick(1)
        app.press(Btn.Y); NativeAudio.process(4800); app.release(Btn.Y)
        assertEquals(before, app.song.serialize())

        // project keeps the imported samples
        val app2 = Tracker(NativeAudio, plat)
        assertTrue(app2.loadText(app.song.serialize()))
        NativeAudio.sampleInfo(slot1, info)
        assertEquals(24000, info[0])
    }
}
