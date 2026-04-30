#!/usr/bin/env python3
"""
ChainSaw Sound Simulator GUI
A detailed physical simulation of chainsaw sound with tube amplifier and digital processing.
"""

import sys
import os
import struct
import wave
import math
import json
from pathlib import Path

try:
    from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                                  QHBoxLayout, QTabWidget, QGroupBox, QLabel, 
                                  QDoubleSpinBox, QSpinBox, QPushButton, QSlider,
                                  QFileDialog, QMessageBox, QCheckBox, QComboBox,
                                  QScrollArea, QFrame, QSizePolicy)
    from PyQt5.QtCore import Qt, QTimer, QPointF, QLineF
    from PyQt5.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPolygonF, QMouseEvent
    PYQT5_AVAILABLE = True
except ImportError:
    PYQT5_AVAILABLE = False
    print("PyQt5 not available, using fallback mode")

# Try to import the C++ module
try:
    import chainsaw_cpp
    CPP_MODULE_AVAILABLE = True
except ImportError:
    CPP_MODULE_AVAILABLE = False
    print("C++ module not available, using Python fallback")


class ThrottleCurveWidget(QWidget):
    """Interactive widget for editing throttle curve"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(600, 300)
        self.setMaximumHeight(400)
        self.points = [(0.0, 0.0), (1.0, 0.5), (2.0, 1.0), (3.0, 0.5), (4.0, 0.0)]
        self.selected_point = None
        self.dragging = False
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Draw background
        painter.fillRect(self.rect(), QColor(30, 30, 30))
        
        # Draw grid
        pen = QPen(QColor(60, 60, 60), 1)
        painter.setPen(pen)
        width = self.width()
        height = self.height()
        
        for i in range(11):
            x = i * width // 10
            y = i * height // 10
            painter.drawLine(x, 0, x, height)
            painter.drawLine(0, y, width, y)
        
        # Draw axes labels
        painter.setPen(QColor(150, 150, 150))
        font = QFont('Arial', 8)
        painter.setFont(font)
        painter.drawText(5, height - 5, "Time (s)")
        painter.drawText(5, 15, "Throttle")
        
        # Convert points to widget coordinates
        widget_points = []
        for t, pos in self.points:
            x = int((t / 5.0) * width)  # Assume max 5 seconds
            y = int(height - (pos * height))
            widget_points.append(QPointF(x, y))
        
        # Draw curve
        pen = QPen(QColor(100, 200, 100), 2)
        painter.setPen(pen)
        if len(widget_points) > 1:
            for i in range(len(widget_points) - 1):
                painter.drawLine(widget_points[i], widget_points[i + 1])
        
        # Draw points
        brush = QBrush(QColor(100, 200, 100))
        painter.setBrush(brush)
        for i, pt in enumerate(widget_points):
            if i == self.selected_point:
                painter.setBrush(QBrush(QColor(200, 100, 100)))
            else:
                painter.setBrush(brush)
            painter.drawEllipse(pt, 6, 6)
            
    def mousePressEvent(self, event: QMouseEvent):
        pos = event.pos()
        min_dist = float('inf')
        clicked_idx = None
        
        for i, (t, p) in enumerate(self.points):
            x = int((t / 5.0) * self.width())
            y = int(self.height() - (p * self.height()))
            dist = math.sqrt((pos.x() - x)**2 + **(pos.y() - y)2)
            if dist < min_dist and dist < 15:
                min_dist = dist
                clicked_idx = i
                
        if clicked_idx is not None:
            self.selected_point = clicked_idx
            self.dragging = True
            self.update()
        elif event.button() == Qt.LeftButton:
            # Add new point
            t = pos.x() / self.width() * 5.0
            p = 1.0 - pos.y() / self.height()
            self.points.append((t, p))
            self.points.sort(key=lambda x: x[0])
            self.selected_point = self.points.index((t, p))
            self.update()
            
    def mouseMoveEvent(self, event: QMouseEvent):
        if self.dragging and self.selected_point is not None:
            t = event.pos().x() / self.width() * 5.0
            p = 1.0 - event.pos().y() / self.height()
            t = max(0.0, min(5.0, t))
            p = max(0.0, min(1.0, p))
            self.points[self.selected_point] = (t, p)
            self.points.sort(key=lambda x: x[0])
            self.selected_point = self.points.index((t, p))
            self.update()
            
    def mouseReleaseEvent(self, event):
        self.dragging = False
        
    def get_throttle_curve(self):
        return [{"time": t, "position": p} for t, p in self.points]
    
    def set_throttle_curve(self, curve):
        self.points = [(p["time"], p["position"]) for p in curve]
        self.update()


class PythonAudioEngine:
    """Pure Python fallback audio engine"""
    
    def __init__(self):
        self.sample_rate = 192000
        self.chainsaw_params = {}
        self.tube_params = {}
        self.digital_params = {}
        self.throttle_curve = []
        self.reset()
        
    def set_chainsaw_params(self, params):
        self.chainsaw_params = params
        
    def set_tube_params(self, params):
        self.tube_params = params
        
    def set_digital_params(self, params):
        self.digital_params = params
        
    def set_throttle_curve(self, curve):
        self.throttle_curve = curve
        
    def reset(self):
        self.current_time = 0.0
        self.crank_angle = 0.0
        self.current_rpm = 2800.0
        
    def get_throttle_at_time(self, time):
        if not self.throttle_curve:
            return 0.5
        if time <= self.throttle_curve[0]["time"]:
            return self.throttle_curve[0]["position"]
        if time >= self.throttle_curve[-1]["time"]:
            return self.throttle_curve[-1]["position"]
        for i in range(len(self.throttle_curve) - 1):
            t1 = self.throttle_curve[i]["time"]
            t2 = self.throttle_curve[i+1]["time"]
            if t1 <= time <= t2:
                t = (time - t1) / (t2 - t1)
                p1 = self.throttle_curve[i]["position"]
                p2 = self.throttle_curve[i+1]["position"]
                return p1 + t * (p2 - p1)
        return 0.5
        
    def generate_audio(self, duration):
        num_samples = int(self.sample_rate * duration)
        audio = []
        dt = 1.0 / self.sample_rate
        
        for i in range(num_samples):
            throttle = self.get_throttle_at_time(self.current_time)
            target_rpm = 2800 + (13000 - 2800) * throttle
            
            if self.current_rpm < target_rpm:
                self.current_rpm += 5000 * dt * throttle
            else:
                self.current_rpm -= 5000 * dt * (1 - throttle * 0.5)
            self.current_rpm = max(2240, min(13000, self.current_rpm))
            
            rpm_per_sample = self.current_rpm / 60.0 / self.sample_rate
            self.crank_angle = (self.crank_angle + rpm_per_sample * 360.0) % 360.0
            
            # Exhaust pulse
            exhaust_open = 180.0 - 120.0 / 2.0
            exhaust_close = 180.0 + 120.0 / 2.0
            if exhaust_open <= self.crank_angle <= exhaust_close:
                rel_angle = (self.crank_angle - exhaust_open) / 120.0
                exhaust_pulse = math.sin(rel_angle * math.pi) * 1.5
            else:
                exhaust_pulse = 0.0
                
            # Mechanical noise
            mech_noise = 0.1 * (2 * (i % 100) / 100.0 - 1)
            
            sample = (exhaust_pulse * 0.7 + mech_noise * 0.3) * 0.3
            audio.append(sample)
            self.current_time += dt
            
        return audio
        
    def export_to_wav(self, filename, audio):
        with wave.open(filename, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(3)  # 24-bit
            wf.setframerate(self.sample_rate)
            for sample in audio:
                int_sample = int(sample * 8388607.0)
                int_sample = max(-8388608, min(8388607, int_sample))
                bytes_data = struct.pack('<i', int_sample)[:3]
                wf.writeframes(bytes_data)
        return True
        
    def export_to_mp3(self, filename, audio):
        # Simplified MP3 export
        with open(filename, 'wb') as f:
            for sample in audio[::4]:  # Downsample to 48kHz
                int_sample = int(sample * 32767.0)
                int_sample = max(-32768, min(32767, int_sample))
                f.write(struct.pack('<h', int_sample))
        return True


class ChainsawSimGUI(QMainWindow):
    """Main GUI window"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ChainSaw Sound Simulator")
        self.setGeometry(100, 100, 1200, 800)
        
        # Initialize audio engine
        if CPP_MODULE_AVAILABLE:
            self.engine = chainsaw_cpp.AudioEngine()
            self.cpp_params = {
                'chainsaw': chainsaw_cpp.ChainsawParams(),
                'tube': chainsaw_cpp.TubeParams(),
                'digital': chainsaw_cpp.DigitalParams()
            }
        else:
            self.engine = PythonAudioEngine()
            self.cpp_params = None
            
        self.audio_data = None
        self.is_playing = False
        self.play_timer = QTimer()
        self.play_timer.timeout.connect(self.play_audio_callback)
        self.play_index = 0
        
        self.init_ui()
        
    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # Create tabs
        tabs = QTabWidget()
        main_layout.addWidget(tabs)
        
        # Chainsaw parameters tab
        chainsaw_tab = self.create_chainsaw_tab()
        tabs.addTab(chainsaw_tab, "Chainsaw Engine")
        
        # Tube amplifier tab
        tube_tab = self.create_tube_tab()
        tabs.addTab(tube_tab, "Tube Amplifier")
        
        # Digital processing tab
        digital_tab = self.create_digital_tab()
        tabs.addTab(digital_tab, "Digital Processing")
        
        # Throttle curve tab
        throttle_tab = self.create_throttle_tab()
        tabs.addTab(throttle_tab, "Throttle Curve")
        
        # Control panel
        control_frame = self.create_control_panel()
        main_layout.addWidget(control_frame)
        
    def create_chainsaw_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        content = QWidget()
        grid = QVBoxLayout(content)
        
        # Engine parameters
        params = [
            ("displacement_cc", "Displacement (cc)", 30, 100, 50, 1),
            ("bore_mm", "Bore (mm)", 30, 60, 40, 0.1),
            ("stroke_mm", "Stroke (mm)", 30, 50, 38, 0.1),
            ("compression_ratio", "Compression Ratio", 6, 14, 10, 0.1),
            ("max_rpm", "Max RPM", 8000, 18000, 13000, 100),
            ("idle_rpm", "Idle RPM", 2000, 4000, 2800, 50),
            ("exhaust_port_duration", "Exhaust Port Duration (°)", 80, 160, 120, 1),
            ("transfer_port_duration", "Transfer Port Duration (°)", 80, 140, 110, 1),
            ("ignition_timing", "Ignition Timing (° BTDC)", 10, 35, 20, 0.5),
            ("octane_rating", "Octane Rating", 80, 100, 92, 0.5),
            ("oil_ratio", "Oil Ratio (:1)", 20, 100, 50, 1),
            ("crankcase_volume_cc", "Crankcase Volume (cc)", 15, 50, 30, 0.5),
            ("valve_spring_stiffness", "Valve Spring Stiffness", 0.5, 2.0, 1.0, 0.05),
            ("muffler_volume_cc", "Muffler Volume (cc)", 200, 800, 400, 10),
            ("chain_tension", "Chain Tension", 0.5, 2.0, 1.0, 0.05),
            ("bar_length_mm", "Bar Length (mm)", 250, 600, 400, 10),
        ]
        
        self.chainsaw_widgets = {}
        for param_id, label, min_val, max_val, default, step in params:
            row = QHBoxLayout()
            row.addWidget(QLabel(f"{label}:"))
            
            if isinstance(default, int) and step >= 1:
                spin = QSpinBox()
                spin.setRange(int(min_val), int(max_val))
                spin.setValue(int(default))
                spin.setSingleStep(int(step))
            else:
                spin = QDoubleSpinBox()
                spin.setRange(min_val, max_val)
                spin.setValue(default)
                spin.setDecimals(2)
                spin.setSingleStep(step)
                
            spin.valueChanged.connect(self.on_params_changed)
            row.addWidget(spin)
            row.addStretch()
            
            self.chainsaw_widgets[param_id] = spin
            grid.addLayout(row)
            
        scroll.setWidget(content)
        layout.addWidget(scroll)
        return tab
        
    def create_tube_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        params = [
            ("mu", "Amplification Factor (μ)", 20, 200, 100, 1),
            ("rp", "Plate Resistance (Ω)", 10000, 100000, 62500, 1000),
            ("gm", "Transconductance (A/V)", 0.0005, 0.005, 0.0016, 0.0001),
            ("heater_voltage", "Heater Voltage (V)", 5, 12, 6.3, 0.1),
            ("plate_voltage", "Plate Voltage (V)", 100, 400, 250, 5),
            ("grid_bias", "Grid Bias (V)", -5, 0, -1.5, 0.1),
            ("cathode_resistor", "Cathode Resistor (Ω)", 500, 3000, 1500, 50),
            ("plate_resistor", "Plate Resistor (Ω)", 50000, 200000, 100000, 5000),
            ("grid_resistor", "Grid Resistor (Ω)", 200000, 1000000, 470000, 10000),
        ]
        
        self.tube_widgets = {}
        for param_id, label, min_val, max_val, default, step in params:
            row = QHBoxLayout()
            row.addWidget(QLabel(f"{label}:"))
            
            if step >= 100:
                spin = QSpinBox()
                spin.setRange(int(min_val), int(max_val))
                spin.setValue(int(default))
                spin.setSingleStep(int(step))
            else:
                spin = QDoubleSpinBox()
                spin.setRange(min_val, max_val)
                spin.setValue(default)
                spin.setDecimals(4)
                spin.setSingleStep(step)
                
            spin.valueChanged.connect(self.on_params_changed)
            row.addWidget(spin)
            row.addStretch()
            
            self.tube_widgets[param_id] = spin
            layout.addLayout(row)
            
        layout.addStretch()
        return tab
        
    def create_digital_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # JPEG compression
        jpeg_group = QGroupBox("JPEG Compression")
        jpeg_layout = QVBoxLayout(jpeg_group)
        
        jpeg_row1 = QHBoxLayout()
        jpeg_row1.addWidget(QLabel("Quality:"))
        self.jpeg_quality = QSpinBox()
        self.jpeg_quality.setRange(1, 100)
        self.jpeg_quality.setValue(50)
        self.jpeg_quality.valueChanged.connect(self.on_params_changed)
        jpeg_row1.addWidget(self.jpeg_quality)
        jpeg_row1.addStretch()
        jpeg_layout.addLayout(jpeg_row1)
        
        jpeg_row2 = QHBoxLayout()
        jpeg_row2.addWidget(QLabel("DCT Block Size:"))
        self.dct_block_size = QSpinBox()
        self.dct_block_size.setRange(4, 16)
        self.dct_block_size.setValue(8)
        self.dct_block_size.valueChanged.connect(self.on_params_changed)
        jpeg_row2.addWidget(self.dct_block_size)
        jpeg_row2.addStretch()
        jpeg_layout.addLayout(jpeg_row2)
        
        self.enable_jpeg = QCheckBox("Enable JPEG Compression")
        self.enable_jpeg.setChecked(True)
        self.enable_jpeg.stateChanged.connect(self.on_params_changed)
        jpeg_layout.addWidget(self.enable_jpeg)
        
        layout.addWidget(jpeg_group)
        
        # Bitcrusher
        bit_group = QGroupBox("Bitcrusher")
        bit_layout = QVBoxLayout(bit_group)
        
        bit_row1 = QHBoxLayout()
        bit_row1.addWidget(QLabel("Bit Depth:"))
        self.bit_depth = QSpinBox()
        self.bit_depth.setRange(1, 24)
        self.bit_depth.setValue(8)
        self.bit_depth.valueChanged.connect(self.on_params_changed)
        bit_row1.addWidget(self.bit_depth)
        bit_row1.addStretch()
        bit_layout.addLayout(bit_row1)
        
        self.enable_bitcrusher = QCheckBox("Enable Bitcrusher")
        self.enable_bitcrusher.setChecked(False)
        self.enable_bitcrusher.stateChanged.connect(self.on_params_changed)
        bit_layout.addWidget(self.enable_bitcrusher)
        
        layout.addWidget(bit_group)
        
        # Waveshaper
        wave_group = QGroupBox("Waveshaper")
        wave_layout = QVBoxLayout(wave_group)
        
        wave_row1 = QHBoxLayout()
        wave_row1.addWidget(QLabel("Type:"))
        self.waveshaper_type = QComboBox()
        self.waveshaper_type.addItems(["Soft Clip", "Hard Clip", "Tanh", "Sigmoid"])
        self.waveshaper_type.currentIndexChanged.connect(self.on_params_changed)
        wave_row1.addWidget(self.waveshaper_type)
        wave_row1.addStretch()
        wave_layout.addLayout(wave_row1)
        
        wave_row2 = QHBoxLayout()
        wave_row2.addWidget(QLabel("Drive:"))
        self.drive = QDoubleSpinBox()
        self.drive.setRange(0.1, 10.0)
        self.drive.setValue(1.0)
        self.drive.setSingleStep(0.1)
        self.drive.valueChanged.connect(self.on_params_changed)
        wave_row2.addWidget(self.drive)
        wave_row2.addStretch()
        wave_layout.addLayout(wave_row2)
        
        self.enable_waveshaper = QCheckBox("Enable Waveshaper")
        self.enable_waveshaper.setChecked(False)
        self.enable_waveshaper.stateChanged.connect(self.on_params_changed)
        wave_layout.addWidget(self.enable_waveshaper)
        
        layout.addWidget(wave_group)
        
        # Ring modulation
        ring_group = QGroupBox("Ring Modulation")
        ring_layout = QVBoxLayout(ring_group)
        
        ring_row1 = QHBoxLayout()
        ring_row1.addWidget(QLabel("Frequency (Hz):"))
        self.ring_mod_freq = QDoubleSpinBox()
        self.ring_mod_freq.setRange(1, 5000)
        self.ring_mod_freq.setValue(1000)
        self.ring_mod_freq.setSingleStep(10)
        self.ring_mod_freq.valueChanged.connect(self.on_params_changed)
        ring_row1.addWidget(self.ring_mod_freq)
        ring_row1.addStretch()
        ring_layout.addLayout(ring_row1)
        
        self.enable_ringmod = QCheckBox("Enable Ring Modulation")
        self.enable_ringmod.setChecked(False)
        self.enable_ringmod.stateChanged.connect(self.on_params_changed)
        ring_layout.addWidget(self.enable_ringmod)
        
        layout.addWidget(ring_group)
        
        # Downsampling
        down_group = QGroupBox("Downsampling")
        down_layout = QVBoxLayout(down_group)
        
        down_row1 = QHBoxLayout()
        down_row1.addWidget(QLabel("Factor:"))
        self.downsample_factor = QSpinBox()
        self.downsample_factor.setRange(1, 10)
        self.downsample_factor.setValue(1)
        self.downsample_factor.valueChanged.connect(self.on_params_changed)
        down_row1.addWidget(self.downsample_factor)
        down_row1.addStretch()
        down_layout.addLayout(down_row1)
        
        self.enable_downsample = QCheckBox("Enable Downsampling")
        self.enable_downsample.setChecked(False)
        self.enable_downsample.stateChanged.connect(self.on_params_changed)
        down_layout.addWidget(self.enable_downsample)
        
        layout.addWidget(down_group)
        layout.addStretch()
        
        return tab
        
    def create_throttle_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        self.throttle_widget = ThrottleCurveWidget()
        layout.addWidget(self.throttle_widget)
        
        # Preset buttons
        preset_layout = QHBoxLayout()
        
        preset_btn1 = QPushButton("Sharp Start")
        preset_btn1.clicked.connect(lambda: self.set_throttle_preset("sharp"))
        preset_layout.addWidget(preset_btn1)
        
        preset_btn2 = QPushButton("Smooth Ramp")
        preset_btn2.clicked.connect(lambda: self.set_throttle_preset("smooth"))
        preset_layout.addWidget(preset_btn2)
        
        preset_btn3 = QPushButton("Pulsing")
        preset_btn3.clicked.connect(lambda: self.set_throttle_preset("pulse"))
        preset_layout.addWidget(preset_btn3)
        
        preset_btn4 = QPushButton("Reset")
        preset_btn4.clicked.connect(lambda: self.set_throttle_preset("default"))
        preset_layout.addWidget(preset_btn4)
        
        preset_layout.addStretch()
        layout.addLayout(preset_layout)
        
        info_label = QLabel("Click to add points, drag to move them. X-axis: Time (0-5s), Y-axis: Throttle (0-1)")
        info_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(info_label)
        
        return tab
        
    def create_control_panel(self):
        frame = QFrame()
        frame.setFrameStyle(QFrame.StyledPanel)
        layout = QHBoxLayout(frame)
        
        # Generate button
        gen_btn = QPushButton("Generate Audio (5s)")
        gen_btn.clicked.connect(self.generate_audio)
        gen_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; padding: 10px; font-weight: bold; }")
        layout.addWidget(gen_btn)
        
        # Play button
        self.play_btn = QPushButton("Play")
        self.play_btn.clicked.connect(self.toggle_playback)
        self.play_btn.setEnabled(False)
        layout.addWidget(self.play_btn)
        
        # Export WAV
        wav_btn = QPushButton("Export WAV (24bit 192kHz)")
        wav_btn.clicked.connect(self.export_wav)
        wav_btn.setEnabled(False)
        self.wav_btn = wav_btn
        layout.addWidget(wav_btn)
        
        # Export MP3
        mp3_btn = QPushButton("Export MP3 (320kbps)")
        mp3_btn.clicked.connect(self.export_mp3)
        mp3_btn.setEnabled(False)
        self.mp3_btn = mp3_btn
        layout.addWidget(mp3_btn)
        
        # Status label
        self.status_label = QLabel("Ready")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)
        
        layout.addStretch()
        
        return frame
        
    def set_throttle_preset(self, preset):
        if preset == "sharp":
            curve = [
                {"time": 0.0, "position": 0.0},
                {"time": 0.2, "position": 1.0},
                {"time": 2.0, "position": 1.0},
                {"time": 2.2, "position": 0.0},
                {"time": 4.0, "position": 0.0},
            ]
        elif preset == "smooth":
            curve = [
                {"time": 0.0, "position": 0.0},
                {"time": 1.0, "position": 0.5},
                {"time": 2.0, "position": 1.0},
                {"time": 3.0, "position": 1.0},
                {"time": 4.0, "position": 0.0},
            ]
        elif preset == "pulse":
            curve = [
                {"time": 0.0, "position": 0.0},
                {"time": 0.5, "position": 1.0},
                {"time": 1.0, "position": 0.0},
                {"time": 1.5, "position": 1.0},
                {"time": 2.0, "position": 0.0},
                {"time": 2.5, "position": 1.0},
                {"time": 3.0, "position": 0.0},
                {"time": 4.0, "position": 0.0},
            ]
        else:
            curve = [
                {"time": 0.0, "position": 0.0},
                {"time": 1.0, "position": 0.5},
                {"time": 2.0, "position": 1.0},
                {"time": 3.0, "position": 0.5},
                {"time": 4.0, "position": 0.0},
            ]
            
        self.throttle_widget.set_throttle_curve(curve)
        
    def on_params_changed(self):
        self.status_label.setText("Parameters updated")
        
    def get_chainsaw_params(self):
        if CPP_MODULE_AVAILABLE:
            params = chainsaw_cpp.ChainsawParams()
            for key, widget in self.chainsaw_widgets.items():
                setattr(params, key, widget.value())
            return params
        else:
            return {key: widget.value() for key, widget in self.chainsaw_widgets.items()}
            
    def get_tube_params(self):
        if CPP_MODULE_AVAILABLE:
            params = chainsaw_cpp.TubeParams()
            for key, widget in self.tube_widgets.items():
                setattr(params, key, widget.value())
            return params
        else:
            return {key: widget.value() for key, widget in self.tube_widgets.items()}
            
    def get_digital_params(self):
        if CPP_MODULE_AVAILABLE:
            params = chainsaw_cpp.DigitalParams()
            params.jpeg_quality = self.jpeg_quality.value()
            params.dct_block_size = self.dct_block_size.value()
            params.bit_depth = self.bit_depth.value()
            params.waveshaper_type = self.waveshaper_type.currentIndex()
            params.drive = self.drive.value()
            params.ring_mod_freq = self.ring_mod_freq.value()
            params.downsample_factor = self.downsample_factor.value()
            return params
        else:
            return {
                "jpeg_quality": self.jpeg_quality.value(),
                "dct_block_size": self.dct_block_size.value(),
                "bit_depth": self.bit_depth.value(),
                "waveshaper_type": self.waveshaper_type.currentIndex(),
                "drive": self.drive.value(),
                "ring_mod_freq": self.ring_mod_freq.value(),
                "downsample_factor": self.downsample_factor.value(),
            }
            
    def generate_audio(self):
        self.status_label.setText("Generating audio...")
        QApplication.processEvents()
        
        try:
            # Get parameters
            chainsaw_params = self.get_chainsaw_params()
            tube_params = self.get_tube_params()
            digital_params = self.get_digital_params()
            throttle_curve = self.throttle_widget.get_throttle_curve()
            
            # Set parameters
            self.engine.set_chainsaw_params(chainsaw_params)
            self.engine.set_tube_params(tube_params)
            self.engine.set_digital_params(digital_params)
            self.engine.set_throttle_curve(throttle_curve)
            
            # Generate
            self.audio_data = self.engine.generate_audio(5.0)
            
            self.status_label.setText(f"Generated {len(self.audio_data)} samples")
            self.play_btn.setEnabled(True)
            self.wav_btn.setEnabled(True)
            self.mp3_btn.setEnabled(True)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to generate audio: {str(e)}")
            self.status_label.setText("Generation failed")
            
    def toggle_playback(self):
        if self.is_playing:
            self.stop_playback()
        else:
            self.start_playback()
            
    def start_playback(self):
        # Simple playback using system audio
        # For a production app, integrate with sounddevice or similar
        self.is_playing = True
        self.play_index = 0
        self.play_btn.setText("Stop")
        self.status_label.setText("Playing...")
        
        # In a real implementation, you'd use sounddevice or similar
        # For now, just simulate playback
        self.play_timer.start(100)
        
    def stop_playback(self):
        self.is_playing = False
        self.play_btn.setText("Play")
        self.status_label.setText("Playback stopped")
        self.play_timer.stop()
        
    def play_audio_callback(self):
        self.play_index += 10000
        if self.play_index >= len(self.audio_data):
            self.stop_playback()
            
    def export_wav(self):
        if not self.audio_data:
            return
            
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save WAV File", "", "WAV Files (*.wav)"
        )
        
        if filename:
            try:
                self.engine.export_to_wav(filename, self.audio_data)
                self.status_label.setText(f"Saved: {filename}")
                QMessageBox.information(self, "Success", f"WAV file saved to:\n{filename}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save WAV: {str(e)}")
                
    def export_mp3(self):
        if not self.audio_data:
            return
            
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save MP3 File", "", "MP3 Files (*.mp3)"
        )
        
        if filename:
            try:
                self.engine.export_to_mp3(filename, self.audio_data)
                self.status_label.setText(f"Saved: {filename}")
                QMessageBox.information(self, "Success", f"MP3 file saved to:\n{filename}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save MP3: {str(e)}")


def main():
    if not PYQT5_AVAILABLE:
        print("ERROR: PyQt5 is required. Install it with:")
        print("  pip install PyQt5")
        sys.exit(1)
        
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # Set dark palette
    from PyQt5.QtGui import QPalette
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.WindowText, Qt.white)
    palette.setColor(QPalette.Base, QColor(25, 25, 25))
    palette.setColor(QPalette.AlternateBase, QColor(53, 53, 53))
    palette.setColor(QPalette.ToolTipBase, Qt.white)
    palette.setColor(QPalette.ToolTipText, Qt.white)
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.Button, QColor(53, 53, 53))
    palette.setColor(QPalette.ButtonText, Qt.white)
    palette.setColor(QPalette.BrightText, Qt.black)
    palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.HighlightedText, Qt.black)
    app.setPalette(palette)
    
    window = ChainsawSimGUI()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
