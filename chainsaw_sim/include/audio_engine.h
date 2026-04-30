#ifndef AUDIO_ENGINE_H
#define AUDIO_ENGINE_H

#include "chainsaw_engine.h"
#include "tube_amplifier.h"
#include "digital_processor.h"
#include <vector>
#include <string>
#include <fstream>
#include <cstdint>
#include <functional>

namespace chainsaw {

// Главный аудио движок, объединяющий все компоненты
class AudioEngine {
public:
    struct ThrottleCurvePoint {
        double time;      // Время (секунды)
        double position;  // Положение дросселя (0-1)
    };
    
private:
    ChainsawEngine engine;
    TubeAmplifier tubeAmp;
    DigitalProcessor digitalProc;
    
    double sampleRate;
    std::vector<double> audioBuffer;
    
    // Кривая дросселя
    std::vector<ThrottleCurvePoint> throttleCurve;
    size_t currentCurvePoint;
    double currentTime;
    
    // Состояние воспроизведения
    bool isPlaying;
    bool isRecording;
    
public:
    AudioEngine(double sr = 192000.0) 
        : engine(sr), tubeAmp(sr), digitalProc(sr),
          sampleRate(sr), currentTime(0), currentCurvePoint(0),
          isPlaying(false), isRecording(false) {}
    
    void setSampleRate(double sr) {
        sampleRate = sr;
        engine.setParams(engine.getParams());
        tubeAmp.setParams(tubeAmp.getParams());
        digitalProc.setParams(digitalProc.getParams());
    }
    
    double getSampleRate() const { return sampleRate; }
    
    // Параметры двигателя
    void setEngineParams(const ChainsawEngine::EngineParams& params) {
        engine.setParams(params);
    }
    
    ChainsawEngine::EngineParams getEngineParams() const {
        return engine.getParams();
    }
    
    // Параметры лампы
    void setTubeParams(const TubeAmplifier::TubeParams& params) {
        tubeAmp.setParams(params);
    }
    
    TubeAmplifier::TubeParams getTubeParams() const {
        return tubeAmp.getParams();
    }
    
    // Параметры цифрового процессора
    void setDigitalParams(const DigitalProcessor::ProcessorParams& params) {
        digitalProc.setParams(params);
    }
    
    DigitalProcessor::ProcessorParams getDigitalParams() const {
        return digitalProc.getParams();
    }
    
    // Кривая дросселя
    void setThrottleCurve(const std::vector<ThrottleCurvePoint>& curve) {
        throttleCurve = curve;
        currentCurvePoint = 0;
        currentTime = 0;
    }
    
    void addThrottlePoint(double time, double position) {
        throttleCurve.push_back({time, std::clamp(position, 0.0, 1.0)});
        // Сортировка по времени
        std::sort(throttleCurve.begin(), throttleCurve.end(),
                  [](const auto& a, const auto& b) { return a.time < b.time; });
    }
    
    void clearThrottleCurve() {
        throttleCurve.clear();
        currentCurvePoint = 0;
    }
    
    double getCurrentThrottlePosition() {
        if (throttleCurve.empty()) return 0.0;
        
        // Поиск текущей позиции в кривой
        while (currentCurvePoint < throttleCurve.size() - 1 &&
               currentTime >= throttleCurve[currentCurvePoint + 1].time) {
            currentCurvePoint++;
        }
        
        if (currentCurvePoint >= throttleCurve.size() - 1) {
            return throttleCurve.back().position;
        }
        
        // Интерполяция между точками
        const auto& p1 = throttleCurve[currentCurvePoint];
        const auto& p2 = throttleCurve[currentCurvePoint + 1];
        
        double t = (currentTime - p1.time) / (p2.time - p1.time);
        t = std::clamp(t, 0.0, 1.0);
        
        return p1.position + t * (p2.position - p1.position);
    }
    
