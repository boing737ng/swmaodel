// C++ main с использованием pybind11 для Python bindings
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <pybind11/numpy.h>

#include "chainsaw_engine.h"
#include "tube_amplifier.h"
#include "digital_processor.h"
#include "audio_engine.h"

namespace py = pybind11;

PYBIND11_MODULE(chainsaw_cpp, m) {
    m.doc() = "ChainSaw Sound Simulator - C++ Backend";
    
    // ChainsawEngine
    py::class_<chainsaw::ChainsawEngine>(m, "ChainsawEngine")
        .def(py::init<double>(), py::arg("sample_rate") = 192000.0)
        .def("set_param", &chainsaw::ChainsawEngine::setParams)
        .def("get_params", &chainsaw::ChainsawEngine::getParams)
        .def("set_throttle", &chainsaw::ChainsawEngine::setThrottle)
        .def("get_current_rpm", &chainsaw::ChainsawEngine::getCurrentRPM)
        .def("process", &chainsaw::ChainsawEngine::process)
        .def("reset", &chainsaw::ChainsawEngine::reset);
    
    // EngineParams
    py::class_<chainsaw::ChainsawEngine::EngineParams>(m, "EngineParams")
        .def(py::init<>())
        .def_readwrite("displacement", &chainsaw::ChainsawEngine::EngineParams::displacement)
        .def_readwrite("bore", &chainsaw::ChainsawEngine::EngineParams::bore)
        .def_readwrite("stroke", &chainsaw::ChainsawEngine::EngineParams::stroke)
        .def_readwrite("compression_ratio", &chainsaw::ChainsawEngine::EngineParams::compressionRatio)
        .def_readwrite("max_rpm", &chainsaw::ChainsawEngine::EngineParams::maxRPM)
        .def_readwrite("idle_rpm", &chainsaw::ChainsawEngine::EngineParams::idleRPM)
        .def_readwrite("num_cylinders", &chainsaw::ChainsawEngine::EngineParams::numCylinders)
        .def_readwrite("exhaust_port_timing", &chainsaw::ChainsawEngine::EngineParams::exhaustPortTiming)
        .def_readwrite("transfer_port_timing", &chainsaw::ChainsawEngine::EngineParams::transferPortTiming)
        .def_readwrite("spark_timing", &chainsaw::ChainsawEngine::EngineParams::sparkTiming)
        .def_readwrite("fuel_octane", &chainsaw::ChainsawEngine::EngineParams::fuelOctane)
        .def_readwrite("oil_ratio", &chainsaw::ChainsawEngine::EngineParams::oilRatio)
        .def_readwrite("crankcase_volume", &chainsaw::ChainsawEngine::EngineParams::crankcaseVolume)
        .def_readwrite("reed_valve_stiffness", &chainsaw::ChainsawEngine::EngineParams::reedValveStiffness)
        .def_readwrite("muffler_volume", &chainsaw::ChainsawEngine::EngineParams::mufflerVolume);
    
    // TubeAmplifier
    py::class_<chainsaw::TubeAmplifier>(m, "TubeAmplifier")
        .def(py::init<double>(), py::arg("sample_rate") = 192000.0)
        .def("set_param", &chainsaw::TubeAmplifier::setParams)
        .def("get_params", &chainsaw::TubeAmplifier::getParams)
        .def("process", &chainsaw::TubeAmplifier::process)
        .def("process_cascade", &chainsaw::TubeAmplifier::processCascade, 
             py::arg("input"), py::arg("stages") = 2)
        .def("reset", &chainsaw::TubeAmplifier::reset);
    
    // TubeParams
    py::class_<chainsaw::TubeAmplifier::TubeParams>(m, "TubeParams")
        .def(py::init<>())
        .def_readwrite("mu", &chainsaw::TubeAmplifier::TubeParams::mu)
        .def_readwrite("rp", &chainsaw::TubeAmplifier::TubeParams::rp)
        .def_readwrite("transconductance", &chainsaw::TubeAmplifier::TubeParams::transconductance)
        .def_readwrite("heater_voltage", &chainsaw::TubeAmplifier::TubeParams::heaterVoltage)
        .def_readwrite("plate_voltage", &chainsaw::TubeAmplifier::TubeParams::plateVoltage)
        .def_readwrite("grid_bias", &chainsaw::TubeAmplifier::TubeParams::gridBias)
        .def_readwrite("cathode_resistor", &chainsaw::TubeAmplifier::TubeParams::cathodeResistor)
        .def_readwrite("plate_resistor", &chainsaw::TubeAmplifier::TubeParams::plateResistor)
        .def_readwrite("grid_resistor", &chainsaw::TubeAmplifier::TubeParams::gridResistor)
        .def_readwrite("input_capacitance", &chainsaw::TubeAmplifier::TubeParams::inputCapacitance)
        .def_readwrite("output_capacitance", &chainsaw::TubeAmplifier::TubeParams::outputCapacitance)
        .def_readwrite("interelectrode_capacitance", &chainsaw::TubeAmplifier::TubeParams::interelectrodeCapacitance);
    
    // DigitalProcessor
    py::class_<chainsaw::DigitalProcessor>(m, "DigitalProcessor")
        .def(py::init<double>(), py::arg("sample_rate") = 192000.0)
        .def("set_param", &chainsaw::DigitalProcessor::setParams)
        .def("get_params", &chainsaw::DigitalProcessor::getParams)
        .def("process", &chainsaw::DigitalProcessor::process)
        .def("reset", &chainsaw::DigitalProcessor::reset);
    
    // ProcessorParams
    py::class_<chainsaw::DigitalProcessor::ProcessorParams>(m, "ProcessorParams")
        .def(py::init<>())
        .def_readwrite("jpeg_quality", &chainsaw::DigitalProcessor::ProcessorParams::jpegQuality)
        .def_readwrite("jpeg_block_size", &chainsaw::DigitalProcessor::ProcessorParams::jpegBlockSize)
        .def_readwrite("bit_depth", &chainsaw::DigitalProcessor::ProcessorParams::bitDepth)
        .def_readwrite("downsample_factor", &chainsaw::DigitalProcessor::ProcessorParams::downsampleFactor)
        .def_readwrite("shaping_amount", &chainsaw::DigitalProcessor::ProcessorParams::shapingAmount)
        .def_readwrite("shaping_type", &chainsaw::DigitalProcessor::ProcessorParams::shapingType)
        .def_readwrite("ring_mod_freq", &chainsaw::DigitalProcessor::ProcessorParams::ringModFreq)
        .def_readwrite("ring_mod_depth", &chainsaw::DigitalProcessor::ProcessorParams::ringModDepth)
        .def_readwrite("enable_jpeg", &chainsaw::DigitalProcessor::ProcessorParams::enableJPEG)
        .def_readwrite("enable_bitcrush", &chainsaw::DigitalProcessor::ProcessorParams::enableBitcrush)
        .def_readwrite("enable_downsample", &chainsaw::DigitalProcessor::ProcessorParams::enableDownsample)
        .def_readwrite("enable_waveshape", &chainsaw::DigitalProcessor::ProcessorParams::enableWaveShape)
        .def_readwrite("enable_ringmod", &chainsaw::DigitalProcessor::ProcessorParams::enableRingMod);
    
    // AudioEngine
    py::class_<chainsaw::AudioEngine>(m, "AudioEngine")
        .def(py::init<double>(), py::arg("sample_rate") = 192000.0)
        .def("set_sample_rate", &chainsaw::AudioEngine::setSampleRate)
        .def("get_sample_rate", &chainsaw::AudioEngine::getSampleRate)
        .def("set_engine_params", &chainsaw::AudioEngine::setEngineParams)
        .def("get_engine_params", &chainsaw::AudioEngine::getEngineParams)
        .def("set_tube_params", &chainsaw::AudioEngine::setTubeParams)
        .def("get_tube_params", &chainsaw::AudioEngine::getTubeParams)
        .def("set_digital_params", &chainsaw::AudioEngine::setDigitalParams)
        .def("get_digital_params", &chainsaw::AudioEngine::getDigitalParams)
        .def("set_throttle_curve", &chainsaw::AudioEngine::setThrottleCurve)
        .def("add_throttle_point", &chainsaw::AudioEngine::addThrottlePoint)
        .def("clear_throttle_curve", &chainsaw::AudioEngine::clearThrottleCurve)
        .def("process", &chainsaw::AudioEngine::process)
        .def("generate", &chainsaw::AudioEngine::generate)
        .def("export_wav", &chainsaw::AudioEngine::exportWAV)
        .def("export_mp3", &chainsaw::AudioEngine::exportMP3)
        .def("reset", &chainsaw::AudioEngine::reset);
}
