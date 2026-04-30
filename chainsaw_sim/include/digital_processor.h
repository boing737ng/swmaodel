#ifndef DIGITAL_PROCESSOR_H
#define DIGITAL_PROCESSOR_H

#include <vector>
#include <cmath>
#include <algorithm>

struct DigitalParams {
    // JPEG compression parameters
    int jpeg_quality = 50;          // Quality factor 1-100
    int dct_block_size = 8;         // DCT block size (8x8 standard)
    
    // Bitcrusher parameters
    int bit_depth = 8;              // Bit depth reduction
    double sample_rate_reduction = 1.0; // Sample rate reduction factor
    
    // Waveshaper parameters
    int waveshaper_type = 0;        // 0: soft clip, 1: hard clip, 2: tanh, 3: sigmoid
    double drive = 1.0;             // Drive/gain amount
    
    // Ring modulation
    double ring_mod_freq = 1000.0;  // Ring modulation frequency in Hz
    
    // Downsampling
    int downsample_factor = 1;      // Downsampling factor
};

class DigitalProcessor {
private:
    DigitalParams params;
    
    // State for various effects
    std::vector<double> dct_buffer;
    std::vector<double> quantization_table;
    
    double ring_mod_phase;
    int sample_counter;
    double last_output;
    
    const double PI = 3.14159265358979323846;
    const double SAMPLE_RATE = 192000.0;
    
    // JPEG compression simulation using DCT
    double applyJPEGCompression(double input);
    void computeDCT(std::vector<double>& block);
    void applyQuantization(std::vector<double>& block);
    void computeIDCT(std::vector<double>& block);
    
    // Bitcrusher
    double applyBitcrusher(double input);
    
    // Waveshaping
    double applyWaveshaper(double input);
    
    // Ring modulation
    double applyRingModulation(double input);
    
    // Downsampling
    double applyDownsampling(double input);
    
public:
    DigitalProcessor();
    void setParams(const DigitalParams& p);
    DigitalParams getParams() const;
    
    // Process one sample through all digital effects
    double process(double input);
    
    // Reset processor state
    void reset();
    
    // Enable/disable individual effects
    void enableJPEG(bool enable);
    void enableBitcrusher(bool enable);
    void enableWaveshaper(bool enable);
    void enableRingMod(bool enable);
    void enableDownsampling(bool enable);
    
private:
    bool jpeg_enabled = true;
    bool bitcrusher_enabled = false;
    bool waveshaper_enabled = false;
    bool ringmod_enabled = false;
    bool downsample_enabled = false;
};

#endif // DIGITAL_PROCESSOR_H
