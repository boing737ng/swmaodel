#!/usr/bin/env python3
"""
GUI приложение для симуляции звука бензопилы с ламповым каскадом и цифровой обработкой
"""

import sys
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QGroupBox, QLabel, QSlider, QDoubleSpinBox, QSpinBox,
    QPushButton, QCheckBox, QGridLayout, QScrollArea, QFileDialog,
    QMessageBox, QComboBox, QFrame, QSplitter
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt5.QtGui import QFont
import pyaudio
import wave
import json
import os

# Импорт C++ модулей через pybind11 (будет скомпилировано отдельно)
# Для демонстрации используем Python реализацию

class ChainsawEnginePython:
    """Python реализация двигателя бензопилы"""
    
    def __init__(self, sample_rate=192000):
        self.sample_rate = sample_rate
        self.params = {
            'displacement': 50.0,
            'bore': 40.0,
            'stroke': 38.0,
            'compression_ratio': 9.5,
            'max_rpm': 14000.0,
            'idle_rpm': 2800.0,
            'num_cylinders': 1.0,
            'exhaust_port_timing': 120.0,
            'transfer_port_timing': 110.0,
            'spark_timing': 25.0,
            'fuel_octane': 92.0,
            'oil_ratio': 50.0,
            'crankcase_volume': 30.0,
            'reed_valve_stiffness': 0.8,
            'muffler_volume': 200.0,
        }
        self.current_rpm = self.params['idle_rpm']
        self.target_rpm = self.params['idle_rpm']
        self.throttle = 0.0
        self.phase = 0.0
        self.time = 0.0
        self.rng = np.random.default_rng(42)
        
    def set_param(self, name, value):
        self.params[name] = value
        
    def set_throttle(self, t):
        self.throttle = np.clip(t, 0.0, 1.0)
        self.target_rpm = self.params['idle_rpm'] + (self.params['max_rpm'] - self.params['idle_rpm']) * self.throttle
        
    def process(self):
        dt = 1.0 / self.sample_rate
        self.time += dt
        
        # Обновление RPM с инерцией
        rpm_change = (self.target_rpm - self.current_rpm) * 0.01
        self.current_rpm += rpm_change
        self.current_rpm = np.clip(self.current_rpm, 
                                   self.params['idle_rpm'] * 0.5, 
                                   self.params['max_rpm'] * 1.1)
        
        # Фаза вращения
        angular_vel = self.current_rpm * 2.0 * np.pi / 60.0
        self.phase += angular_vel * dt
        if self.phase > 2.0 * np.pi:
            self.phase -= 2.0 * np.pi
            
        # Выпускной звук (гармоники)
        exhaust_freq = self.current_rpm / 60.0 * self.params['num_cylinders']
        exhaust_sound = 0.0
        for h in range(1, 9):
            amplitude = 1.0 / (h * h)
            filter_factor = 1.0 / (1.0 + h * h * self.params['muffler_volume'] / 500.0)
            exhaust_sound += amplitude * filter_factor * np.sin(h * self.phase)
        
        # Механические шумы
        mechanical_noise = 0.3 * np.sin(2 * self.phase) * (1.0 if np.sin(self.phase) > 0 else 0.0)
        mechanical_noise += self.rng.normal(0, 0.05) * (self.current_rpm / self.params['max_rpm'])
        
        # Лепестковые клапаны
        reed_freq = exhaust_freq * 2.0
        reed_sound = self.params['reed_valve_stiffness'] * 0.2 * np.sin(reed_freq * self.time)
        reed_sound *= 1.0 if self.throttle > 0.2 else 0.0
        
        # Цепь
        chain_freq = self.current_rpm / 60.0 * 40.0
        chain_sound = 0.1 * np.sin(chain_freq * self.time) + self.rng.normal(0, 0.02)
        
        # Смешивание
        output = exhaust_sound * 0.6 + mechanical_noise * 0.3 + reed_sound * 0.2 + chain_sound * 0.15
        output *= (self.current_rpm / self.params['max_rpm']) * 0.5
        
        return output
    
    def reset(self):
        self.current_rpm = self.params['idle_rpm']
        self.target_rpm = self.params['idle_rpm']
        self.phase = 0.0
        self.time = 0.0


