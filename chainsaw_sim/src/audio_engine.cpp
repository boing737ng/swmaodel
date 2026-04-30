#include "audio_engine.h"
#include <fstream>
#include <cstring>
#include <algorithm>

AudioEngine::AudioEngine() 
    : current_time(0.0), simulation_duration(0.0) {
    reset();
}

void AudioEngine::setChainsawParams(const ChainsawParams& params) {
    chainsaw.setParams(params);
}

void AudioEngine::setTubeParams(const TubeParams& params) {
    tubeAmp.setParams(params);
}

void AudioEngine::setDigitalParams(const DigitalParams& params) {
    digitalProc.setParams(params);
}

void AudioEngine::setThrottleCurve(const std::vector<ThrottlePoint>& curve) {
    throttle_curve = curve;
}

double AudioEngine::getThrottleAtTime(double time) {
    if (throttle_curve.empty()) {
        return 0.5; // Default throttle position
    }
    
    if (time <= throttle_curve.front().time) {
        return throttle_curve.front().position;
    }
    
    if (time >= throttle_curve.back().time) {
        return throttle_curve.back().position;
    }
    
    // Find the two points to interpolate between
    for (size_t i = 0; i < throttle_curve.size() - 1; i++) {
        if (time >= throttle_curve[i].time && time <= throttle_curve[i+1].time) {
            double t = (time - throttle_curve[i].time) / 
                       (throttle_curve[i+1].time - throttle_curve[i].time);
            return throttle_curve[i].position + t * (throttle_curve[i+1].position - throttle_curve[i].position);
        }
    }
    
    return 0.5;
}

std::vector<double> AudioEngine::generateAudio(double duration_seconds) {
    simulation_duration = duration_seconds;
    size_t num_samples = static_cast<size_t>(SAMPLE_RATE * duration_seconds);
    std::vector<double> audio(num_samples);
    
    current_time = 0.0;
    double dt = 1.0 / SAMPLE_RATE;
    
    // Reset all engines
    chainsaw.reset();
    tubeAmp.reset();
    digitalProc.reset();
    
    // Warmup tube amplifier during first few seconds
    double warmup_duration = 2.0;
    
    for (size_t i = 0; i < num_samples; i++) {
        // Get throttle position from curve
        double throttle = getThrottleAtTime(current_time);
        chainsaw.setThrottle(throttle);
        
        // Update engine RPM
        chainsaw.updateRPM(dt);
        
        // Generate chainsaw sound
        double sample = chainsaw.process();
        
        // Process through tube amplifier
        if (current_time < warmup_duration) {
            tubeAmp.updateWarmup(dt);
        }
        sample = tubeAmp.process(sample);
        
        // Apply digital processing
        sample = digitalProc.process(sample);
        
        audio[i] = sample;
        current_time += dt;
    }
    
    return audio;
}

bool AudioEngine::exportToWAV(const std::string& filename, const std::vector<double>& audio) {
    std::ofstream file(filename, std::ios::binary);
    if (!file.is_open()) {
        return false;
    }
    
    int bits_per_sample = 24;
    int bytes_per_sample = bits_per_sample / 8;
    int num_channels = 1;
    long sample_rate = static_cast<long>(SAMPLE_RATE);
    long num_samples = static_cast<long>(audio.size());
    long byte_rate = sample_rate * num_channels * bytes_per_sample;
    short block_align = num_channels * bytes_per_sample;
    long data_size = num_samples * bytes_per_sample;
    long file_size = 36 + data_size;
    
    // Write WAV header
    const char* riff = "RIFF";
    file.write(riff, 4);
    file.write(reinterpret_cast<const char*>(&file_size), 4);
    
    const char* wave = "WAVE";
    file.write(wave, 4);
    
    const char* fmt = "fmt ";
    file.write(fmt, 4);
    
    int fmt_size = 16;
    file.write(reinterpret_cast<const char*>(&fmt_size), 4);
    
    short audio_format = 1; // PCM
    file.write(reinterpret_cast<const char*>(&audio_format), 2);
    file.write(reinterpret_cast<const char*>(&num_channels), 2);
    file.write(reinterpret_cast<const char*>(&sample_rate), 4);
    file.write(reinterpret_cast<const char*>(&byte_rate), 4);
    file.write(reinterpret_cast<const char*>(&block_align), 2);
    file.write(reinterpret_cast<const char*>(&bits_per_sample), 2);
    
    const char* data = "data";
    file.write(data, 4);
    file.write(reinterpret_cast<const char*>(&data_size), 4);
    
    // Write audio data (24-bit)
    for (double sample : audio) {
        // Convert from [-1, 1] to 24-bit integer
        int32_t int_sample = static_cast<int32_t>(sample * 8388607.0); // 2^23 - 1
        int_sample = std::max(-8388608, std::min(8388607, int_sample));
        
        // Write as little-endian 24-bit
        unsigned char bytes[3];
        bytes[0] = int_sample & 0xFF;
        bytes[1] = (int_sample >> 8) & 0xFF;
        bytes[2] = (int_sample >> 16) & 0xFF;
        file.write(reinterpret_cast<const char*>(bytes), 3);
    }
    
    file.close();
    return true;
}

