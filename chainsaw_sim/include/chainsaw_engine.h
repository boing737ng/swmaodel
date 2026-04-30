#ifndef CHAINSAW_ENGINE_H
#define CHAINSAW_ENGINE_H

#include <vector>
#include <cmath>
#include <random>
#include <algorithm>

namespace chainsaw {

// Физическая модель двухтактного двигателя бензопилы
class ChainsawEngine {
public:
    // Параметры двигателя (12+ параметров)
    struct EngineParams {
        double displacement = 50.0;        // Объем двигателя (см³)
        double bore = 40.0;                // Диаметр цилиндра (мм)
        double stroke = 38.0;              // Ход поршня (мм)
        double compressionRatio = 9.5;     // Степень сжатия
        double maxRPM = 14000.0;           // Максимальные обороты
        double idleRPM = 2800.0;           // Обороты холостого хода
        double numCylinders = 1.0;         // Количество цилиндров
        double exhaustPortTiming = 120.0;  // Фазы выпуска (градусы)
        double transferPortTiming = 110.0; // Фазы продувки (градусы)
        double sparkTiming = 25.0;         // Угол опережения зажигания
        double fuelOctane = 92.0;          // Октановое число топлива
        double oilRatio = 50.0;            // Пропорция масло/бензин
        double crankcaseVolume = 30.0;     // Объем картера (см³)
        double reedValveStiffness = 0.8;   // Жесткость лепестковых клапанов
        double mufflerVolume = 200.0;      // Объем глушителя (см³)
        
        double getDisplacementM3() const { return displacement * 1e-6; }
        double getBoreM() const { return bore * 1e-3; }
        double getStrokeM() const { return stroke * 1e-3; }
    };

private:
    EngineParams params;
    double currentRPM;
    double targetRPM;
    double throttlePosition;
    double load;
    
    std::mt19937 rng;
    std::normal_distribution<double> noiseDist;
    std::uniform_real_distribution<double> uniformDist;
    
    double phase;
    double sampleRate;
    double time;
    
    // Внутренние состояния для моделирования
    double cylinderPressure;
    double crankcasePressure;
    double pistonPosition;
    double pistonVelocity;
    double combustionEnergy;
    bool isCombusting;
    
public:
    ChainsawEngine(double sr = 192000.0) 
        : currentRPM(0), targetRPM(0), throttlePosition(0), load(1.0),
          phase(0), sampleRate(sr), time(0),
          cylinderPressure(1.0), crankcasePressure(1.0),
          pistonPosition(0), pistonVelocity(0), combustionEnergy(0),
          isCombusting(false), rng(42),
          noiseDist(0, 0.1), uniformDist(0, 1) {}
    
    void setParams(const EngineParams& p) { params = p; }
    const EngineParams& getParams() const { return params; }
    
    void setThrottle(double t) { 
        throttlePosition = std::clamp(t, 0.0, 1.0);
        targetRPM = params.idleRPM + (params.maxRPM - params.idleRPM) * throttlePosition;
    }
    
    void setLoad(double l) { load = std::max(l, 0.1); }
    
    double getCurrentRPM() const { return currentRPM; }
    
    // Основной метод синтеза звука
    double process() {
        double dt = 1.0 / sampleRate;
        time += dt;
        
        // Обновление оборотов с инерцией
        double rpmChange = (targetRPM - currentRPM) * 0.01 * load;
        currentRPM += rpmChange;
        currentRPM = std::clamp(currentRPM, params.idleRPM * 0.5, params.maxRPM * 1.1);
        
        // Фаза вращения коленвала
        double angularVel = currentRPM * 2.0 * M_PI / 60.0;
        phase += angularVel * dt;
        if (phase > 2.0 * M_PI) phase -= 2.0 * M_PI;
        
        // Положение поршня (синусоидальное движение)
        double crankRadius = params.getStrokeM() / 2.0;
        pistonPosition = crankRadius * (1.0 - cos(phase));
        pistonVelocity = crankRadius * angularVel * sin(phase);
        
        // Давление в цилиндре
        double volume = params.getDisplacementM3() * (0.5 + 0.5 * cos(phase));
        volume = std::max(volume, params.getDisplacementM3() / params.compressionRatio);
        
        // Сжатие
        cylinderPressure = pow(params.compressionRatio * params.crankcaseVolume / 
                              (volume * 1e6 + 1e-9), 1.4);
        
        // Зажигание и сгорание
        double ignitionPhase = M_PI - params.sparkTiming * M_PI / 180.0;
        double distToIgnition = fabs(phase - ignitionPhase);
        
        if (distToIgnition < 0.1 && throttlePosition > 0.1 && !isCombusting) {
            isCombusting = true;
            combustionEnergy = params.fuelOctane / 100.0 * throttlePosition * 
                              (1.0 + noiseDist(rng) * 0.1);
        }
        
        // Моделирование сгорания
        double combustionSound = 0;
        if (isCombusting) {
            combustionSound = combustionEnergy * exp(-distToIgnition * 10.0);
            if (distToIgnition > 0.3) isCombusting = false;
        }
        
        // Выпускной звук
        double exhaustFreq = currentRPM / 60.0 * params.numCylinders;
        double exhaustSound = 0;
        
        // Основной тон выхлопа
        for (int h = 1; h <= 8; h++) {
            double harmonicFreq = exhaustFreq * h;
            double amplitude = 1.0 / (h * h);
            
            // Фильтрация глушителем
            double filterFactor = 1.0 / (1.0 + h * h * params.mufflerVolume / 500.0);
            amplitude *= filterFactor;
            
            exhaustSound += amplitude * sin(h * phase);
        }
        
        // Механические шумы
        double mechanicalNoise = 0;
        
        // Стук поршня
        mechanicalNoise += 0.3 * sin(2 * phase) * (pistonVelocity > 0 ? 1 : 0);
        
        // Шум трения
        mechanicalNoise += noiseDist(rng) * 0.05 * (currentRPM / params.maxRPM);
        
        // Лепестковые клапаны
        double reedValveFreq = exhaustFreq * 2;
        double reedSound = params.reedValveStiffness * 0.2 * sin(reedValveFreq * time);
        reedSound *= (throttlePosition > 0.2 ? 1 : 0);
        
        // Цепь (дополнительный шум)
        double chainFreq = currentRPM / 60.0 * 40.0; // 40 зубьев ведущей звездочки
        double chainSound = 0.1 * sin(chainFreq * time);
        chainSound += noiseDist(rng) * 0.02;
        
        // Смешивание всех компонентов
        double output = 0;
        output += exhaustSound * 0.6;
        output += combustionSound * 0.8;
        output += mechanicalNoise * 0.3;
        output += reedSound * 0.2;
        output += chainSound * 0.15;
        
        // Нормализация
        output *= (currentRPM / params.maxRPM) * 0.5;
        
        return output;
    }
    
    void reset() {
        currentRPM = params.idleRPM;
        targetRPM = params.idleRPM;
        phase = 0;
        time = 0;
    }
};

} // namespace chainsaw

#endif // CHAINSAW_ENGINE_H
