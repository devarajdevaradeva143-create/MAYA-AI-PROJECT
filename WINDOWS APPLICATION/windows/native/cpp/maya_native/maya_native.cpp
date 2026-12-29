// maya_native.cpp — Maya AI native audio DSP core (C ABI for Python ctypes).
//
// The pipeline mirrors `custom.tools.voice_stt._prepare_for_vosk_python`:
//   low-pass 7.2 kHz -> resample to 16 kHz -> high-pass 120 Hz -> peak normalise
// It is exported as plain C symbols so Python can call it through ctypes with
// no C++ runtime dependency on PATH (the runtime is linked statically).

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <new>
#include <vector>

#if defined(_WIN32)
#define MAYA_NATIVE_API extern "C" __declspec(dllexport)
#else
#define MAYA_NATIVE_API extern "C" __attribute__((visibility("default")))
#endif

namespace {

constexpr int32_t kAbiVersion = 1;
constexpr int32_t kOutRate = 16000;
constexpr double kAntialiasHz = 7200.0;
constexpr double kHighpassHz = 120.0;
constexpr double kNormalizePeak = 0.8;
constexpr double kPi = 3.14159265358979323846;
constexpr double kQDenominator = 2.0 * 0.7071067811865476;

constexpr int32_t kOk = 0;
constexpr int32_t kErrInvalid = -1;
constexpr int32_t kErrCapacity = -2;
constexpr int32_t kErrInternal = -3;

struct Biquad {
    double b0;
    double b1;
    double b2;
    double a1;
    double a2;
};

Biquad lowpass(double rate, double cutoff) {
    const double w0 = 2.0 * kPi * cutoff / rate;
    const double cw = std::cos(w0);
    const double alpha = std::sin(w0) / kQDenominator;
    const double a0 = 1.0 + alpha;
    return Biquad{
        (1.0 - cw) / 2.0 / a0,
        (1.0 - cw) / a0,
        (1.0 - cw) / 2.0 / a0,
        -2.0 * cw / a0,
        (1.0 - alpha) / a0,
    };
}

Biquad highpass(double rate, double cutoff) {
    const double w0 = 2.0 * kPi * cutoff / rate;
    const double cw = std::cos(w0);
    const double alpha = std::sin(w0) / kQDenominator;
    const double a0 = 1.0 + alpha;
    return Biquad{
        (1.0 + cw) / 2.0 / a0,
        -(1.0 + cw) / a0,
        (1.0 + cw) / 2.0 / a0,
        -2.0 * cw / a0,
        (1.0 - alpha) / a0,
    };
}

// Direct-form-I biquad, identical to voice_stt._biquad. Safe when in == out.
void apply_biquad(const double* in, double* out, int32_t n, const Biquad& f) {
    double x1 = 0.0;
    double x2 = 0.0;
    double y1 = 0.0;
    double y2 = 0.0;
    for (int32_t i = 0; i < n; ++i) {
        const double x = in[i];
        const double y = f.b0 * x + f.b1 * x1 + f.b2 * x2 - f.a1 * y1 - f.a2 * y2;
        x2 = x1;
        x1 = x;
        y2 = y1;
        y1 = y;
        out[i] = y;
    }
}

double frame_rms(const int16_t* pcm, int32_t start, int32_t frame) {
    double sum = 0.0;
    for (int32_t i = 0; i < frame; ++i) {
        const double value = static_cast<double>(pcm[start + i]);
        sum += value * value;
    }
    return std::sqrt(sum / static_cast<double>(frame));
}

}  // namespace

MAYA_NATIVE_API const char* maya_native_version(void) { return "0.1.0"; }

MAYA_NATIVE_API int32_t maya_native_abi_version(void) { return kAbiVersion; }

MAYA_NATIVE_API int32_t maya_audio_peak(const int16_t* pcm, int32_t in_samples) {
    if (in_samples <= 0 || pcm == nullptr) {
        return 0;
    }
    int32_t peak = 0;
    for (int32_t i = 0; i < in_samples; ++i) {
        const int32_t value = pcm[i];
        const int32_t magnitude = value < 0 ? -value : value;
        if (magnitude > peak) {
            peak = magnitude;
        }
    }
    return peak;
}

MAYA_NATIVE_API double maya_audio_rms(const int16_t* pcm, int32_t in_samples) {
    if (in_samples <= 0 || pcm == nullptr) {
        return 0.0;
    }
    double sum = 0.0;
    for (int32_t i = 0; i < in_samples; ++i) {
        const double value = static_cast<double>(pcm[i]);
        sum += value * value;
    }
    return std::sqrt(sum / static_cast<double>(in_samples));
}

