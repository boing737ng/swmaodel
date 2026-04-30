#ifndef DIGITAL_PROCESSOR_H
#define DIGITAL_PROCESSOR_H

#include <vector>
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <array>

namespace chainsaw {

// Цифровая обработка звука с различными алгоритмами
class DigitalProcessor {
public:
    struct ProcessorParams {
        // JPEG компрессия (параметры)
        int jpegQuality = 50;          // Качество JPEG (1-100)
        int jpegBlockSize = 8;         // Размер блока DCT
        
        // Bitcrusher
        int bitDepth = 16;             // Глубина бита
        double sampleRateReduction = 1.0; // Прореживание по частоте
        
        // Downsampling
        int downsampleFactor = 1;      // Фактор понижения частоты
        
        // WaveShaping
        double shapingAmount = 0.5;    // Amount waveshaping
        int shapingType = 0;           // Тип функции shaping
        
        // Ring Modulation
        double ringModFreq = 1000.0;   // Частота ring mod
        double ringModDepth = 0.0;     // Глубина ring mod
        
        // Granular processing
        int grainSize = 1024;          // Размер зерна (сэмплы)
        double grainOverlap = 0.5;     // Перекрытие зерен
        
        // Enable flags
        bool enableJPEG = true;
        bool enableBitcrush = false;
        bool enableDownsample = false;
        bool enableWaveShape = false;
        bool enableRingMod = false;
        bool enableGranular = false;
    };

private:
    ProcessorParams params;
    double sampleRate;
    
    // Состояние для обработки
    std::vector<double> inputBuffer;
    std::vector<double> outputBuffer;
    size_t bufferPos;
    
    // Для JPEG обработки
    std::vector<double> dctBlock;
    
    // Для ring modulation
    double ringModPhase;
    
    // Для granular processing
    std::vector<std::vector<double>> grains;
    size_t grainPosition;
    
    // История для downsampling
    double lastOutput;
    size_t downsampleCounter;
    
public:
    DigitalProcessor(double sr = 192000.0) 
        : params(), sampleRate(sr), bufferPos(0), ringModPhase(0),
          grainPosition(0), lastOutput(0), downsampleCounter(0) {
        dctBlock.resize(params.jpegBlockSize * params.jpegBlockSize);
        inputBuffer.resize(4096);
        outputBuffer.resize(4096);
    }
    
    void setParams(const ProcessorParams& p) { 
        params = p;
        dctBlock.resize(params.jpegBlockSize * params.jpegBlockSize);
    }
    
    const ProcessorParams& getParams() const { return params; }
    
    // DCT преобразование (упрощенное)
    void applyDCT(std::vector<double>& block, int size) {
        std::vector<double> temp(size * size);
        
        for (int u = 0; u < size; u++) {
            for (v = 0; v < size; v++) {
                double sum = 0;
                for (int x = 0; x < size; x++) {
                    for (int y = 0; y < size; y++) {
                        sum += block[x * size + y] * 
                               cos((2*x + 1) * u * M_PI / (2 * size)) *
                               cos((2*y + 1) * v * M_PI / (2 * size));
                    }
                }
                
                double cu = (u == 0) ? 1.0 / sqrt(2.0) : 1.0;
                double cv = (v == 0) ? 1.0 / sqrt(2.0) : 1.0;
                temp[u * size + v] = 0.25 * cu * cv * sum;
            }
        }
        
        block = temp;
    }
    
    int v; // Helper variable for DCT
    
    // Квантование для JPEG
    void quantize(std::vector<double>& block, int quality) {
        // Матрица квантования (упрощенная)
        double quantMatrix[64] = {
            16, 11, 10, 16, 24, 40, 51, 61,
            12, 12, 14, 19, 26, 58, 60, 55,
            14, 13, 16, 24, 40, 57, 69, 56,
            14, 17, 22, 29, 51, 87, 80, 62,
            18, 22, 37, 56, 68, 109, 103, 77,
            24, 35, 55, 64, 81, 104, 113, 92,
            49, 64, 78, 87, 103, 121, 120, 101,
            72, 92, 95, 98, 112, 100, 103, 99
        };
        
        // Масштабирование матрицы по качеству
        double scale = (quality < 50) ? (5000.0 / quality) : (200.0 - 2.0 * quality);
        
        for (size_t i = 0; i < block.size(); i++) {
            double q = quantMatrix[i % 64] * scale / 100.0;
            block[i] = round(block[i] / q) * q;
        }
    }
    
