#include "tube_amplifier.h"
#include <cmath>
#include <algorithm>

TubeAmplifier::TubeAmplifier() 
    : grid_voltage(0.0), plate_current(0.0), plate_voltage_actual(250.0),
      cathode_voltage(0.0), tube_temperature(20.0), is_warmed_up(false),
      warmup_time(0.0) {
    reset();
}

void TubeAmplifier::setParams(const TubeParams& p) {
    params = p;
}

TubeParams TubeAmplifier::getParams() const {
    return params;
}

double TubeAmplifier::calculatePlateCurrent(double vg, double vp) {
    // Child-Langmuir law for triode: Ip = K * (Vg + Vp/mu)^1.5
    double effective_voltage = vg + vp / params.mu;
    
    if (effective_voltage <= 0) {
        return 0.0;
    }
    
    // K factor derived from transconductance
    double K = params.gm / (1.5 * std::pow(params.mu, 0.5));
    
    return K * std::pow(effective_voltage, 1.5);
}

double TubeAmplifier::applySoftClipping(double input) {
    // Soft clipping based on tube saturation characteristics
    double threshold = params.plate_voltage * 0.8;
    
    if (input > threshold) {
        return threshold + (input - threshold) / (1.0 + (input - threshold) * 0.1);
    } else if (input < -threshold) {
        return -threshold + (input + threshold) / (1.0 + std::abs(input + threshold) * 0.1);
    }
    
    return input;
}

double TubeAmplifier::transformSaturation(double input) {
    // Simulate output transformer saturation
    double saturation_level = params.plate_voltage * 0.9;
    return std::tanh(input / saturation_level) * saturation_level;
}

double TubeAmplifier::process(double input) {
    // Apply temperature-dependent gain (cold tubes have lower emission)
    double temp_factor = is_warmed_up ? 1.0 : (tube_temperature - 20.0) / (150.0 - 20.0);
    temp_factor = std::max(0.1, std::min(1.0, temp_factor));
    
    // Grid voltage includes input signal and bias
    grid_voltage = input * temp_factor + params.grid_bias;
    
    // Calculate plate current using tube characteristics
    plate_current = calculatePlateCurrent(grid_voltage, params.plate_voltage);
    
    // Calculate cathode voltage (self-bias)
    cathode_voltage = plate_current * params.cathode_resistor;
    
    // Adjust grid voltage for cathode bias
    grid_voltage -= cathode_voltage;
    
    // Recalculate with bias correction
    plate_current = calculatePlateCurrent(grid_voltage, params.plate_voltage);
    
    // Calculate actual plate voltage
    plate_voltage_actual = params.plate_voltage - plate_current * params.plate_resistor;
    
    // Output is the plate voltage variation
    double output = (plate_voltage_actual - params.plate_voltage * 0.5) * params.mu / 100.0;
    
    // Apply soft clipping (tube saturation)
    output = applySoftClipping(output);
    
    // Apply transformer saturation
    output = transformSaturation(output);
    
    // Add subtle tube noise (thermal noise, shot noise)
    double thermal_noise = 0.001 * temp_factor * (std::rand() % 1000 - 500) / 500.0;
    output += thermal_noise;
    
    return output;
}

void TubeAmplifier::reset() {
    grid_voltage = params.grid_bias;
    plate_current = 0.0;
    plate_voltage_actual = params.plate_voltage;
    cathode_voltage = 0.0;
    tube_temperature = 20.0;
    is_warmed_up = false;
    warmup_time = 0.0;
}

void TubeAmplifier::updateWarmup(double dt) {
    warmup_time += dt;
    
    // Exponential warmup curve
    double target_temp = 150.0; // Operating temperature in Celsius
    double time_constant = 30.0; // 30 seconds to warm up
    
    tube_temperature = target_temp * (1.0 - std::exp(-warmup_time / time_constant));
    
    // Tube is considered warmed up at 90% of operating temperature
    if (tube_temperature >= target_temp * 0.9) {
        is_warmed_up = true;
    }
}
