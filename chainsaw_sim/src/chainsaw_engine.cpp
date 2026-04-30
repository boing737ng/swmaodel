#include "chainsaw_engine.h"
#include <cmath>

ChainsawEngine::ChainsawEngine() 
    : rng(42), noise_dist(0.0, 0.1),
      current_rpm(0.0), target_rpm(0.0), throttle_position(0.0),
      piston_position(0.0), crank_angle(0.0),
      chamber_pressure(1.0), chamber_temperature(300.0), is_firing(false) {
    reset();
}

void ChainsawEngine::setParams(const ChainsawParams& p) {
    params = p;
}

ChainsawParams ChainsawEngine::getParams() const {
    return params;
}

void ChainsawEngine::setThrottle(double position) {
    throttle_position = std::max(0.0, std::min(1.0, position));
    target_rpm = params.idle_rpm + (params.max_rpm - params.idle_rpm) * throttle_position;
}

void ChainsawEngine::updateRPM(double dt) {
    // Simple inertia model for RPM changes
    double rpm_change_rate = 5000.0; // RPM per second
    if (current_rpm < target_rpm) {
        current_rpm += rpm_change_rate * dt * throttle_position;
        if (current_rpm > target_rpm) current_rpm = target_rpm;
    } else {
        current_rpm -= rpm_change_rate * dt * (1.0 - throttle_position * 0.5);
        if (current_rpm < target_rpm) current_rpm = target_rpm;
    }
    
    // Ensure minimum RPM
    if (current_rpm < params.idle_rpm * 0.8) {
        current_rpm = params.idle_rpm * 0.8;
    }
}

double ChainsawEngine::calculateIndicatedPower() {
    // Calculate indicated power based on engine parameters
    double displacement_m3 = params.displacement_cc * 1e-6;
    double mean_effective_pressure = params.compression_ratio * 0.8; // Simplified MEP
    double power_strokes_per_sec = (current_rpm / 60.0) * 0.5; // Two-stroke: 1 power stroke per rev
    
    return mean_effective_pressure * displacement_m3 * power_strokes_per_sec * 1000.0;
}

double ChainsawEngine::calculateFrictionLosses() {
    // Friction losses increase with RPM
    double base_friction = 0.1;
    double rpm_factor = current_rpm / params.max_rpm;
    return base_friction * (1.0 + rpm_factor * rpm_factor);
}

double ChainsawEngine::calculateExhaustPulse(double angle) {
    // Model exhaust pulse based on port timing and combustion
    double pulse = 0.0;
    
    // Exhaust port opens at specific crank angle
    double exhaust_open = 180.0 - params.exhaust_port_duration / 2.0;
    double exhaust_close = 180.0 + params.exhaust_port_duration / 2.0;
    
    if (angle >= exhaust_open && angle <= exhaust_close) {
        // Pulse shape based on combustion pressure
        double relative_angle = (angle - exhaust_open) / params.exhaust_port_duration;
        pulse = std::sin(relative_angle * PI) * chamber_pressure;
        
        // Add harmonics based on muffler volume
        double muffler_factor = 400.0 / params.muffler_volume_cc;
        pulse *= (1.0 + 0.3 * std::sin(angle * muffler_factor * 0.1));
    }
    
    return pulse;
}

double ChainsawEngine::calculateIntakePulse(double angle) {
    // Model intake pulse
    double pulse = 0.0;
    
    double transfer_open = 360.0 - params.transfer_port_duration / 2.0;
    double transfer_close = params.transfer_port_duration / 2.0;
    
    bool in_intake = (angle >= transfer_open || angle <= transfer_close);
    
    if (in_intake) {
        double relative_angle = fmod(angle + 180.0, 360.0) / params.transfer_port_duration;
        pulse = -0.3 * std::sin(relative_angle * PI) * params.crankcase_volume_cc / 30.0;
    }
    
    return pulse;
}