    // Обратное DCT
    void applyIDCT(std::vector<double>& block, int size) {
        std::vector<double> temp(size * size);
        
        for (int x = 0; x < size; x++) {
            for (int y = 0; y < size; y++) {
                double sum = 0;
                for (int u = 0; u < size; u++) {
                    for (int v = 0; v < size; v++) {
                        double cu = (u == 0) ? 1.0 / sqrt(2.0) : 1.0;
                        double cv = (v == 0) ? 1.0 / sqrt(2.0) : 1.0;
                        
                        sum += cu * cv * block[u * size + v] *
                               cos((2*x + 1) * u * M_PI / (2 * size)) *
                               cos((2*y + 1) * v * M_PI / (2 * size));
                    }
                }
                temp[x * size + y] = 0.25 * sum;
            }
        }
        
        block = temp;
    }
    
    // JPEG компрессия аудио (имитация через блочную обработку)
    double applyJPEGCompression(double input) {
        inputBuffer[bufferPos] = input;
        bufferPos++;
        
        if (bufferPos >= static_cast<size_t>(params.jpegBlockSize * params.jpegBlockSize)) {
            // Копируем блок
            for (size_t i = 0; i < dctBlock.size(); i++) {
                dctBlock[i] = inputBuffer[i];
            }
            
            // DCT
            applyDCT(dctBlock, params.jpegBlockSize);
            
            // Квантование
            quantize(dctBlock, params.jpegQuality);
            
            // Обратное DCT
            applyIDCT(dctBlock, params.jpegBlockSize);
            
            // Копируем обратно
            for (size_t i = 0; i < dctBlock.size(); i++) {
                outputBuffer[i] = dctBlock[i];
            }
            
            bufferPos = 0;
        }
        
        if (bufferPos == 0 && !outputBuffer.empty()) {
            return outputBuffer[0];
        }
        
        return input; // Пропускаем пока буфер не заполнится
    }
    
    // Bitcrusher
    double applyBitcrush(double input) {
        double levels = pow(2.0, params.bitDepth);
        return round(input * levels) / levels;
    }
    
    // Downsampling
    double applyDownsample(double input) {
        downsampleCounter++;
        if (downsampleCounter >= static_cast<size_t>(params.downsampleFactor)) {
            lastOutput = input;
            downsampleCounter = 0;
        }
        return lastOutput;
    }
    
    // Waveshaping
    double applyWaveShape(double input) {
        double folded;  // Declare at the beginning to avoid jump error
        switch (params.shapingType) {
            case 0: // Tanh
                return tanh(input * params.shapingAmount) / tanh(params.shapingAmount);
            case 1: // Soft clip
                if (input > 1.0) return 1.0;
                if (input < -1.0) return -1.0;
                return input - pow(input, 3) / 3.0;
            case 2: // Hard clip
                return std::clamp(input * params.shapingAmount, -1.0, 1.0);
            case 3: // Foldback
                folded = fabs(input);
                while (folded > 1.0) folded = 2.0 - folded;
                return (input < 0) ? -folded : folded;
            default:
                return tanh(input * params.shapingAmount);
        }
    }
    
    // Ring Modulation
    double applyRingMod(double input) {
        double modulator = sin(ringModPhase);
        ringModPhase += 2.0 * M_PI * params.ringModFreq / sampleRate;
        if (ringModPhase > 2.0 * M_PI) ringModPhase -= 2.0 * M_PI;
        
        return input * (1.0 + params.ringModDepth * modulator);
    }
    
    // Основной процесс
    double process(double input) {
        double signal = input;
        
        // Применяем эффекты в порядке
        if (params.enableJPEG && params.jpegQuality < 100) {
            signal = applyJPEGCompression(signal);
        }
        
        if (params.enableBitcrush && params.bitDepth < 24) {
            signal = applyBitcrush(signal);
        }
        
        if (params.enableDownsample && params.downsampleFactor > 1) {
            signal = applyDownsample(signal);
        }
        
        if (params.enableWaveShape && params.shapingAmount > 0.01) {
            signal = applyWaveShape(signal);
        }
        
        if (params.enableRingMod && params.ringModDepth > 0.01) {
            signal = applyRingMod(signal);
        }
        
        return signal;
    }
    
    void reset() {
        bufferPos = 0;
        ringModPhase = 0;
        grainPosition = 0;
        lastOutput = 0;
        downsampleCounter = 0;
        std::fill(inputBuffer.begin(), inputBuffer.end(), 0);
        std::fill(outputBuffer.begin(), outputBuffer.end(), 0);
        std::fill(dctBlock.begin(), dctBlock.end(), 0);
    }
};

} // namespace chainsaw

#endif // DIGITAL_PROCESSOR_H
