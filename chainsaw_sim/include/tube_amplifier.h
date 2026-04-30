#ifndef TUBE_AMPLIFIER_H
#define TUBE_AMPLIFIER_H

#include <cmath>
#include <vector>

struct TubeParams {
    // Tube parameters (9 total)
    double mu = 100.0;              // Amplification factor
    double rp = 62500.0;            // Plate resistance in ohms
    double gm = 0.0016;             // Transconductance in A/V
    double heater_voltage = 6.3;    // Heater voltage in V
    double plate_voltage = 250.0;   // Plate voltage in V
    double grid_bias = -1.5;        // Grid bias voltage in V
    double cathode_resistor = 1500.0; // Cathode resistor in ohms
    double plate_resistor = 100000.0; // Plate resistor in ohms
    double grid_resistor = 470000.0;  // Grid resistor in ohms
};

class TubeAmplifier {
private:
    TubeParams params;
    
    // State variables
    double grid_voltage;
    double plate_current;
    double plate_voltage_actual;
    double cathode_voltage;
    
    // Temperature simulation
    double tube_temperature;
    bool is_warmed_up;
    double warmup_time;
    
    const double SAMPLE_RATE = 192000.0;
    const double BOLTZMANN = 8.617e-5; // eV/K
    
    // Calculate tube characteristics using Child-Langmuir law
    double calculatePlateCurrent(double vg, double vp);
    
    // Apply soft clipping based on tube saturation
    double applySoftClipping(double input);
    
    // Simulate transformer saturation
    double transformSaturation(double input);
    
public:
    TubeAmplifier();
    void setParams(const TubeParams& p);
    TubeParams getParams() const;
    
    // Process one sample
    double process(double input);
    
    // Reset tube state
    void reset();
    
    // Simulate warmup (call once per second of simulated time)
    void updateWarmup(double dt);
    
    bool isWarmedUp() const { return is_warmed_up; }
};

#endif // TUBE_AMPLIFIER_H
