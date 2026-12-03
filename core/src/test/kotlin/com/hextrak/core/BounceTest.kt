package com.hextrak.core

import java.io.File
import java.io.RandomAccessFile
import kotlin.math.sqrt
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class BounceTest {
    private val out = File(System.getProperty("hextrak.out") ?: "build/host").also { it.mkdirs() }
    private val lib = File(System.getProperty("hextrak.native") ?: "build/host/libhextrak_host.so")

    private fun pcm(f: File): DoubleArray {
        val raf = RandomAccessFile(f, "r"); val b = ByteArray((raf.length() - 44).toInt()); raf.seek(44); raf.readFully(b); raf.close()
        return DoubleArray(b.size / 2) { ((b[it * 2 + 1].toInt() shl 8) or (b[it * 2].toInt() and 0xFF)).toShort() / 32768.0 }
    }
    private fun rms(x: DoubleArray, a: Int, e: Int): Double { var s = 0.0; for (i in a until e) s += x[i] * x[i]; return sqrt(s / (e - a)) }

    private fun soloRender(app: Tracker, t: Int, name: String): DoubleArray {
        for (d in 0 until K.TRACKS) { app.song.tracks[d][K.T_SOLO] = if (d == t) 1 else 0; app.pushTrack(d) }
        val f = File(out, name)
        NativeAudio.renderWav(f.absolutePath, 60)
        return pcm(f)
    }

    @Test
    fun bounceInPlaceSoundsTheSame() {
        if (!HostTest.loadNative(lib)) return
        val plat = MemPlatform()
        val app = Tracker(NativeAudio, plat)
        val report = StringBuilder()
        val errs = ArrayList<Double>()
        for (t in (System.getProperty("bt") ?: "0,3,4,6").split(",").map { it.toInt() }) { // kick, acid (sidechained), pad (sidechained), pluck (insert chorus)
            app.loadDemo()
            app.songRow = 1
            val before = soloRender(app, t, "inplace_before_t${t + 1}.wav")
            app.bounceInPlace(t)
            report.append("[${app.status}] ")
            val ins = app.song.instruments[app.viewInstr]
            assertEquals(K.ENG_SAMPLE, ins.engine, "bounce instrument created")
            assertEquals(16, ins.marks.size, "one slice per phrase in the 4-row x 4-phrase demo block")
            for (r in 0 until 4) {
                val c = app.song.song[t][r]
                if (c >= 0) assertEquals(4, app.song.chainLen(c))
            }
            val after = soloRender(app, t, "inplace_after_t${t + 1}.wav")
            // compare the body (skip first second: the folded loop tail lives there; skip end: render tails differ)
            val a = 48000 * 2
            val e = minOf(before.size, after.size) - 48000 * 2 * 3
            val diff = DoubleArray(e) { if (it < a) 0.0 else before[it] - after[it] }
            val err = rms(diff, a, e) / rms(before, a, e)
            report.append("T${t + 1}: rms=%.4f/%.4f relErr=%.4f  ".format(rms(before, a, e), rms(after, a, e), err))
            errs += err
            app.undoBounce(t)
        }
        println("bounce in place: $report")
        errs.forEachIndexed { i, e -> assertTrue(e < 0.02, "case $i bounce differs from original (rel err $e)") }
    }

    @Test
    fun chopTransientsAndSaveLoad() {
        if (!HostTest.loadNative(lib)) return
        val plat = MemPlatform()
        val app = Tracker(NativeAudio, plat)
        app.loadDemo()
        app.songRow = 0
        app.bounceInPlace(0) // kick: 16 bars, 4 hits per bar (+ a fill)
        println("chop test bounce: ${app.status}")
        val bnc = app.viewInstr
        val slot = app.song.instruments[bnc].p[K.SM_SLOT]
        // a second instrument on the same audio, chopped at transients
        val chop = app.song.freeInstr()
        app.song.instruments[chop].copyFrom(app.song.instruments[bnc])
        app.song.instruments[chop].name = "BREAK"
        val buf = IntArray(K.MAX_MARKS)
        val n = app.audio.detectTransients(slot, 0x80, buf)
        println("transients found: $n")
        assertTrue(n in 60..80, "~66 kick hits detected, got $n")
        app.song.instruments[chop].marks = buf.copyOf(n)
        app.pushInstr(chop)
        assertTrue(app.chopToPhrase(chop))
        val ch = app.song.chains[app.viewChain]
        val notes = (0 until K.STEPS).filter { ch.phrase[it] >= 0 }.sumOf { k -> app.song.phrases[ch.phrase[k]].note.count { it >= 0 } }
        assertTrue(notes >= 60, "chopped phrase holds the slices ($notes)")
        // first phrase: hits on beats -> slices at steps 0,4,8,12
        val p0 = app.song.phrases[ch.phrase[0]]
        assertEquals(listOf(0, 4, 8, 12), (0 until 16).filter { p0.note[it] >= 0 })
        // play the chopped chain solo: must be audible
        app.song.song[1][0] = app.viewChain; app.pushSongCell(0, 1)
        // save + reload restores samples and markers
        val text = app.song.serialize()
        assertTrue(text.contains("\nW $slot "), "sample reference saved")
        val app2 = Tracker(NativeAudio, plat)
        assertTrue(app2.loadText(text))
        assertEquals(n, app2.song.instruments[chop].marks.size)
        val info = IntArray(2); NativeAudio.sampleInfo(slot, info)
        assertTrue(info[0] > 48000 * 30, "sample reloaded from disk (${info[0]} frames)")
        // editor screenshot
        val g = Grid()
        app2.viewInstr = chop
        app2.switchTo(app2.sampleScreen)
        repeat(4) { app2.press(Btn.R2); app2.release(Btn.R2) }
        repeat(3) { app2.press(Btn.RIGHT); app2.release(Btn.RIGHT) }
        app2.update(1000); app2.render(g); Shots.save(g, File(out, "screen_sample_editor.png"))
        app2.switchTo(app2.trackScreen); app2.curTrack = 0
        app2.update(2000); app2.render(g); Shots.save(g, File(out, "screen_track_bounce.png"))
    }
}
