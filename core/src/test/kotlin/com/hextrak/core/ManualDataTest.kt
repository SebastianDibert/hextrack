package com.hextrak.core

import java.io.File
import kotlin.test.Test

/** Dumps parameter / command definitions to JSON for the PDF manual generator (tools/manual). */
class ManualDataTest {
    private fun q(s: String) = "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"") + "\""
    private fun p(d: P): String {
        val range = when (d.fmt) {
            Fmt.ENUM -> d.labels!!.joinToString(", ")
            Fmt.HEX -> "${HEX2[d.min.coerceIn(0, 255)]}-${HEX2[d.max.coerceIn(0, 255)]}"
            else -> "${d.min}..${d.max}"
        }
        return "{\"name\":${q(d.name)},\"range\":${q(range)},\"def\":${q(d.format(d.def))},\"help\":${q(d.help)}}"
    }
    private fun group(g: Group) = "{\"name\":${q(g.name)},\"params\":[${g.params.joinToString(",") { p(it) }}]}"

    @Test
    fun dump() {
        val sb = StringBuilder("{")
        sb.append("\"common\":[${Defs.COMMON.joinToString(",") { p(it) }}],")
        sb.append("\"engines\":[")
        sb.append((0 until K.NUM_ENGINES).joinToString(",") { e ->
            "{\"name\":${q(Defs.ENGINE_NAMES[e])},\"desc\":${q(Defs.ENGINE_DESC[e])},\"groups\":[${Defs.engineGroups(e).joinToString(",") { group(it) }}]," +
                "\"presets\":[${Presets.forEngine(e).joinToString(",") { q(it.name) }}]}"
        })
        sb.append("],\"drums\":[")
        sb.append(Defs.DRUM_MODELS.indices.joinToString(",") { m ->
            "{\"name\":${q(Defs.DRUM_MODELS[m])},\"labels\":[${Defs.DRUM_LABELS[m].joinToString(",") { q(it) }}],\"presets\":[${Presets.ALL.filter { it.engine == K.ENG_DRUM && it.model == m }.joinToString(",") { q(it.name) }}]}"
        })
        sb.append("],\"drumHelp\":{${Defs.DRUM_HELP.entries.joinToString(",") { "${q(it.key)}:${q(it.value)}" }}},")
        sb.append("\"fx\":[${(1 until K.NUM_FX).joinToString(",") { "{\"name\":${q(Defs.FX_NAMES[it])},\"help\":${q(Defs.FX_HELP[it])}}" }}],")
        sb.append("\"inserts\":[${Defs.INS_TYPES.indices.joinToString(",") { "{\"name\":${q(Defs.INS_TYPES[it])},\"labels\":[${Defs.INS_LABELS[it].joinToString(",") { l -> q(l) }}],\"help\":${q(Defs.INS_HELP[it])}}" }}],")
        sb.append("\"track\":[")
        sb.append(listOf(
            Group("MIX", listOf(Defs.T_VOL, Defs.T_PAN, Defs.T_WIDTH, Defs.T_SDLY, Defs.T_SREV, Defs.T_MUTE, Defs.T_SOLO)),
            Group("INSERT", listOf(Defs.T_INS, Defs.insP(0, 1), Defs.insP(1, 1), Defs.insP(2, 1), Defs.T_INS_MIX)),
            Group("EQ", Defs.T_EQ), Group("COMPRESSOR", Defs.T_COMP), Group("LIMITER", Defs.T_LIM), Group("SIDECHAIN", Defs.T_SC),
        ).joinToString(",") { group(it) })
        sb.append("],\"global\":[")
        sb.append(listOf(Group("GROOVE", listOf(Defs.G_TEMPO, Defs.G_SWING)), Group("DELAY", Defs.G_DELAY), Group("REVERB", Defs.G_REVERB),
            Group("MASTER", Defs.G_MASTER)).joinToString(",") { group(it) })
        sb.append("]}")
        val out = File(System.getProperty("hextrak.out") ?: "build/host", "manual_data.json")
        out.writeText(sb.toString())
        println("wrote ${out.absolutePath}")
    }
}
