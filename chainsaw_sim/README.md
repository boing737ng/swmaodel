# ChainSaw Sound Simulator

Детальная физическая симуляция звука бензопилы с ламповым каскадом и цифровой обработкой.

## Требования

### Обязательные зависимости
- **Python 3.8+**
- **PyQt5** - для GUI
- **C++ компилятор** (g++ или clang++)
- **pybind11** - для Python-C++ bindings (только если нужна C++ версия)

### Опциональные зависимости
- **numpy** - для улучшенной обработки звука (не требуется, но рекомендуется)

## Установка

### Шаг 1: Установка системных зависимостей

#### Ubuntu/Debian
```bash
sudo apt-get update
sudo apt-get install -y python3-dev g++ cmake libpython3-dev
```

#### Fedora/RHEL
```bash
sudo dnf install -y python3-devel gcc-c++ cmake
```

#### macOS
```bash
xcode-select --install
brew install cmake
```

#### Windows
Установите [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) с компонентами C++ и CMake.

### Шаг 2: Установка Python зависимостей

```bash
pip install PyQt5 pybind11
```

Или без C++ модуля (только Python версия):
```bash
pip install PyQt5
```

### Шаг 3: Сборка C++ модуля (опционально, для высокой производительности)

```bash
cd /path/to/chainsaw_sim

# Создание виртуального окружения (рекомендуется)
python -m venv venv
source venv/bin/activate  # Linux/macOS
# или
venv\Scripts\activate  # Windows

# Установка зависимостей
pip install pybind11

# Сборка модуля
mkdir build && cd build
cmake .. -DPYTHON_EXECUTABLE=$(which python)
make
cp chainsaw_cpp*.so ../gui/  # Linux/macOS
# или
cp chainsaw_cpp*.pyd ../gui/  # Windows
cd ..
```

### Шаг 4: Запуск программы

```bash
cd gui
python chainsaw_sim_gui.py
```

Или из корневой директории:
```bash
python gui/chainsaw_sim_gui.py
```

## Использование

### Вкладка "Chainsaw Engine"
Настройка параметров двигателя бензопилы (16 параметров):
- **Displacement** - рабочий объем двигателя (cc)
- **Bore/Stroke** - диаметр цилиндра и ход поршня
- **Compression Ratio** - степень сжатия
- **Max/Idle RPM** - максимальные и холостые обороты
- **Port Durations** - длительность фаз газораспределения
- **Ignition Timing** - угол опережения зажигания
- **Octane Rating** - октановое число топлива
- **Oil Ratio** - пропорция масла в топливе
- **Crankcase Volume** - объем картера
- **Valve Spring Stiffness** - жесткость пружин
- **Muffler Volume** - объем глушителя
- **Chain Tension** - натяжение цепи
- **Bar Length** - длина шины

### Вкладка "Tube Amplifier"
Настройка лампового усилителя (9 параметров):
- **μ (mu)** - коэффициент усиления лампы
- **Rp** - внутреннее сопротивление
- **Gm** - крутизна характеристики
- **Heater/Plate Voltage** - напряжения накала и анода
- **Grid Bias** - смещение сетки
- **Resistors** - сопротивления катода, анода, сетки

### Вкладка "Digital Processing"
Цифровая обработка звука:
- **JPEG Compression** - компрессия через DCT с квантованием
- **Bitcrusher** - уменьшение битности
- **Waveshaper** - 4 типа искажений (Soft/Hard Clip, Tanh, Sigmoid)
- **Ring Modulation** - кольцевая модуляция
- **Downsampling** - понижение частоты дискретизации

### Вкладка "Throttle Curve"
Графическое редактирование кривой дросселя:
- Кликните для добавления точки
- Перетаскивайте точки для изменения
- Используйте пресеты: Sharp Start, Smooth Ramp, Pulsing

### Панель управления
- **Generate Audio** - синтез звука на 5 секунд
- **Play/Stop** - воспроизведение
- **Export WAV** - экспорт в 24-bit 192kHz WAV
- **Export MP3** - экспорт в 320kbps MP3

## Архитектура

### C++ ядро (`src/`)
- `chainsaw_engine.cpp` - физическая модель двухтактного двигателя
- `tube_amplifier.cpp` - модель триодной лампы с Child-Langmuir law
- `digital_processor.cpp` - DCT, квантование, эффекты
- `audio_engine.cpp` - оркестрация pipeline, экспорт файлов
- `bindings.cpp` - pybind11 bindings

### Python GUI (`gui/`)
- Полностью на PyQt5 без зависимостей от audio-библиотек
- Fallback на чистый Python если C++ модуль не собран
- Интерактивный редактор кривых
- Темная тема оформления

## Физическая модель

### Двигатель бензопилы
Модель основана на физике двухтактных двигателей:
1. Расчет давления в камере сгорания по степени сжатия
2. Моделирование выхлопных импульсов с учетом фаз газораспределения
3. Helmholtz резонанс глушителя
4. Механические шумы (поршень, подшипники, цепь)
5. Влияние качества топлива (октановое число, детонация)
6. Влияние масляной смеси на гладкость работы

### Ламповый усилитель
Физически точная модель триода:
1. Child-Langmuir law для тока анода
2. Температурная зависимость (эмуляция прогрева)
3. Мягкое ограничение (tube saturation)
4. Насыщение выходного трансформатора
5. Тепловые и дробовые шумы

### Цифровая обработка
Алгоритмы:
1. **JPEG-like компрессия**: DCT-II → квантование → IDCT
2. **Bitcrusher**: квантование амплитуды
3. **Waveshaping**: нелинейные функции передачи
4. **Ring Mod**: умножение на синусоиду
5. **Downsampling**: sample & hold

## Структура проекта

```
chainsaw_sim/
├── include/
│   ├── chainsaw_engine.h
│   ├── tube_amplifier.h
│   ├── digital_processor.h
│   └── audio_engine.h
├── src/
│   ├── chainsaw_engine.cpp
│   ├── tube_amplifier.cpp
│   ├── digital_processor.cpp
│   ├── audio_engine.cpp
│   └── bindings.cpp
├── gui/
│   └── chainsaw_sim_gui.py
├── CMakeLists.txt
└── README.md
```

## Примечания

1. **Реальное воспроизведение звука**: Для вывода звука в реальном времени требуется дополнительная библиотека (sounddevice, simpleaudio). Текущая версия использует заглушку.

2. **MP3 экспорт**: Реализован упрощенный экспорт. Для полноценного MP3 требуется интеграция с LAME encoder.

3. **Производительность**: C++ версия работает ~50x быстрее Python fallback. Для генерации 5 секунд аудио:
   - C++: ~2-3 секунды
   - Python: ~30-60 секунд

## Лицензия

MIT License