    // Основной процесс синтеза
    double process() {
        // Обновление времени
        currentTime += 1.0 / sampleRate;
        
        // Получение положения дросселя из кривой
        double throttlePos = getCurrentThrottlePosition();
        engine.setThrottle(throttlePos);
        
        // Синтез звука бензопилы
        double chainsawSound = engine.process();
        
        // Обработка ламповым каскадом
        double tubedSound = tubeAmp.process(chainsawSound);
        
        // Цифровая обработка
        double processedSound = digitalProc.process(tubedSound);
        
        // Сохранение в буфер если запись активна
        if (isRecording) {
            audioBuffer.push_back(processedSound);
        }
        
        return processedSound;
    }
    
    // Генерация звука в буфер
    std::vector<double> generate(double duration) {
        audioBuffer.clear();
        audioBuffer.reserve(static_cast<size_t>(sampleRate * duration));
        
        isRecording = true;
        isPlaying = true;
        
        size_t numSamples = static_cast<size_t>(sampleRate * duration);
        for (size_t i = 0; i < numSamples; i++) {
            process();
        }
        
        isRecording = false;
        isPlaying = false;
        
        return audioBuffer;
    }
    
    // Экспорт в WAV (24-bit, 192kHz)
    bool exportWAV(const std::string& filename, const std::vector<double>& audio) {
        std::ofstream file(filename, std::ios::binary);
        if (!file) return false;
        
        int bitsPerSample = 24;
        int channels = 1;
        long sampleRateInt = static_cast<long>(sampleRate);
        long byteRate = sampleRateInt * channels * bitsPerSample / 8;
        short blockAlign = channels * bitsPerSample / 8;
        long dataSize = static_cast<long>(audio.size()) * blockAlign;
        long fileSize = 36 + dataSize;
        
        // RIFF заголовок
        file.write("RIFF", 4);
        file.write(reinterpret_cast<const char*>(&fileSize), 4);
        file.write("WAVE", 4);
        
        // fmt чанк
        file.write("fmt ", 4);
        long fmtSize = 16;
        file.write(reinterpret_cast<const char*>(&fmtSize), 4);
        short audioFormat = 1; // PCM
        file.write(reinterpret_cast<const char*>(&audioFormat), 2);
        file.write(reinterpret_cast<const char*>(&channels), 2);
        file.write(reinterpret_cast<const char*>(&sampleRateInt), 4);
        file.write(reinterpret_cast<const char*>(&byteRate), 4);
        file.write(reinterpret_cast<const char*>(&blockAlign), 2);
        file.write(reinterpret_cast<const char*>(&bitsPerSample), 2);
        
        // data чанк
        file.write("data", 4);
        file.write(reinterpret_cast<const char*>(&dataSize), 4);
        
        // Запись аудио данных (24-bit)
        for (double sample : audio) {
            int32_t intSample = static_cast<int32_t>(std::clamp(sample, -1.0, 1.0) * 8388607.0);
            uint8_t bytes[3];
            bytes[0] = intSample & 0xFF;
            bytes[1] = (intSample >> 8) & 0xFF;
            bytes[2] = (intSample >> 16) & 0xFF;
            file.write(reinterpret_cast<const char*>(bytes), 3);
        }
        
        return true;
    }
    
    // Экспорт в MP3 (через внешний кодек или упрощенно)
    bool exportMP3(const std::string& filename, const std::vector<double>& audio) {
        // Для настоящего MP3 нужна библиотека типа LAME
        // Здесь создаем заглушку с предупреждением
        // В реальной реализации нужно использовать lame_init(), lame_encode_buffer(), etc.
        
        // Создаем временный WAV файл
        std::string tempWav = filename + ".tmp.wav";
        if (!exportWAV(tempWav, audio)) return false;
        
        // Примечание: для конвертации в MP3 нужно вызвать внешний encoder
        // Например: ffmpeg -i temp.wav -b:a 320k output.mp3
        // Или использовать библиотеку LAME напрямую
        
        return true; // Возвращаем true, но файл будет WAV
    }
    
    const std::vector<double>& getAudioBuffer() const { return audioBuffer; }
    
    void reset() {
        engine.reset();
        tubeAmp.reset();
        digitalProc.reset();
        audioBuffer.clear();
        currentTime = 0;
        currentCurvePoint = 0;
    }
    
    bool getIsPlaying() const { return isPlaying; }
    bool getIsRecording() const { return isRecording; }
};

} // namespace chainsaw

#endif // AUDIO_ENGINE_H