// Count complete 20 ms frames whose RMS is at or above `threshold_rms`.
MAYA_NATIVE_API int32_t maya_audio_voiced_frames(const int16_t* pcm, int32_t in_samples,
                                                 int32_t rate, double threshold_rms) {
    if (pcm == nullptr || in_samples <= 0 || rate <= 0) {
        return 0;
    }
    const int32_t frame = std::max<int32_t>(1, (rate * 20) / 1000);
    int32_t count = 0;
    for (int32_t start = 0; start + frame <= in_samples; start += frame) {
        if (frame_rms(pcm, start, frame) >= threshold_rms) {
            ++count;
        }
    }
    return count;
}

// Full mic-capture pipeline. `out` must hold at least
// floor(in_samples * 16000 / rate) samples. Returns 0 on success.
MAYA_NATIVE_API int32_t maya_audio_pipeline(const int16_t* pcm, int32_t in_samples, int32_t rate,
                                            int16_t* out, int32_t out_capacity,
                                            int32_t* out_samples, int32_t* raw_peak) {
    if (out_samples == nullptr || raw_peak == nullptr) {
        return kErrInvalid;
    }
    *out_samples = 0;
    *raw_peak = 0;
    if (in_samples < 0 || rate <= 0) {
        return kErrInvalid;
    }
    if (in_samples == 0) {
        return kOk;
    }
    if (pcm == nullptr || out == nullptr || out_capacity < 0) {
        return kErrInvalid;
    }

    int32_t peak = 0;
    for (int32_t i = 0; i < in_samples; ++i) {
        const int32_t value = pcm[i];
        const int32_t magnitude = value < 0 ? -value : value;
        if (magnitude > peak) {
            peak = magnitude;
        }
    }
    *raw_peak = peak;

    const int32_t out_len = static_cast<int32_t>(
        static_cast<double>(in_samples) * static_cast<double>(kOutRate) /
        static_cast<double>(rate));
    if (out_len < 0 || out_len > out_capacity) {
        return kErrCapacity;
    }

    try {
        std::vector<double> lowpass_buf(static_cast<size_t>(in_samples));
        std::vector<double> filtered_buf(static_cast<size_t>(out_len));
        for (int32_t i = 0; i < in_samples; ++i) {
            lowpass_buf[static_cast<size_t>(i)] = static_cast<double>(pcm[i]);
        }
        const Biquad lp = lowpass(static_cast<double>(rate), kAntialiasHz);
        apply_biquad(lowpass_buf.data(), lowpass_buf.data(), in_samples, lp);

        if (rate == kOutRate) {
            const Biquad hp = highpass(static_cast<double>(kOutRate), kHighpassHz);
            apply_biquad(lowpass_buf.data(), filtered_buf.data(), out_len, hp);
        } else {
            std::vector<double> resampled_buf(static_cast<size_t>(out_len));
            const double step = static_cast<double>(rate) / static_cast<double>(kOutRate);
            const int32_t last = in_samples - 1;
            for (int32_t i = 0; i < out_len; ++i) {
                const double pos = static_cast<double>(i) * step;
                const int32_t j = static_cast<int32_t>(pos);
                const double frac = pos - static_cast<double>(j);
                const double s0 = (j <= last) ? lowpass_buf[static_cast<size_t>(j)] : 0.0;
                const double s1 = (j < last) ? lowpass_buf[static_cast<size_t>(j + 1)] : s0;
                resampled_buf[static_cast<size_t>(i)] = s0 + (s1 - s0) * frac;
            }
            const Biquad hp = highpass(static_cast<double>(kOutRate), kHighpassHz);
            apply_biquad(resampled_buf.data(), filtered_buf.data(), out_len, hp);
        }

        double out_peak = 0.0;
        for (int32_t i = 0; i < out_len; ++i) {
            const double magnitude = std::fabs(filtered_buf[static_cast<size_t>(i)]);
            if (magnitude > out_peak) {
                out_peak = magnitude;
            }
        }
        const double gain = out_peak > 0.0 ? (kNormalizePeak * 32767.0 / out_peak) : 1.0;
        for (int32_t i = 0; i < out_len; ++i) {
            int32_t value = static_cast<int32_t>(filtered_buf[static_cast<size_t>(i)] * gain);
            if (value > 32767) {
                value = 32767;
            } else if (value < -32768) {
                value = -32768;
            }
            out[i] = static_cast<int16_t>(value);
        }
        *out_samples = out_len;
    } catch (const std::bad_alloc&) {
        return kErrInternal;
    } catch (...) {
        return kErrInternal;
    }
    return kOk;
}