bool AudioEngine::exportToMP3(const std::string& filename, const std::vector<double>& audio) {
    // Simplified MP3 export - in reality this would require LAME or similar
    // For this implementation, we'll write a basic header and PCM data
    // Note: This creates a simplified file that may not play in all players
    // For production use, integrate with LAME encoder
    
    std::ofstream file(filename, std::ios::binary);
    if (!file.is_open()) {
        return false;
    }
    
    // Write minimal MP3-like structure (actually just raw PCM for simplicity)
    // A real implementation would use libmp3lame
    
    // For now, we'll create a simple frame-based structure
    int bitrate = 320; // kbps
    int sample_rate = 48000; // Downsample to 48kHz for MP3
    int samples_per_frame = 1152; // MPEG-1 Layer 3
    
    // Convert audio to 16-bit PCM at 48kHz
    std::vector<int16_t> pcm_data;
    for (size_t i = 0; i < audio.size(); i += 4) { // Simple downsampling from 192k to 48k
        double sample = audio[i];
        int16_t int_sample = static_cast<int16_t>(sample * 32767.0);
        pcm_data.push_back(int_sample);
    }
    
    // Write ID3v2 tag (empty)
    const char* id3 = "ID3";
    file.write(id3, 3);
    file.put(3); // version
    file.put(0); // revision
    file.put(0); // flags
    file.put(0); // size byte 1
    file.put(0); // size byte 2
    file.put(0); // size byte 3
    file.put(0); // size byte 4
    
    // Write MP3 frames (simplified - actual MP3 encoding is complex)
    // Each frame header is 4 bytes
    for (size_t i = 0; i < pcm_data.size(); i += samples_per_frame) {
        // Frame sync word (11 bits) + MPEG version (2 bits) + Layer (2 bits)
        unsigned char frame_header[4];
        frame_header[0] = 0xFF;
        frame_header[1] = 0xFB; // MPEG-1 Layer 3
        
        // Bitrate index for 320kbps = 14 (1110)
        // Sample rate index for 48kHz = 0 (00)
        // Padding = 0, Private = 0, Channel mode = 00 (stereo)
        frame_header[2] = 0xE0 | ((320 / 8) >> 4); // Simplified
        frame_header[3] = 0x00;
        
        file.write(reinterpret_cast<const char*>(frame_header), 4);
        
        // Write PCM data for this frame (not actual MP3 encoded data)
        int samples_to_write = std::min(samples_per_frame, static_cast<int>(pcm_data.size() - i));
        for (int j = 0; j < samples_to_write; j++) {
            int16_t sample = pcm_data[i + j];
            file.write(reinterpret_cast<const char*>(&sample), 2);
        }
    }
    
    file.close();
    return true;
}

void AudioEngine::reset() {
    chainsaw.reset();
    tubeAmp.reset();
    digitalProc.reset();
    current_time = 0.0;
    throttle_curve.clear();
}
