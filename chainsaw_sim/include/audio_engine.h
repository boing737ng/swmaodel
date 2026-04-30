#ifndef AUDIO_ENGINE_H
#define AUDIO_ENGINE_H

#include "chainsaw_engine.h"
#include "tube_amplifier.h"
#include "digital_processor.h"
#include <vector>
#include <string>
#include <functional>

struct ThrottlePoint {
    double time;      // Time in seconds
    double position;  // Throttle position 0.0 to 1.0
};

class AudioEngine {
private:
    ChainsawEngine chainsaw;
    TubeAmplifier tubeAmp;
    DigitalProcessor digitalProc;
    
    std::vector<ThrottlePoint> throttle_curve;
    double current_time;
    double simulation_duration;
    
    const double SAMPLE_RATE = 192000.0;
    const int BITS_PER_SAMPLE = 24;
    
    // Interpolate throttle position from curve
    double getThrottleAtTime(double time);
    
public:
    AudioEngine();
    
    // Set parameters for each stage
    void setChainsawParams(const ChainsawParams& params);
    void setTubeParams(const TubeParams& params);
    void setDigitalParams(const DigitalParams& params);
    
    // Set throttle curve
    void setThrottleCurve(const std::vector<ThrottlePoint>& curve);
    
    // Generate audio for specified duration
    std::vector<double> generateAudio(double duration_seconds);
    
    // Export to WAV file (24-bit 192kHz)
    bool exportToWAV(const std::string& filename, const std::vector<double>& audio);
    
    // Export to MP3 file (320kbps) - simplified implementation
    bool exportToMP3(const std::string& filename, const std::vector<double>& audio);
    
    // Get sample rate
    double getSampleRate() const { return SAMPLE_RATE; }
    
    // Reset all engines
    void reset();
};

#endif // AUDIO_ENGINE_H
