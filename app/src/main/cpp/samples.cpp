#include "samples.h"
#include "dsp.h"
#include <cstdio>
#include <cstring>
#include <cmath>

namespace ht {

SampleBank gBank;

static uint32_t rd32(const uint8_t* p) { return p[0] | (p[1] << 8) | (p[2] << 16) | ((uint32_t)p[3] << 24); }
static uint16_t rd16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }

bool loadWav(const char* path, Sample& out) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (size < 44) { fclose(f); return false; }
    std::vector<uint8_t> buf((size_t)size);
    size_t got = fread(buf.data(), 1, (size_t)size, f);
    fclose(f);
    if (got != (size_t)size || memcmp(buf.data(), "RIFF", 4) != 0 || memcmp(buf.data() + 8, "WAVE", 4) != 0) return false;
    int fmt = 0, ch = 0, bits = 0, sr = 0;
    const uint8_t* data = nullptr;
    uint32_t dataLen = 0;
    size_t pos = 12;
    while (pos + 8 <= (size_t)size) {
        const uint8_t* c = buf.data() + pos;
        uint32_t len = rd32(c + 4);
        if (memcmp(c, "fmt ", 4) == 0 && len >= 16) {
            fmt = rd16(c + 8); ch = rd16(c + 10); sr = (int)rd32(c + 12); bits = rd16(c + 22);
            if (fmt == 0xFFFE && len >= 40) fmt = rd16(c + 8 + 24); // extensible: sub-format GUID starts with the format code
        } else if (memcmp(c, "data", 4) == 0) {
            data = c + 8;
            dataLen = (uint32_t)std::min<size_t>(len, (size_t)size - pos - 8);
        }
        pos += 8 + len + (len & 1);
    }
    if (!data || ch < 1 || sr <= 0 || (fmt != 1 && fmt != 3)) return false;
    int bps = bits / 8;
    if (bps < 1 || (fmt == 3 && bits != 32 && bits != 64)) return false;
    int frames = (int)(dataLen / (uint32_t)(bps * ch));
    out.data.assign((size_t)frames * 2, 0.f);
    out.frames = frames;
    out.sr = sr;
    for (int i = 0; i < frames; i++) {
        for (int k = 0; k < 2; k++) {
            int cc = k < ch ? k : 0;
            const uint8_t* p = data + ((size_t)i * ch + cc) * bps;
            float v = 0;
            if (fmt == 3) {
                if (bits == 32) { float x; memcpy(&x, p, 4); v = x; }
                else { double x; memcpy(&x, p, 8); v = (float)x; }
            } else if (bits == 8) v = (p[0] - 128) / 128.f;
            else if (bits == 16) v = (int16_t)rd16(p) / 32768.f;
            else if (bits == 24) v = ((int32_t)((p[0] << 8) | (p[1] << 16) | ((uint32_t)p[2] << 24)) >> 8) / 8388608.f;
            else if (bits == 32) v = (int32_t)rd32(p) / 2147483648.f;
            out.data[(size_t)i * 2 + k] = v;
        }
    }
    return true;
}

static void w32(FILE* f, uint32_t v) { uint8_t b[4] = {(uint8_t)v, (uint8_t)(v >> 8), (uint8_t)(v >> 16), (uint8_t)(v >> 24)}; fwrite(b, 1, 4, f); }
static void w16(FILE* f, uint16_t v) { uint8_t b[2] = {(uint8_t)v, (uint8_t)(v >> 8)}; fwrite(b, 1, 2, f); }

bool saveWav(const char* path, const Sample& s) {
    FILE* f = fopen(path, "wb");
    if (!f) return false;
    uint32_t bytes = (uint32_t)s.frames * 8;
    fwrite("RIFF", 1, 4, f); w32(f, 36 + bytes); fwrite("WAVE", 1, 4, f);
    fwrite("fmt ", 1, 4, f); w32(f, 16); w16(f, 3); w16(f, 2); w32(f, (uint32_t)s.sr); w32(f, (uint32_t)s.sr * 8); w16(f, 8); w16(f, 32);
    fwrite("data", 1, 4, f); w32(f, bytes);
    size_t ok = fwrite(s.data.data(), sizeof(float), (size_t)s.frames * 2, f);
    fclose(f);
    return ok == (size_t)s.frames * 2;
}

