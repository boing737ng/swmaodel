#ifndef TUBE_AMPLIFIER_H
#define TUBE_AMPLIFIER_H

#include <cmath>
#include <algorithm>
#include <array>

namespace chainsaw {

// Физически точная модель лампового каскада
class TubeAmplifier {
public:
    // Параметры лампы (7-9 параметров)
    struct TubeParams {
        double mu = 100.0;           // Коэффициент усиления
        double rp = 62500.0;         // Внутреннее сопротивление анода (Ом)
        double transconductance = 1.6e-3; // Крутизна характеристики (A/V)
        double heaterVoltage = 6.3;  // Напряжение накала (В)
        double plateVoltage = 250.0; // Анодное напряжение (В)
        double gridBias = -1.5;      // Смещение сетки (В)
        double cathodeResistor = 1500.0; // Катодный резистор (Ом)
        double plateResistor = 100000.0; // Анодный резистор (Ом)
        double gridResistor = 1000000.0; // Сеточный резистор (Ом)
        
        // Паразитные параметры
        double inputCapacitance = 50e-12;  // Входная емкость (Ф)
        double outputCapacitance = 7e-12;  // Выходная емкость (Ф)
        double interelectrodeCapacitance = 1.5e-12; // Межэлектродная емкость
    };

private:
    TubeParams params;
    double sampleRate;
    
    // Состояние фильтра
    std::array<double, 4> x_hist{};  // История входа
    std::array<double, 4> y_hist{};  // История выхода
    
    // Рабочая точка
    double quiescentCurrent;
    double quiescentPlateVoltage;
    
    // Нелинейная характеристика
    double gridCutoff;
    
public:
    TubeAmplifier(double sr = 192000.0) 
        : params(), sampleRate(sr), quiescentCurrent(0), 
          quiescentPlateVoltage(0), gridCutoff(-params.mu / 20.0) {}
    
    void setParams(const TubeParams& p) { 
        params = p;
        gridCutoff = -params.mu / 20.0;
        calculateOperatingPoint();
    }
    
    const TubeParams& getParams() const { return params; }
    
    void calculateOperatingPoint() {
        // Расчет рабочей точки
        quiescentCurrent = -params.gridBias / params.cathodeResistor;
        quiescentPlateVoltage = params.plateVoltage - quiescentCurrent * params.plateResistor;
    }
    
    // Модель триода с нелинейной характеристикой
    double triodeModel(double gridVoltage) {
        // Упрощенная модель триода по уравнению Чайлда-Ленгмюра
        double effectiveGridVoltage = gridVoltage - params.gridBias;
        
        // Ограничение по отсечке
        if (effectiveGridVoltage < gridCutoff) {
            return 0;
        }
        
        // Нелинейная характеристика (3/2 степень)
        double exponent = 1.5;
        double normalizedVoltage = (effectiveGridVoltage - gridCutoff) / (-gridCutoff);
        normalizedVoltage = std::max(0.0, normalizedVoltage);
        
        double plateCurrent = pow(normalizedVoltage, exponent) * quiescentCurrent;
        
        // Ограничение по насыщению
        double maxCurrent = params.plateVoltage / params.plateResistor;
        plateCurrent = std::min(plateCurrent, maxCurrent);
        
        return plateCurrent;
    }
    
    // Применение нелинейности лампы
    double applyNonlinearity(double input) {
        // Преобразование входного напряжения в напряжение сетки
        double gridVolts = input * 0.1 + params.gridBias;
        
        // Расчет тока анода
        double plateCurrent = triodeModel(gridVolts);
        
        // Выходное напряжение (падение на анодном резисторе)
        double output = params.plateVoltage - plateCurrent * params.plateResistor;
        
        // Нормализация к рабочему диапазону
        output = (output - quiescentPlateVoltage) / quiescentPlateVoltage;
        
        // Мягкое ограничение (saturation)
        double softClip = std::tanh(output * 2.0) / 2.0;
        
        return softClip;
    }
    
    // IIR фильтр для моделирования частотной характеристики
    double applyFrequencyResponse(double input) {
        // Коэффициенты фильтра низких частот (эффект межэлектродных емкостей)
        double fc = 1.0 / (2.0 * M_PI * params.outputCapacitance * params.plateResistor);
        double rc = 1.0 / (2.0 * M_PI * fc);
        double alpha = rc / (rc + 1.0 / sampleRate);
        
        // Простой ФНЧ первого порядка
        double output = alpha * input + (1 - alpha) * y_hist[0];
        
        // Сдвиг истории
        y_hist[3] = y_hist[2];
        y_hist[2] = y_hist[1];
        y_hist[1] = y_hist[0];
        y_hist[0] = output;
        
        return output;
    }
    
    // Основной процесс обработки
    double process(double input) {
        // Частотная коррекция
        double filtered = applyFrequencyResponse(input);
        
        // Нелинейное преобразование лампы
        double distorted = applyNonlinearity(filtered);
        
        // Выходной разделительный конденсатор (ФВЧ)
        double couplingAlpha = 1.0 / (1.0 + 1.0 / (2.0 * M_PI * 20.0 * 1e-6 * 100000 * sampleRate));
        double output = couplingAlpha * (distorted - x_hist[0]);
        
        // Обновление истории
        x_hist[3] = x_hist[2];
        x_hist[2] = x_hist[1];
        x_hist[1] = x_hist[0];
        x_hist[0] = distorted;
        
        return output * 2.0; // Небольшое усиление
    }
    
    // Каскад из нескольких ламп
    double processCascade(double input, int stages = 2) {
        double signal = input;
        for (int i = 0; i < stages; i++) {
            signal = process(signal);
        }
        return signal;
    }
    
    void reset() {
        x_hist.fill(0);
        y_hist.fill(0);
    }
};

} // namespace chainsaw

#endif // TUBE_AMPLIFIER_H
