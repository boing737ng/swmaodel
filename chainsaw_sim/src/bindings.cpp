#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "audio_engine.h"

namespace py = pybind11;

PYBIND11_MODULE(chainsaw_cpp, m) {
    // ChainsawParams
    py::class_<ChainsawParams>(m, "ChainsawParams")
        .def(py::init<>())
        .def_readwrite("displacement_cc", &ChainsawParams::displacement_cc)
        .def_readwrite("bore_mm", &ChainsawParams::bore_mm)
        .def_readwrite("stroke_mm", &ChainsawParams::stroke_mm)
        .def_readwrite("compression_ratio", &ChainsawParams::compression_ratio)
        .def_readwrite("max_rpm", &ChainsawParams::max_rpm)
        .def_readwrite("idle_rpm", &ChainsawParams::idle_rpm)
        .def_readwrite("exhaust_port_duration", &ChainsawParams::exhaust_port_duration)
        .def_readwrite("transfer_port_duration", &ChainsawParams::transfer_port_duration)
        .def_readwrite("ignition_timing", &ChainsawParams::ignition_timing)
        .def_readwrite("octane_rating", &ChainsawParams::octane_rating)
        .def_readwrite("oil_ratio", &ChainsawParams::oil_ratio)
        .def_readwrite("crankcase_volume_cc", &ChainsawParams::crankcase_volume_cc)
        .def_readwrite("valve_spring_stiffness", &ChainsawParams::valve_spring_stiffness)
        .def_readwrite("muffler_volume_cc", &ChainsawParams::muffler_volume_cc)
        .def_readwrite("chain_tension", &ChainsawParams::chain_tension)
        .def_readwrite("bar_length_mm", &ChainsawParams::bar_length_mm);

    // TubeParams
    py::class_<TubeParams>(m, "TubeParams")
        .def(py::init<>())
        .def_readwrite("mu", &TubeParams::mu)
        .def_readwrite("rp", &TubeParams::rp)
        .def_readwrite("gm", &TubeParams::gm)
        .def_readwrite("heater_voltage", &TubeParams::heater_voltage)
        .def_readwrite("plate_voltage", &TubeParams::plate_voltage)
        .def_readwrite("grid_bias", &TubeParams::grid_bias)
        .def_readwrite("cathode_resistor", &TubeParams::cathode_resistor)
        .def_readwrite("plate_resistor", &TubeParams::plate_resistor)
        .def_readwrite("grid_resistor", &TubeParams::grid_resistor);

    // DigitalParams
    py::class_<DigitalParams>(m, "DigitalParams")
        .def(py::init<>())
        .def_readwrite("jpeg_quality", &DigitalParams::jpeg_quality)
        .def_readwrite("dct_block_size", &DigitalParams::dct_block_size)
        .def_readwrite("bit_depth", &DigitalParams::bit_depth)
        .def_readwrite("sample_rate_reduction", &DigitalParams::sample_rate_reduction)
        .def_readwrite("waveshaper_type", &DigitalParams::waveshaper_type)
        .def_readwrite("drive", &DigitalParams::drive)
        .def_readwrite("ring_mod_freq", &DigitalParams::ring_mod_freq)
        .def_readwrite("downsample_factor", &DigitalParams::downsample_factor);

    // ThrottlePoint
    py::class_<ThrottlePoint>(m, "ThrottlePoint")
        .def(py::init<>())
        .def_readwrite("time", &ThrottlePoint::time)
        .def_readwrite("position", &ThrottlePoint::position);

    // AudioEngine
    py::class_<AudioEngine>(m, "AudioEngine")
        .def(py::init<>())
        .def("set_chainsaw_params", &AudioEngine::setChainsawParams)
        .def("set_tube_params", &AudioEngine::setTubeParams)
        .def("set_digital_params", &AudioEngine::setDigitalParams)
        .def("set_throttle_curve", &AudioEngine::setThrottleCurve)
        .def("generate_audio", &AudioEngine::generateAudio)
        .def("export_to_wav", &AudioEngine::exportToWAV)
        .def("export_to_mp3", &AudioEngine::exportToMP3)
        .def("get_sample_rate", &AudioEngine::getSampleRate)
        .def("reset", &AudioEngine::reset);
}
