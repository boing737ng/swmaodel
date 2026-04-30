#ifndef CHAINSAW_ENGINE_H
#define CHAINSAW_ENGINE_H

#include <vector>
#include <cmath>
#include <random>

struct ChainsawParams {
    // Engine parameters (15 total)
    double displacement_cc = 50.0;        // Engine displacement in cc
    double bore_mm = 40.0;                // Cylinder bore in mm
    double stroke_mm = 38.0;              // Piston stroke in mm
    double compression_ratio = 10.0;      // Compression ratio
    double max_rpm = 13000.0;             // Maximum RPM
    double idle_rpm = 2800.0;             // Idle RPM
    double exhaust_port_duration = 120.0; // Exhaust port duration in degrees
    double transfer_port_duration = 110.0;// Transfer port duration in degrees
    double ignition_timing = 20.0;        // Ignition timing in degrees BTDC
    double octane_rating = 92.0;          // Fuel octane rating
    double oil_ratio = 50.0;              // Oil to fuel ratio (50:1)
    double crankcase_volume_cc = 30.0;    // Crankcase volume in cc
    double valve_spring_stiffness = 1.0;  // Valve spring stiffness (normalized)
    double muffler_volume_cc = 400.0;     // Muffler volume in cc
    double chain_tension = 1.0;           // Chain tension (normalized)
    double bar_length_mm = 400.0;         // Guide bar length in mm
};

class ChainsawEngine {
private:
    ChainsawParams params;
    std::mt19937 rng;
    std::normal_distribution<double> noise_dist;
    
    double current_rpm;
    double target_rpm;
    double throttle_position;
    double piston_position;
    double crank_angle;
    
    // Physical constants
    const double PI = 3.14159265358979323846;
    const double SAMPLE_RATE = 192000.0;
    
    // Combustion chamber state
    double chamber_pressure;
    double chamber_temperature;
    bool is_firing;
    
    double calculateIndicatedPower();
    double calculateFrictionLosses();
    double calculateExhaustPulse(double angle);
    double calculateIntakePulse(double angle);
    double calculateMechanicalNoise(double rpm);
    double calculateChainNoise(double rpm);
    double calculateMufflerResonance(double freq);
    
public:
    ChainsawEngine();
    void setParams(const ChainsawParams& p);
    ChainsawParams getParams() const;
    
    void setThrottle(double position); // 0.0 to 1.0
    void updateRPM(double dt);
    
    // Generate one sample at a time
    double process();
    
    // Reset engine state
    void reset();
    
    // Get current RPM
    double getCurrentRPM() const { return current_rpm; }
};

#endif // CHAINSAW_ENGINE_H