double ChainsawEngine::calculateMechanicalNoise(double rpm) {
    // Mechanical noise from piston, crankshaft, bearings
    double base_noise = noise_dist(rng);
    double rpm_factor = rpm / params.max_rpm;
    
    // Piston slap frequency
    double piston_freq = rpm / 60.0;
    double piston_slap = 0.2 * std::sin(2.0 * PI * piston_freq * crank_angle / 360.0);
    
    // Bearing noise
    double bearing_noise = 0.1 * std::sin(4.0 * PI * piston_freq * crank_angle / 360.0);
    
    return base_noise * (0.5 + rpm_factor) + piston_slap + bearing_noise;
}

double ChainsawEngine::calculateChainNoise(double rpm) {
    // Chain noise based on tension and bar length
    double chain_freq = rpm / 60.0 * params.bar_length_mm / 400.0;
    double tension_factor = std::abs(params.chain_tension - 1.0) + 0.5;
    
    double chain_rattle = 0.15 * tension_factor * noise_dist(rng);
    double chain_whine = 0.1 * std::sin(2.0 * PI * chain_freq * crank_angle / 360.0);
    
    return chain_rattle + chain_whine;
}

double ChainsawEngine::calculateMufflerResonance(double freq) {
    // Helmholtz resonance of muffler
    double helmholtz_freq = 200.0 * std::sqrt(400.0 / params.muffler_volume_cc);
    double Q = 5.0; // Quality factor
    
    double ratio = freq / helmholtz_freq;
    double resonance = 1.0 / std::sqrt(std::pow(1.0 - ratio * ratio, 2) + std::pow(ratio / Q, 2));
    
    return resonance;
}

double ChainsawEngine::process() {
    // Update crank angle
    double rpm_per_sample = current_rpm / 60.0 / SAMPLE_RATE;
    crank_angle = fmod(crank_angle + rpm_per_sample * 360.0, 360.0);
    
    // Update combustion chamber state
    double compression_phase = crank_angle < 180.0 ? crank_angle / 180.0 : 0.0;
    chamber_pressure = 1.0 + (params.compression_ratio - 1.0) * std::pow(compression_phase, 1.4);
    
    // Check ignition
    double ignition_angle = 360.0 - params.ignition_timing;
    if (crank_angle > ignition_angle && crank_angle < ignition_angle + 10.0) {
        is_firing = true;
        chamber_pressure *= 3.0; // Combustion pressure spike
    } else if (crank_angle > 200.0) {
        is_firing = false;
    }
    
    // Calculate exhaust pulse (main sound source)
    double exhaust_pulse = calculateExhaustPulse(crank_angle);
    double intake_pulse = calculateIntakePulse(crank_angle);
    
    // Combine pulses
    double engine_sound = exhaust_pulse * 0.7 + intake_pulse * 0.3;
    
    // Apply muffler resonance filtering
    double fundamental_freq = current_rpm / 60.0;
    double muffler_effect = calculateMufflerResonance(fundamental_freq);
    engine_sound *= muffler_effect;
    
    // Add mechanical noise
    double mech_noise = calculateMechanicalNoise(current_rpm);
    double chain_noise = calculateChainNoise(current_rpm);
    
    // Fuel mixture effect (oil ratio affects smoothness)
    double mixture_smoothness = params.oil_ratio / 50.0;
    engine_sound *= (0.8 + 0.2 * mixture_smoothness);
    
    // Octane rating affects knock
    double knock_factor = std::max(0.0, (95.0 - params.octane_rating) / 20.0);
    if (knock_factor > 0 && is_firing) {
        engine_sound += knock_factor * noise_dist(rng) * 0.5;
    }
    
    // Valve spring stiffness affects high-frequency content
    double hf_content = params.valve_spring_stiffness * 0.1;
    engine_sound += hf_content * std::sin(2.0 * PI * fundamental_freq * 4.0 * crank_angle / 360.0);
    
    // Combine all components
    double output = engine_sound + mech_noise * 0.3 + chain_noise * 0.2;
    
    // Normalize to prevent clipping
    output *= 0.3;
    
    return output;
}

void ChainsawEngine::reset() {
    current_rpm = params.idle_rpm;
    target_rpm = params.idle_rpm;
    throttle_position = 0.0;
    piston_position = 0.0;
    crank_angle = 0.0;
    chamber_pressure = 1.0;
    chamber_temperature = 300.0;
    is_firing = false;
}