class TubeAmpPython:
    """Python реализация лампового усилителя"""
    
    def __init__(self, sample_rate=192000):
        self.sample_rate = sample_rate
        self.params = {
            'mu': 100.0,
            'rp': 62500.0,
            'transconductance': 1.6e-3,
            'heater_voltage': 6.3,
            'plate_voltage': 250.0,
            'grid_bias': -1.5,
            'cathode_resistor': 1500.0,
            'plate_resistor': 100000.0,
            'grid_resistor': 1000000.0,
            'input_capacitance': 50e-12,
            'output_capacitance': 7e-12,
            'interelectrode_capacitance': 1.5e-12,
        }
        self.x_hist = np.zeros(4)
        self.y_hist = np.zeros(4)
        self.grid_cutoff = -self.params['mu'] / 20.0
        
    def set_param(self, name, value):
        self.params[name] = value
        self.grid_cutoff = -self.params['mu'] / 20.0
        
    def triode_model(self, grid_voltage):
        effective_grid = grid_voltage - self.params['grid_bias']
        if effective_grid < self.grid_cutoff:
            return 0
        normalized = (effective_grid - self.grid_cutoff) / (-self.grid_cutoff)
        normalized = max(0.0, normalized)
        quiescent_current = -self.params['grid_bias'] / self.params['cathode_resistor']
        plate_current = pow(normalized, 1.5) * quiescent_current
        max_current = self.params['plate_voltage'] / self.params['plate_resistor']
        return min(plate_current, max_current)
    
    def process(self, input_signal):
        grid_volts = input_signal * 0.1 + self.params['grid_bias']
        plate_current = self.triode_model(grid_volts)
        quiescent_plate = self.params['plate_voltage'] - (-self.params['grid_bias'] / self.params['cathode_resistor']) * self.params['plate_resistor']
        output = self.params['plate_voltage'] - plate_current * self.params['plate_resistor']
        output = (output - quiescent_plate) / quiescent_plate
        soft_clip = np.tanh(output * 2.0) / 2.0
        
        # ФНЧ
        fc = 1.0 / (2.0 * np.pi * self.params['output_capacitance'] * self.params['plate_resistor'])
        alpha = 1.0 / (1.0 + 2.0 * np.pi * fc / self.sample_rate)
        filtered = alpha * soft_clip + (1 - alpha) * self.y_hist[0]
        self.y_hist = np.roll(self.y_hist, 1)
        self.y_hist[0] = filtered
        
        # ФВЧ (разделительный конденсатор)
        coupling_alpha = 1.0 / (1.0 + 1.0 / (2.0 * np.pi * 20.0 * 1e-6 * 100000 * self.sample_rate))
        output_final = coupling_alpha * (filtered - self.x_hist[0])
        self.x_hist = np.roll(self.x_hist, 1)
        self.x_hist[0] = filtered
        
        return output_final * 2.0
    
    def reset(self):
        self.x_hist = np.zeros(4)
        self.y_hist = np.zeros(4)


class DigitalProcessorPython:
    """Python реализация цифрового процессора"""
    
    def __init__(self, sample_rate=192000):
        self.sample_rate = sample_rate
        self.params = {
            'jpeg_quality': 50,
            'jpeg_block_size': 8,
            'bit_depth': 16,
            'sample_rate_reduction': 1.0,
            'downsample_factor': 1,
            'shaping_amount': 0.5,
            'shaping_type': 0,
            'ring_mod_freq': 1000.0,
            'ring_mod_depth': 0.0,
            'grain_size': 1024,
            'grain_overlap': 0.5,
            'enable_jpeg': True,
            'enable_bitcrush': False,
            'enable_downsample': False,
            'enable_waveshape': False,
            'enable_ringmod': False,
            'enable_granular': False,
        }
        self.buffer_pos = 0
        self.input_buffer = np.zeros(64)
        self.output_buffer = np.zeros(64)
        self.ring_phase = 0.0
        self.last_output = 0.0
        self.downsample_counter = 0
        self.dct_block = np.zeros(64)
        
    def set_param(self, name, value):
        self.params[name] = value
        
    def apply_dct(self, block, size):
        temp = np.zeros(size * size)
        for u in range(size):
            for v in range(size):
                s = 0.0
                for x in range(size):
                    for y in range(size):
                        s += block[x * size + y] * \
                             np.cos((2*x + 1) * u * np.pi / (2 * size)) * \
                             np.cos((2*y + 1) * v * np.pi / (2 * size))
                cu = 1.0 / np.sqrt(2.0) if u == 0 else 1.0
                cv = 1.0 / np.sqrt(2.0) if v == 0 else 1.0
                temp[u * size + v] = 0.25 * cu * cv * s
        return temp
    
    def quantize(self, block, quality):
        quant_matrix = np.array([
            16, 11, 10, 16, 24, 40, 51, 61,
            12, 12, 14, 19, 26, 58, 60, 55,
            14, 13, 16, 24, 40, 57, 69, 56,
            14, 17, 22, 29, 51, 87, 80, 62,
            18, 22, 37, 56, 68, 109, 103, 77,
            24, 35, 55, 64, 81, 104, 113, 92,
            49, 64, 78, 87, 103, 121, 120, 101,
            72, 92, 95, 98, 112, 100, 103, 99
        ], dtype=float)
        scale = (5000.0 / quality) if quality < 50 else (200.0 - 2.0 * quality)
        for i in range(len(block)):
            q = quant_matrix[i % 64] * scale / 100.0
            block[i] = round(block[i] / q) * q
        return block
    
    def apply_idct(self, block, size):
        temp = np.zeros(size * size)
        for x in range(size):
            for y in range(size):
                s = 0.0
                for u in range(size):
                    for v in range(size):
                        cu = 1.0 / np.sqrt(2.0) if u == 0 else 1.0
                        cv = 1.0 / np.sqrt(2.0) if v == 0 else 1.0
                        s += cu * cv * block[u * size + v] * \
                             np.cos((2*x + 1) * u * np.pi / (2 * size)) * \
                             np.cos((2*y + 1) * v * np.pi / (2 * size))
                temp[x * size + y] = 0.25 * s
        return temp
    
    def apply_jpeg(self, input_sample):
        bs = self.params['jpeg_block_size']
        block_size = bs * bs
        self.input_buffer[self.buffer_pos % len(self.input_buffer)] = input_sample
        self.buffer_pos += 1
        
        if self.buffer_pos >= block_size:
            self.dct_block = self.input_buffer[:block_size].copy()
            self.dct_block = self.apply_dct(self.dct_block, bs)
            self.dct_block = self.quantize(self.dct_block, self.params['jpeg_quality'])
            self.dct_block = self.apply_idct(self.dct_block, bs)
            self.output_buffer[:block_size] = self.dct_block
            self.buffer_pos = 0
            
        if self.buffer_pos == 0 and len(self.output_buffer) > 0:
            return self.output_buffer[0]
        return input_sample
    
    def apply_bitcrush(self, input_sample):
        levels = 2.0 ** self.params['bit_depth']
        return round(input_sample * levels) / levels
    
    def apply_downsample(self, input_sample):
        self.downsample_counter += 1
        if self.downsample_counter >= self.params['downsample_factor']:
            self.last_output = input_sample
            self.downsample_counter = 0
        return self.last_output
    
    def apply_waveshape(self, input_sample):
        amount = self.params['shaping_amount']
        stype = self.params['shaping_type']
        if stype == 0:  # Tanh
            return np.tanh(input_sample * amount) / np.tanh(amount) if amount > 0 else input_sample
        elif stype == 1:  # Soft clip
            return np.clip(input_sample - input_sample**3 / 3, -1, 1)
        elif stype == 2:  # Hard clip
            return np.clip(input_sample * amount, -1, 1)
        elif stype == 3:  # Foldback
            folded = abs(input_sample)
            while folded > 1:
                folded = 2 - folded
            return -folded if input_sample < 0 else folded
        return input_sample
    
    def apply_ringmod(self, input_sample):
        modulator = np.sin(self.ring_phase)
        self.ring_phase += 2.0 * np.pi * self.params['ring_mod_freq'] / self.sample_rate
        if self.ring_phase > 2.0 * np.pi:
            self.ring_phase -= 2.0 * np.pi
        return input_sample * (1.0 + self.params['ring_mod_depth'] * modulator)
    
    def process(self, input_sample):
        signal = input_sample
        if self.params['enable_jpeg'] and self.params['jpeg_quality'] < 100:
            signal = self.apply_jpeg(signal)
        if self.params['enable_bitcrush'] and self.params['bit_depth'] < 24:
            signal = self.apply_bitcrush(signal)
        if self.params['enable_downsample'] and self.params['downsample_factor'] > 1:
            signal = self.apply_downsample(signal)
        if self.params['enable_waveshape'] and self.params['shaping_amount'] > 0.01:
            signal = self.apply_waveshape(signal)
        if self.params['enable_ringmod'] and self.params['ring_mod_depth'] > 0.01:
            signal = self.apply_ringmod(signal)
        return signal
    
    def reset(self):
        self.buffer_pos = 0
        self.ring_phase = 0.0
        self.last_output = 0.0
        self.downsample_counter = 0


