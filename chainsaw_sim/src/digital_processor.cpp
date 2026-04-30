#include "digital_processor.h"
#include <cmath>
#include <algorithm>
#include <cstdlib>

DigitalProcessor::DigitalProcessor() 
    : ring_mod_phase(0.0), sample_counter(0), last_output(0.0) {
    reset();
}

void DigitalProcessor::setParams(const DigitalParams& p) {
    params = p;
    // Reinitialize quantization table when quality changes
    if (jpeg_enabled) {
        quantization_table.resize(params.dct_block_size * params.dct_block_size);
        for (int i = 0; i < params.dct_block_size * params.dct_block_size; i++) {
            // Standard JPEG quantization matrix approximation
            quantization_table[i] = (101 - params.jpeg_quality) * (i + 1) / 10.0;
            quantization_table[i] = std::max(1.0, quantization_table[i]);
        }
    }
}

DigitalParams DigitalProcessor::getParams() const {
    return params;
}

void DigitalProcessor::computeDCT(std::vector<double>& block) {
    int N = params.dct_block_size;
    std::vector<double> temp(N * N);
    
    // 2D DCT using separable 1D DCTs
    // Row-wise DCT
    for (int y = 0; y < N; y++) {
        for (int u = 0; u < N; u++) {
            double sum = 0.0;
            for (int x = 0; x < N; x++) {
                sum += block[y * N + x] * std::cos((2 * x + 1) * u * PI / (2 * N));
            }
            temp[y * N + u] = sum;
        }
    }
    
    // Column-wise DCT
    for (int x = 0; x < N; x++) {
        for (int v = 0; v < N; v++) {
            double sum = 0.0;
            for (int y = 0; y < N; y++) {
                sum += temp[y * N + x] * std::cos((2 * y + 1) * v * PI / (2 * N));
            }
            block[v * N + x] = sum * 0.25; // Normalization
        }
    }
}

void DigitalProcessor::applyQuantization(std::vector<double>& block) {
    for (size_t i = 0; i < block.size(); i++) {
        block[i] = std::round(block[i] / quantization_table[i]) * quantization_table[i];
    }
}

void DigitalProcessor::computeIDCT(std::vector<double>& block) {
    int N = params.dct_block_size;
    std::vector<double> temp(N * N);
    
    // 2D IDCT
    for (int y = 0; y < N; y++) {
        for (int x = 0; x < N; x++) {
            double sum = 0.0;
            for (int u = 0; u < N; u++) {
                for (int v = 0; v < N; v++) {
                    double cu = (u == 0) ? 1.0 / std::sqrt(2.0) : 1.0;
                    double cv = (v == 0) ? 1.0 / std::sqrt(2.0) : 1.0;
                    sum += cu * cv * block[v * N + u] * 
                           std::cos((2 * x + 1) * u * PI / (2 * N)) *
                           std::cos((2 * y + 1) * v * PI / (2 * N));
                }
            }
            temp[y * N + x] = sum * 0.25;
        }
    }
    
    block = temp;
}

double DigitalProcessor::applyJPEGCompression(double input) {
    // Simplified JPEG compression simulation
    // In reality, JPEG works on 8x8 blocks of image data
    // Here we simulate the effect on audio by applying DCT-like processing
    
    static std::vector<double> block(64, 0.0);
    static int block_index = 0;
    
    // Fill block with input samples
    block[block_index++] = input;
    
    if (block_index >= params.dct_block_size * params.dct_block_size) {
        // Process the block
        computeDCT(block);
        applyQuantization(block);
        computeIDCT(block);
        block_index = 0;
    }
    
    return block[block_index];
}

double DigitalProcessor::applyBitcrusher(double input) {
    double steps = std::pow(2.0, params.bit_depth);
    return std::round(input * steps) / steps;
}

double DigitalProcessor::applyWaveshaper(double input) {
    double drive = params.drive;
    double shaped = 0.0;
    
    switch (params.waveshaper_type) {
        case 0: // Soft clip
            if (input > 1.0 / drive) {
                shaped = 1.0;
            } else if (input < -1.0 / drive) {
                shaped = -1.0;
            } else {
                shaped = input * drive;
            }
            break;
            
        case 1: // Hard clip
            shaped = std::max(-1.0, std::min(1.0, input * drive));
            break;
            
        case 2: // Tanh
            shaped = std::tanh(input * drive);
            break;
            
        case 3: // Sigmoid
            shaped = 2.0 / (1.0 + std::exp(-input * drive)) - 1.0;
            break;
            
        default:
            shaped = input;
    }
    
    return shaped;
}

double DigitalProcessor::applyRingModulation(double input) {
    double modulator = std::sin(2.0 * PI * params.ring_mod_freq * sample_counter / SAMPLE_RATE);
    return input * modulator;
}

double DigitalProcessor::applyDownsampling(double input) {
    if (sample_counter % params.downsample_factor == 0) {
        last_output = input;
    }
    return last_output;
}

double DigitalProcessor::process(double input) {
    double output = input;
    sample_counter++;
    
    if (jpeg_enabled) {
        output = applyJPEGCompression(output);
    }
    
    if (bitcrusher_enabled) {
        output = applyBitcrusher(output);
    }
    
    if (waveshaper_enabled) {
        output = applyWaveshaper(output);
    }
    
    if (ringmod_enabled) {
        output = applyRingModulation(output);
    }
    
    if (downsample_enabled) {
        output = applyDownsampling(output);
    }
    
    return output;
}

void DigitalProcessor::reset() {
    ring_mod_phase = 0.0;
    sample_counter = 0;
    last_output = 0.0;
    dct_buffer.resize(params.dct_block_size * params.dct_block_size, 0.0);
    
    // Initialize quantization table
    quantization_table.resize(params.dct_block_size * params.dct_block_size);
    for (int i = 0; i < params.dct_block_size * params.dct_block_size; i++) {
        quantization_table[i] = (101 - params.jpeg_quality) * (i + 1) / 10.0;
        quantization_table[i] = std::max(1.0, quantization_table[i]);
    }
}

void DigitalProcessor::enableJPEG(bool enable) {
    jpeg_enabled = enable;
}

void DigitalProcessor::enableBitcrusher(bool enable) {
    bitcrusher_enabled = enable;
}

void DigitalProcessor::enableWaveshaper(bool enable) {
    waveshaper_enabled = enable;
}

void DigitalProcessor::enableRingMod(bool enable) {
    ringmod_enabled = enable;
}

void DigitalProcessor::enableDownsampling(bool enable) {
    downsample_enabled = enable;
}
