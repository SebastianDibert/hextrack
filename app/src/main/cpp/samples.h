// Sample bank: bounced / loaded audio shared by SAMPLE instruments, plus per-instrument slice markers.
#pragma once
#include "params.h"
#include <vector>
#include <cstdint>

namespace ht {

struct Sample {
    std::vector<float> data; // interleaved stereo
    int frames = 0;
    int sr = 48000;
};

struct SampleBank {
    Sample s[MAX_SAMPLES];
    int marks[NUM_INSTR][MAX_MARKS];
    int markCount[NUM_INSTR];
};

extern SampleBank gBank;

bool loadWav(const char* path, Sample& out);
bool saveWav(const char* path, const Sample& s);

// Analysis helpers (caller holds the engine lock when the bank may change)
void sampleOverview(const Sample& s, int start, int end, int bins, float* outMinMax);
int detectTransients(const Sample& s, int sens, int* out, int maxOut);
int nearestZeroCross(const Sample& s, int frame, int radius);
void normalizeSample(Sample& s);

} // namespace ht