class AudioGeneratorThread(QThread):
    """Поток для генерации аудио"""
    progress = pyqtSignal(float)
    finished = pyqtSignal(object)
    
    def __init__(self, engine, tube_amp, digital_proc, duration, throttle_curve):
        super().__init__()
        self.engine = engine
        self.tube_amp = tube_amp
        self.digital_proc = digital_proc
        self.duration = duration
        self.throttle_curve = throttle_curve
        
    def run(self):
        self.engine.reset()
        self.tube_amp.reset()
        self.digital_proc.reset()
        
        audio = []
        total_samples = int(self.engine.sample_rate * self.duration)
        current_point = 0
        time = 0.0
        dt = 1.0 / self.engine.sample_rate
        
        for i in range(total_samples):
            time += dt
            
            # Получение позиции дросселя из кривой
            throttle_pos = 0.0
            if self.throttle_curve:
                while current_point < len(self.throttle_curve) - 1 and \
                      time >= self.throttle_curve[current_point + 1][0]:
                    current_point += 1
                
                if current_point >= len(self.throttle_curve) - 1:
                    throttle_pos = self.throttle_curve[-1][1]
                else:
                    p1 = self.throttle_curve[current_point]
                    p2 = self.throttle_curve[current_point + 1]
                    t = (time - p1[0]) / (p2[0] - p1[0]) if p2[0] > p1[0] else 0
                    t = np.clip(t, 0, 1)
                    throttle_pos = p1[1] + t * (p2[1] - p1[1])
            
            self.engine.set_throttle(throttle_pos)
            
            # Синтез
            chainsaw = self.engine.process()
            tubed = self.tube_amp.process(chainsaw)
            processed = self.digital_proc.process(tubed)
            audio.append(processed)
            
            if i % 10000 == 0:
                self.progress.emit(i / total_samples)
        
        self.finished.emit(np.array(audio))