void sampleOverview(const Sample& s, int start, int end, int bins, float* out) {
    for (int b = 0; b < bins; b++) { out[b * 2] = 0; out[b * 2 + 1] = 0; }
    if (s.frames <= 0 || end <= start || bins <= 0) return;
    double per = (double)(end - start) / bins;
    for (int b = 0; b < bins; b++) {
        int a = start + (int)(b * per), e = start + (int)((b + 1) * per);
        if (e <= a) e = a + 1;
        int stride = std::max(1, (e - a) / 96);
        float mn = 0, mx = 0;
        for (int i = a; i < e; i += stride) {
            if (i < 0 || i >= s.frames) continue;
            float v = 0.5f * (s.data[(size_t)i * 2] + s.data[(size_t)i * 2 + 1]);
            mn = std::min(mn, v); mx = std::max(mx, v);
        }
        out[b * 2] = mn; out[b * 2 + 1] = mx;
    }
}

int nearestZeroCross(const Sample& s, int frame, int radius) {
    if (s.frames < 2) return frame;
    auto mono = [&](int i) { return s.data[(size_t)i * 2] + s.data[(size_t)i * 2 + 1]; };
    for (int d = 0; d <= radius; d++) {
        for (int sgn = -1; sgn <= 1; sgn += 2) {
            int i = frame + d * sgn;
            if (i <= 0 || i >= s.frames) continue;
            if ((mono(i - 1) <= 0.f && mono(i) > 0.f) || (mono(i - 1) >= 0.f && mono(i) < 0.f)) return i;
        }
    }
    return frame;
}

int detectTransients(const Sample& s, int sens, int* out, int maxOut) {
    if (s.frames <= 0 || maxOut <= 0) return 0;
    const int hop = std::max(64, s.sr / 200); // ~5 ms
    int nh = s.frames / hop;
    std::vector<float> e((size_t)std::max(1, nh), -120.f);
    for (int h = 0; h < nh; h++) {
        // energy of the first difference: emphasises the bright attack of a hit over low, decaying tails
        double acc = 0;
        for (int i = std::max(1, h * hop); i < (h + 1) * hop; i++) {
            float v = 0.5f * (s.data[(size_t)i * 2] + s.data[(size_t)i * 2 + 1]);
            float p = 0.5f * (s.data[(size_t)(i - 1) * 2] + s.data[(size_t)(i - 1) * 2 + 1]);
            acc += (double)(v - p) * (v - p);
        }
        e[h] = 10.f * log10f((float)(acc / hop) + 1e-12f);
    }
    float thresh = 14.f - sens / 255.f * 11.f; // dB rise needed: 14 dB (low sens) .. 3 dB (high)
    int minGap = (int)(0.06f * s.sr / hop);
    int n = 0;
    out[n++] = 0;
    int last = -minGap;
    for (int h = 4; h < nh && n < maxOut; h++) {
        float prev = std::max(std::max(e[h - 1], e[h - 2]), std::max(e[h - 3], e[h - 4]));
        if (e[h] > -70.f && e[h] - prev > thresh && h - last >= minGap) {
            int f = nearestZeroCross(s, std::max(0, (h - 1) * hop), hop);
            if (f > out[n - 1] + hop) { out[n++] = f; last = h; }
        }
    }
    return n;
}

void normalizeSample(Sample& s) {
    float pk = 0;
    for (float v : s.data) pk = std::max(pk, fabsf(v));
    if (pk < 1e-6f) return;
    float g = 0.98f / pk;
    for (float& v : s.data) v *= g;
}

} // namespace ht