class ChainSawSimulatorGUI(QMainWindow):
    """Главное окно приложения"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ChainSaw Sound Simulator")
        self.setMinimumSize(1200, 800)
        
        # Инициализация компонентов
        self.sample_rate = 192000
        self.engine = ChainsawEnginePython(self.sample_rate)
        self.tube_amp = TubeAmpPython(self.sample_rate)
        self.digital_proc = DigitalProcessorPython(self.sample_rate)
        
        self.audio_data = None
        self.is_playing = False
        self.playback_stream = None
        self.throttle_curve = [(0.0, 0.0), (5.0, 1.0), (10.0, 0.0)]  # Default curve
        
        self.init_ui()
        
    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # Tabs
        tabs = QTabWidget()
        main_layout.addWidget(tabs)
        
        # Engine tab
        engine_tab = self.create_engine_tab()
        tabs.addTab(engine_tab, "Двигатель")
        
        # Tube amp tab
        tube_tab = self.create_tube_tab()
        tabs.addTab(tube_tab, "Ламповый каскад")
        
        # Digital tab
        digital_tab = self.create_digital_tab()
        tabs.addTab(digital_tab, "Цифровая обработка")
        
        # Throttle curve tab
        curve_tab = self.create_curve_tab()
        tabs.addTab(curve_tab, "Кривая дросселя")
        
        # Control panel
        control_panel = self.create_control_panel()
        main_layout.addWidget(control_panel)
        
        # Status bar
        self.statusBar().showMessage("Готов к работе")
        
    def create_slider_group(self, title, params, callback=None):
        group = QGroupBox(title)
        layout = QGridLayout()
        
        row = 0
        col = 0
        for name, (value, min_val, max_val, step, unit) in params.items():
            label = QLabel(f"{name}:")
            slider = QSlider(Qt.Horizontal)
            slider.setMinimum(int(min_val / step))
            slider.setMaximum(int(max_val / step))
            slider.setValue(int(value / step))
            
            spinbox = QDoubleSpinBox()
            spinbox.setMinimum(min_val)
            spinbox.setMaximum(max_val)
            spinbox.setValue(value)
            spinbox.setSingleStep(step)
            spinbox.setSuffix(f" {unit}")
            spinbox.setFixedWidth(100)
            
            def make_callback(n, sb, sl):
                def on_change(val):
                    sb.setValue(val)
                    if callback:
                        callback(n, sb.value())
                return on_change
            
            def make_spinbox_callback(n, sb, sl):
                def on_change(val):
                    sl.setValue(int(val / step))
                    if callback:
                        callback(n, val)
                return on_change
            
            slider.valueChanged.connect(make_callback(name, spinbox, slider))
            spinbox.valueChanged.connect(make_spinbox_callback(name, spinbox, slider))
            
            layout.addWidget(label, row, col)
            layout.addWidget(slider, row, col + 1)
            layout.addWidget(spinbox, row, col + 2)
            
            col += 1
            if col > 2:
                col = 0
                row += 1
        
        group.setLayout(layout)
        return group
    
    def create_engine_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        content = QWidget()
        grid = QGridLayout(content)
        
        # Параметры двигателя
        engine_params = {
            'Объем двигателя (см³)': (50.0, 20.0, 120.0, 1.0, 'см³'),
            'Диаметр цилиндра (мм)': (40.0, 30.0, 60.0, 0.5, 'мм'),
            'Ход поршня (мм)': (38.0, 25.0, 50.0, 0.5, 'мм'),
            'Степень сжатия': (9.5, 6.0, 14.0, 0.1, ''),
            'Макс. обороты': (14000.0, 8000.0, 20000.0, 100.0, 'RPM'),
            'Холостые обороты': (2800.0, 1500.0, 5000.0, 50.0, 'RPM'),
            'Цилиндры': (1.0, 1.0, 4.0, 1.0, 'шт'),
            'Фазы выпуска (°)': (120.0, 90.0, 150.0, 1.0, '°'),
            'Фазы продувки (°)': (110.0, 80.0, 140.0, 1.0, '°'),
            'Угол зажигания (°)': (25.0, 10.0, 40.0, 1.0, '°'),
            'Октановое число': (92.0, 80.0, 100.0, 1.0, ''),
            'Пропорция масло/бензин': (50.0, 20.0, 100.0, 1.0, ':1'),
            'Объем картера (см³)': (30.0, 15.0, 60.0, 1.0, 'см³'),
            'Жесткость клапанов': (0.8, 0.1, 2.0, 0.05, ''),
            'Объем глушителя (см³)': (200.0, 100.0, 500.0, 10.0, 'см³'),
        }
        
        engine_group = self.create_slider_group("Параметры двигателя", engine_params, self.on_engine_param_changed)
        grid.addWidget(engine_group, 0, 0)
        
        content.setLayout(grid)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        
        return tab
    
    def create_tube_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        content = QWidget()
        grid = QGridLayout(content)
        
        tube_params = {
            'Коэфф. усиления (μ)': (100.0, 20.0, 200.0, 1.0, ''),
            'Внутр. сопротивление (Ω)': (62500.0, 10000.0, 100000.0, 1000.0, 'Ω'),
            'Крутизна (mA/V)': (1.6, 0.5, 5.0, 0.1, 'mA/V'),
            'Напряжение накала (V)': (6.3, 5.0, 12.0, 0.1, 'V'),
            'Анодное напряжение (V)': (250.0, 100.0, 400.0, 5.0, 'V'),
            'Смещение сетки (V)': (-1.5, -5.0, 0.0, 0.1, 'V'),
            'Катодный резистор (Ω)': (1500.0, 500.0, 5000.0, 50.0, 'Ω'),
            'Анодный резистор (Ω)': (100000.0, 50000.0, 200000.0, 5000.0, 'Ω'),
            'Сеточный резистор (Ω)': (1000000.0, 500000.0, 2000000.0, 50000.0, 'Ω'),
        }
        
        tube_group = self.create_slider_group("Параметры лампы", tube_params, self.on_tube_param_changed)
        grid.addWidget(tube_group, 0, 0)
        
        content.setLayout(grid)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        
        return tab
    
    def create_digital_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        
        content = QWidget()
        grid = QGridLayout(content)
        
        # JPEG компрессия
        jpeg_group = QGroupBox("JPEG Компрессия")
        jpeg_layout = QGridLayout()
        
        jpeg_quality_label = QLabel("Качество:")
        jpeg_quality_slider = QSlider(Qt.Horizontal)
        jpeg_quality_slider.setMinimum(1)
        jpeg_quality_slider.setMaximum(100)
        jpeg_quality_slider.setValue(50)
        jpeg_quality_spin = QDoubleSpinBox()
        jpeg_quality_spin.setMinimum(1)
        jpeg_quality_spin.setMaximum(100)
        jpeg_quality_spin.setValue(50)
        jpeg_quality_spin.setSuffix("")
        
        jpeg_block_label = QLabel("Размер блока:")
        jpeg_block_combo = QComboBox()
        jpeg_block_combo.addItems(['4', '8', '16'])
        jpeg_block_combo.setCurrentIndex(1)
        
        jpeg_enable = QCheckBox("Включить")
        jpeg_enable.setChecked(True)
        
        def on_jpeg_quality(val):
            jpeg_quality_spin.setValue(val)
            self.digital_proc.set_param('jpeg_quality', val)
        def on_jpeg_quality_spin(val):
            jpeg_quality_slider.setValue(int(val))
            self.digital_proc.set_param('jpeg_quality', val)
        def on_jpeg_block(idx):
            self.digital_proc.set_param('jpeg_block_size', [4, 8, 16][idx])
        def on_jpeg_enable(state):
            self.digital_proc.set_param('enable_jpeg', state == Qt.Checked)
        
        jpeg_quality_slider.valueChanged.connect(on_jpeg_quality)
        jpeg_quality_spin.valueChanged.connect(on_jpeg_quality_spin)
        jpeg_block_combo.currentIndexChanged.connect(on_jpeg_block)
        jpeg_enable.stateChanged.connect(on_jpeg_enable)
        
        jpeg_layout.addWidget(jpeg_enable, 0, 0, 1, 3)
        jpeg_layout.addWidget(jpeg_quality_label, 1, 0)
        jpeg_layout.addWidget(jpeg_quality_slider, 1, 1)
        jpeg_layout.addWidget(jpeg_quality_spin, 1, 2)
        jpeg_layout.addWidget(jpeg_block_label, 2, 0)
        jpeg_layout.addWidget(jpeg_block_combo, 2, 1, 1, 2)
        jpeg_group.setLayout(jpeg_layout)
        
        # Bitcrusher
        bitcrush_group = QGroupBox("Bitcrusher")
        bitcrush_layout = QGridLayout()
        
        bit_depth_label = QLabel("Глубина бита:")
        bit_depth_slider = QSlider(Qt.Horizontal)
        bit_depth_slider.setMinimum(1)
        bit_depth_slider.setMaximum(24)
        bit_depth_slider.setValue(16)
        bit_depth_spin = QDoubleSpinBox()
        bit_depth_spin.setMinimum(1)
        bit_depth_spin.setMaximum(24)
        bit_depth_spin.setValue(16)
        bit_depth_spin.setSuffix(" bit")
        
        bitcrush_enable = QCheckBox("Включить")
        
        def on_bit_depth(val):
            bit_depth_spin.setValue(val)
            self.digital_proc.set_param('bit_depth', val)
        def on_bit_depth_spin(val):
            bit_depth_slider.setValue(int(val))
            self.digital_proc.set_param('bit_depth', val)
        def on_bitcrush_enable(state):
            self.digital_proc.set_param('enable_bitcrush', state == Qt.Checked)
        
        bit_depth_slider.valueChanged.connect(on_bit_depth)
        bit_depth_spin.valueChanged.connect(on_bit_depth_spin)
        bitcrush_enable.stateChanged.connect(on_bitcrush_enable)
        
        bitcrush_layout.addWidget(bitcrush_enable, 0, 0, 1, 3)
        bitcrush_layout.addWidget(bit_depth_label, 1, 0)
        bitcrush_layout.addWidget(bit_depth_slider, 1, 1)
        bitcrush_layout.addWidget(bit_depth_spin, 1, 2)
        bitcrush_group.setLayout(bitcrush_layout)
        
        # Waveshaping
        waveshape_group = QGroupBox("Waveshaping")
        waveshape_layout = QGridLayout()
        
        shaping_amount_label = QLabel("Amount:")
        shaping_amount_slider = QSlider(Qt.Horizontal)
        shaping_amount_slider.setMinimum(0)
        shaping_amount_slider.setMaximum(100)
        shaping_amount_slider.setValue(50)
        shaping_amount_spin = QDoubleSpinBox()
        shaping_amount_spin.setMinimum(0)
        shaping_amount_spin.setMaximum(5.0)
        shaping_amount_spin.setValue(0.5)
        shaping_amount_spin.setSingleStep(0.05)
        
        shaping_type_label = QLabel("Тип:")
        shaping_type_combo = QComboBox()
        shaping_type_combo.addItems(['Tanh', 'Soft Clip', 'Hard Clip', 'Foldback'])
        
        waveshape_enable = QCheckBox("Включить")
        
        def on_shaping_amount(val):
            shaping_amount_spin.setValue(val / 100.0 * 5.0)
            self.digital_proc.set_param('shaping_amount', val / 100.0 * 5.0)
        def on_shaping_amount_spin(val):
            shaping_amount_slider.setValue(int(val / 5.0 * 100))
            self.digital_proc.set_param('shaping_amount', val)
        def on_shaping_type(idx):
            self.digital_proc.set_param('shaping_type', idx)
        def on_waveshape_enable(state):
            self.digital_proc.set_param('enable_waveshape', state == Qt.Checked)
        
        shaping_amount_slider.valueChanged.connect(on_shaping_amount)
        shaping_amount_spin.valueChanged.connect(on_shaping_amount_spin)
        shaping_type_combo.currentIndexChanged.connect(on_shaping_type)
        waveshape_enable.stateChanged.connect(on_waveshape_enable)
        
        waveshape_layout.addWidget(waveshape_enable, 0, 0, 1, 3)
        waveshape_layout.addWidget(shaping_amount_label, 1, 0)
        waveshape_layout.addWidget(shaping_amount_slider, 1, 1)
        waveshape_layout.addWidget(shaping_amount_spin, 1, 2)
        waveshape_layout.addWidget(shaping_type_label, 2, 0)
        waveshape_layout.addWidget(shaping_type_combo, 2, 1, 1, 2)
        waveshape_group.setLayout(waveshape_layout)
        
        # Ring Modulation
        ringmod_group = QGroupBox("Ring Modulation")
        ringmod_layout = QGridLayout()
        
        ringmod_freq_label = QLabel("Частота (Hz):")
        ringmod_freq_slider = QSlider(Qt.Horizontal)
        ringmod_freq_slider.setMinimum(0)
        ringmod_freq_slider.setMaximum(5000)
        ringmod_freq_slider.setValue(1000)
        ringmod_freq_spin = QDoubleSpinBox()
        ringmod_freq_spin.setMinimum(0)
        ringmod_freq_spin.setMaximum(5000.0)
        ringmod_freq_spin.setValue(1000.0)
        ringmod_freq_spin.setSingleStep(10.0)
        
        ringmod_depth_label = QLabel("Глубина:")
        ringmod_depth_slider = QSlider(Qt.Horizontal)
        ringmod_depth_slider.setMinimum(0)
        ringmod_depth_slider.setMaximum(100)
        ringmod_depth_slider.setValue(0)
        ringmod_depth_spin = QDoubleSpinBox()
        ringmod_depth_spin.setMinimum(0)
        ringmod_depth_spin.setMaximum(1.0)
        ringmod_depth_spin.setValue(0.0)
        ringmod_depth_spin.setSingleStep(0.01)
        
        ringmod_enable = QCheckBox("Включить")
        
        def on_ringmod_freq(val):
            ringmod_freq_spin.setValue(val)
            self.digital_proc.set_param('ring_mod_freq', val)
        def on_ringmod_freq_spin(val):
            ringmod_freq_slider.setValue(int(val))
            self.digital_proc.set_param('ring_mod_freq', val)
        def on_ringmod_depth(val):
            ringmod_depth_spin.setValue(val / 100.0)
            self.digital_proc.set_param('ring_mod_depth', val / 100.0)
        def on_ringmod_depth_spin(val):
            ringmod_depth_slider.setValue(int(val * 100))
            self.digital_proc.set_param('ring_mod_depth', val)
        def on_ringmod_enable(state):
            self.digital_proc.set_param('enable_ringmod', state == Qt.Checked)
        
        ringmod_freq_slider.valueChanged.connect(on_ringmod_freq)
        ringmod_freq_spin.valueChanged.connect(on_ringmod_freq_spin)
        ringmod_depth_slider.valueChanged.connect(on_ringmod_depth)
        ringmod_depth_spin.valueChanged.connect(on_ringmod_depth_spin)
        ringmod_enable.stateChanged.connect(on_ringmod_enable)
        
        ringmod_layout.addWidget(ringmod_enable, 0, 0, 1, 3)
        ringmod_layout.addWidget(ringmod_freq_label, 1, 0)
        ringmod_layout.addWidget(ringmod_freq_slider, 1, 1)
        ringmod_layout.addWidget(ringmod_freq_spin, 1, 2)
        ringmod_layout.addWidget(ringmod_depth_label, 2, 0)
        ringmod_layout.addWidget(ringmod_depth_slider, 2, 1)
        ringmod_layout.addWidget(ringmod_depth_spin, 2, 2)
        ringmod_group.setLayout(ringmod_layout)
        
        # Downsampling
        downsample_group = QGroupBox("Downsampling")
        downsample_layout = QGridLayout()
        
        downsample_factor_label = QLabel("Фактор:")
        downsample_factor_spin = QSpinBox()
        downsample_factor_spin.setMinimum(1)
        downsample_factor_spin.setMaximum(16)
        downsample_factor_spin.setValue(1)
        
        downsample_enable = QCheckBox("Включить")
        
        def on_downsample_factor(val):
            self.digital_proc.set_param('downsample_factor', val)
        def on_downsample_enable(state):
            self.digital_proc.set_param('enable_downsample', state == Qt.Checked)
        
        downsample_factor_spin.valueChanged.connect(on_downsample_factor)
        downsample_enable.stateChanged.connect(on_downsample_enable)
        
        downsample_layout.addWidget(downsample_enable, 0, 0, 1, 2)
        downsample_layout.addWidget(downsample_factor_label, 1, 0)
        downsample_layout.addWidget(downsample_factor_spin, 1, 1)
        downsample_group.setLayout(downsample_layout)
        
        # Add to grid
        grid.addWidget(jpeg_group, 0, 0)
        grid.addWidget(bitcrush_group, 0, 1)
        grid.addWidget(waveshape_group, 1, 0)
        grid.addWidget(ringmod_group, 1, 1)
        grid.addWidget(downsample_group, 2, 0)
        
        content.setLayout(grid)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        
        return tab
    
    def create_curve_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        info_label = QLabel("Кривая работы дросселя (время, позиция)")
        layout.addWidget(info_label)
        
        # Список точек
        self.curve_list_widget = QWidget()
        self.curve_list_layout = QGridLayout()
        self.update_curve_list()
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.curve_list_widget)
        layout.addWidget(scroll)
        
        # Кнопки управления
        btn_layout = QHBoxLayout()
        
        add_btn = QPushButton("Добавить точку")
        add_btn.clicked.connect(self.add_curve_point)
        btn_layout.addWidget(add_btn)
        
        clear_btn = QPushButton("Очистить")
        clear_btn.clicked.connect(self.clear_curve)
        btn_layout.addWidget(clear_btn)
        
        preset_btn = QPushButton("Пресеты")
        preset_combo = QComboBox()
        preset_combo.addItems(['Выбрать...', 'Резкий старт', 'Плавный разгон', 'Пульсация'])
        preset_combo.currentIndexChanged.connect(self.load_preset_curve)
        btn_layout.addWidget(preset_btn)
        btn_layout.addWidget(preset_combo)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        return tab
    
    def update_curve_list(self):
        # Clear existing
        while self.curve_list_layout.count():
            item = self.curve_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Add header
        time_label = QLabel("Время (с)")
        pos_label = QLabel("Позиция (0-1)")
        self.curve_list_layout.addWidget(time_label, 0, 0)
        self.curve_list_layout.addWidget(pos_label, 0, 1)
        
        # Add points
        for i, (t, p) in enumerate(self.throttle_curve):
            time_spin = QDoubleSpinBox()
            time_spin.setMinimum(0)
            time_spin.setMaximum(100)
            time_spin.setValue(t)
            time_spin.setSingleStep(0.1)
            
            pos_spin = QDoubleSpinBox()
            pos_spin.setMinimum(0)
            pos_spin.setMaximum(1)
            pos_spin.setValue(p)
            pos_spin.setSingleStep(0.01)
            
            def make_time_callback(idx, ps):
                def on_change(val):
                    self.throttle_curve[idx] = (val, self.throttle_curve[idx][1])
                    self.throttle_curve.sort()
                    self.update_curve_list()
                return on_change
            
            def make_pos_callback(idx, ts):
                def on_change(val):
                    self.throttle_curve[idx] = (self.throttle_curve[idx][0], val)
                return on_change
            
            time_spin.valueChanged.connect(make_time_callback(i, pos_spin))
            pos_spin.valueChanged.connect(make_pos_callback(i, time_spin))
            
            self.curve_list_layout.addWidget(time_spin, i + 1, 0)
            self.curve_list_layout.addWidget(pos_spin, i + 1, 1)
        
        self.curve_list_widget.setLayout(self.curve_list_layout)
    
    def add_curve_point(self):
        last_time = self.throttle_curve[-1][0] if self.throttle_curve else 0
        self.throttle_curve.append((last_time + 1.0, 0.5))
        self.throttle_curve.sort()
        self.update_curve_list()
    
    def clear_curve(self):
        self.throttle_curve = [(0.0, 0.0)]
        self.update_curve_list()
    
    def load_preset_curve(self, idx):
        if idx == 0:
            return
        elif idx == 1:  # Резкий старт
            self.throttle_curve = [(0.0, 0.0), (0.5, 1.0), (5.0, 1.0), (5.5, 0.0)]
        elif idx == 2:  # Плавный разгон
            self.throttle_curve = [(0.0, 0.0), (2.0, 0.5), (4.0, 1.0), (8.0, 1.0), (10.0, 0.0)]
        elif idx == 3:  # Пульсация
            self.throttle_curve = [(0.0, 0.0), (1.0, 1.0), (2.0, 0.0), (3.0, 1.0), 
                                   (4.0, 0.0), (5.0, 1.0), (6.0, 0.0)]
        self.update_curve_list()
    
    def create_control_panel(self):
        panel = QGroupBox("Управление")
        layout = QHBoxLayout()
        
        # Duration
        duration_label = QLabel("Длительность (с):")
        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setMinimum(0.1)
        self.duration_spin.setMaximum(60.0)
        self.duration_spin.setValue(10.0)
        self.duration_spin.setSingleStep(0.5)
        layout.addWidget(duration_label)
        layout.addWidget(self.duration_spin)
        
        # Generate button
        gen_btn = QPushButton("Сгенерировать")
        gen_btn.clicked.connect(self.generate_audio)
        layout.addWidget(gen_btn)
        
        # Play button
        self.play_btn = QPushButton("▶ Воспроизвести")
        self.play_btn.clicked.connect(self.toggle_playback)
        layout.addWidget(self.play_btn)
        
        # Export WAV
        export_wav_btn = QPushButton("Экспорт WAV (24bit/192kHz)")
        export_wav_btn.clicked.connect(self.export_wav)
        layout.addWidget(export_wav_btn)
        
        # Export MP3
        export_mp3_btn = QPushButton("Экспорт MP3 (320kbps)")
        export_mp3_btn.clicked.connect(self.export_mp3)
        layout.addWidget(export_mp3_btn)
        
        layout.addStretch()
        panel.setLayout(layout)
        
        return panel
    
    def on_engine_param_changed(self, name, value):
        param_map = {
            'Объем двигателя (см³)': 'displacement',
            'Диаметр цилиндра (мм)': 'bore',
            'Ход поршня (мм)': 'stroke',
            'Степень сжатия': 'compression_ratio',
            'Макс. обороты': 'max_rpm',
            'Холостые обороты': 'idle_rpm',
            'Цилиндры': 'num_cylinders',
            'Фазы выпуска (°)': 'exhaust_port_timing',
            'Фазы продувки (°)': 'transfer_port_timing',
            'Угол зажигания (°)': 'spark_timing',
            'Октановое число': 'fuel_octane',
            'Пропорция масло/бензин': 'oil_ratio',
            'Объем картера (см³)': 'crankcase_volume',
            'Жесткость клапанов': 'reed_valve_stiffness',
            'Объем глушителя (см³)': 'muffler_volume',
        }
        if name in param_map:
            self.engine.set_param(param_map[name], value)
    
    def on_tube_param_changed(self, name, value):
        param_map = {
            'Коэфф. усиления (μ)': 'mu',
            'Внутр. сопротивление (Ω)': 'rp',
            'Крутизна (mA/V)': 'transconductance',
            'Напряжение накала (V)': 'heater_voltage',
            'Анодное напряжение (V)': 'plate_voltage',
            'Смещение сетки (V)': 'grid_bias',
            'Катодный резистор (Ω)': 'cathode_resistor',
            'Анодный резистор (Ω)': 'plate_resistor',
            'Сеточный резистор (Ω)': 'grid_resistor',
        }
        if name in param_map:
            self.tube_amp.set_param(param_map[name], value)
    
    def generate_audio(self):
        self.statusBar().showMessage("Генерация...")
        duration = self.duration_spin.value()
        
        self.generator_thread = AudioGeneratorThread(
            self.engine, self.tube_amp, self.digital_proc, 
            duration, self.throttle_curve
        )
        self.generator_thread.progress.connect(lambda p: self.statusBar().showMessage(f"Генерация: {p*100:.1f}%"))
        self.generator_thread.finished.connect(self.on_generation_finished)
        self.generator_thread.start()
    
    def on_generation_finished(self, audio):
        self.audio_data = audio
        self.statusBar().showMessage(f"Сгенерировано {len(audio)} сэмплов ({len(audio)/self.sample_rate:.2f} с)")
        QMessageBox.information(self, "Готово", f"Аудио сгенерировано!\nДлительность: {len(audio)/self.sample_rate:.2f} с\nСэмплов: {len(audio)}")
    
    def toggle_playback(self):
        if self.audio_data is None:
            QMessageBox.warning(self, "Ошибка", "Сначала сгенерируйте аудио!")
            return
        
        if self.is_playing:
            self.stop_playback()
        else:
            self.start_playback()
    
    def start_playback(self):
        try:
            p = pyaudio.PyAudio()
            self.playback_stream = p.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=int(self.sample_rate),
                output=True
            )
            
            # Downsample для воспроизведения если нужно
            audio_to_play = self.audio_data.astype(np.float32)
            
            self.playback_stream.write(audio_to_play.tobytes())
            self.play_btn.setText("■ Стоп")
            self.is_playing = True
            self.statusBar().showMessage("Воспроизведение...")
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка воспроизведения", str(e))
    
    def stop_playback(self):
        if self.playback_stream:
            self.playback_stream.stop_stream()
            self.playback_stream.close()
            self.playback_stream = None
        self.play_btn.setText("▶ Воспроизвести")
        self.is_playing = False
        self.statusBar().showMessage("Остановлено")
    
    def export_wav(self):
        if self.audio_data is None:
            QMessageBox.warning(self, "Ошибка", "Сначала сгенерируйте аудио!")
            return
        
        filename, _ = QFileDialog.getSaveFileName(
            self, "Сохранить WAV", "", "WAV файлы (*.wav)"
        )
        if not filename:
            return
        
        try:
            with wave.open(filename, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(3)  # 24-bit
                wf.setframerate(int(self.sample_rate))
                
                # Конвертация в 24-bit
                audio_int = (self.audio_data * 8388607).astype(np.int32)
                audio_bytes = b''
                for sample in audio_int:
                    sample = max(-8388608, min(8388607, sample))
                    audio_bytes += sample.to_bytes(3, byteorder='little', signed=True)
                
                wf.writeframes(audio_bytes)
            
            QMessageBox.information(self, "Успех", f"WAV сохранен:\n{filename}\n24-bit, {int(self.sample_rate)}Hz")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", str(e))
    
    def export_mp3(self):
        if self.audio_data is None:
            QMessageBox.warning(self, "Ошибка", "Сначала сгенерируйте аудио!")
            return
        
        filename, _ = QFileDialog.getSaveFileName(
            self, "Сохранить MP3", "", "MP3 файлы (*.mp3)"
        )
        if not filename:
            return
        
        # Создаем временный WAV
        temp_wav = filename + ".tmp.wav"
        try:
            with wave.open(temp_wav, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(3)
                wf.setframerate(int(self.sample_rate))
                
                audio_int = (self.audio_data * 8388607).astype(np.int32)
                audio_bytes = b''
                for sample in audio_int:
                    sample = max(-8388608, min(8388607, sample))
                    audio_bytes += sample.to_bytes(3, byteorder='little', signed=True)
                
                wf.writeframes(audio_bytes)
            
            # Попытка конвертировать через ffmpeg
            import subprocess
            try:
                subprocess.run([
                    'ffmpeg', '-y', '-i', temp_wav,
                    '-b:a', '320k', filename
                ], check=True, capture_output=True)
                os.remove(temp_wav)
                QMessageBox.information(self, "Успех", f"MP3 сохранен:\n{filename}\n320kbps")
            except FileNotFoundError:
                QMessageBox.warning(
                    self, "FFmpeg не найден",
                    f"FFmpeg не установлен. Сохранен временный WAV:\n{temp_wav}\n\n"
                    "Установите ffmpeg для конвертации в MP3:\napt install ffmpeg"
                )
            except subprocess.CalledProcessError as e:
                os.remove(temp_wav)
                QMessageBox.critical(self, "Ошибка конвертации", str(e))
                
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", str(e))
    
    def closeEvent(self, event):
        self.stop_playback()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = ChainSawSimulatorGUI()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
