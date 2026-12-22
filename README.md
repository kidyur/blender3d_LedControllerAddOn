# Blender LED Simulator — v0.5.0

[Русская версия](#русская-версия) · [English version](#english-version)

## Русская версия

### 1. Назначение

Blender LED Simulator — аддон для разработки и визуального тестирования
алгоритмов адресных светодиодных лент в трёхмерном окружении. Вместо
проверки эффекта непосредственно на оборудовании разработчик может
разместить виртуальную ленту на ёлке, мебели или другой произвольной
траектории и наблюдать результат в Blender.

Аддон отделяет математическое описание цвета от геометрии и визуализации.
Цвет каждого светодиода определяется функцией его индекса, количества
светодиодов в ленте и времени анимации. Это не эмулятор FastLED или
микроконтроллера: перенос эффекта на оборудование требует адаптера и,
при необходимости, перевода алгоритма на другой язык.

### 2. Установка

1. Скачайте установочный архив `led_0.5.0.zip` (не распаковывайте его).
2. В Blender откройте **Edit → Preferences → Add-ons**.
3. В меню установки выберите **Install from Disk**, укажите ZIP-архив.
4. Активируйте **LED Simulator**, если он не активирован автоматически.
5. В 3D Viewport нажмите `N` и откройте вкладку **LED**.

В метаданных указана минимальная версия Blender 4.2.0. Это заявленная
совместимость, а не результат тестирования всех версий. Генерация сцены
и тестовый рендер наблюдались в Blender 5.3.1. При обновлении удалите или
отключите предыдущую версию аддона перед установкой новой.

### 3. Создание ленты

1. Создайте или выберите объект Curve с одной незамкнутой сплайновой
   кривой типа Bezier или Poly, содержащей минимум две точки.
2. Перейдите в Object Mode. В панели LED укажите кривую через поле `curve`.
3. Настройте `LEDs / m` (плотность, по умолчанию 10, диапазон 1–500),
   `Emission` (сила эмиссии, по умолчанию 5, диапазон 0–100) и при
   необходимости `Reverse direction` (обратная нумерация).
4. Нажмите **Generate LED Strip**.
5. Выберите `Rainbow`, `Chase`, `Blink` или `Custom Python`.
6. Включите Rendered или Material Preview и запустите Timeline клавишей
   Space. Для окончательного изображения используйте обычный рендер Blender.

Повторная генерация заменяет прежнюю ленту выбранной кривой. Изменение
плотности, направления или формы кривой требует повторной генерации.
Изменение алгоритма и эмиссии применяется без неё. Кнопка
**Remove Generated Strip** удаляет сгенерированные объекты и восстанавливает
исходную геометрию провода в пределах сохранённых настроек.

Для нескольких независимых лент повторите процедуру с разными кривыми.
Каждая имеет собственные настройки, геометрию и цветовой буфер. Время
Timeline общее; индивидуального временного смещения в v0.5.0 нет.

### 4. Пользовательский алгоритм: API

Создайте файл, например `running_light.py`:

```python
STEP_MS = 100
RGB_MAX = 255
RED = (RGB_MAX, 0, 0)
OFF = (0, 0, 0)


def get_color(index: int, length: int, ms: int) -> tuple:
    head = (ms // STEP_MS) % length
    return RED if index == head else OFF
```

Выберите `Custom Python`, укажите файл в поле `Python file` и запустите
Timeline. Огонёк перемещается на один светодиод каждые 100 мс. Сохранение
изменений файла приводит к его повторной загрузке при следующем обновлении
ленты; пересоздавать геометрию не требуется.

#### Формальный контракт

| Элемент | Тип и семантика |
| --- | --- |
| `get_color(index, length, ms)` | Обязательная функция верхнего уровня; три позиционных аргумента |
| `index` | `int`, индекс от 0 до `length - 1` включительно |
| `length` | `int`, число светодиодов текущей ленты (1–10 000), не метры |
| `ms` | `int`, миллисекунды относительно начального кадра сцены; может быть отрицательным до него |
| Результат | Три конечных числовых значения `(r, g, b)` в диапазоне 0–255; целые или вещественные |
| Выключенный LED | `(0, 0, 0)` |

Типы в примере являются аннотациями, а не обязательной частью сигнатуры.
Ядро распаковывает три канала, преобразует их во float, ограничивает
диапазоном 0–255 и нормализует до 0–1. Альфа-канал остаётся равным 1.

Правила для разработчика и LLM:

- Генерируйте обычный самостоятельный Python-файл с функцией `get_color`.
- Возвращайте цвет для каждого индекса на всех ветках выполнения.
- Одинаковые аргументы должны давать одинаковый цвет независимо от
  порядка вызовов, предыдущих кадров и направления перемотки.
- Используйте `ms`, а не `time.time()`, `sleep()` или счётчик кадров.
- Не вызывайте `strip.clear()`, `setLED()`, `show()` или `bpy`: они не
  являются частью API алгоритма. Не создавайте бесконечные циклы.
- Не возвращайте RGBA, HEX-строки или весь массив цветов.
- Учитывайте `length == 1`; не делите на `length - 1` без проверки.
- Предпочитайте стандартную библиотеку Python (`math`, `colorsys`).
  Дополнительные пакеты должны быть установлены в Python Blender.
- Избегайте тяжёлых вычислений и ввода-вывода внутри функции: она вызывается
  для каждого светодиода при каждом обновлении ленты.

Пример плавной волны яркости:

```python
import math

RGB_MAX = 255
PERIOD_MS = 2000


def get_color(index, length, ms):
    phase = index / length - ms / PERIOD_MS
    level = (1 + math.cos(math.tau * phase)) / 2
    return (0, 0, RGB_MAX * level)
```

**Безопасность:** пользовательские файлы выполняются через `exec` в
процессе Blender, без песочницы. Запускайте только доверенный код,
включая код, сгенерированный LLM. Детерминированность — договорённость
API, а не принудительное ограничение Python.

### 5. Архитектура

```text
led_simulator/
    __init__.py          # Blender: UI, геометрия, материалы, события
    animation.py         # Чистый Python: эффекты, буфер, кеш скриптов
tests/
    test_animation.py    # Тесты вычислительного ядра (архив с тестами)
```

```mermaid
flowchart TD
    UI[LEDPanel / LEDSettings] --> GEN[LEDGenerate]
    GEN --> PATH[curve_points / sample_path]
    PATH --> MESH[Mesh: LED Points]
    GEN --> REG[_sources registry]
    TIME[Blender Timeline] --> FRAME[update_frame]
    REG --> FRAME
    FRAME --> UPDATE[update_source]
    UI --> UPDATE
    UPDATE --> ALG[algorithm_for / AnimationCache]
    ALG --> FILL[fill_colors]
    FILL --> BUF[LedStrip RGBA buffer]
    BUF --> FLUSH[LedStrip.flush / foreach_set]
    FLUSH --> MESH
    MESH --> GN[Geometry Nodes: Instance on Points]
    GN --> MAT[Emission material]
```

#### Геометрия и генерация (`__init__.py`)

- `curve_points(source)` преобразует Poly или дискретизированную Bezier
  кривую в последовательность точек мирового пространства. Замкнутые,
  NURBS и многосплайновые кривые отклоняются.
- `sample_path(points, spacing)` строит накопленные длины сегментов и
  линейно интерполирует позиции через заданный шаг. Число LED равно
  `floor(total / spacing) + 1`; лимит — 10 000 на ленту. Последняя точка
  кривой не обязательно совпадает с последним LED.
- `LEDGenerate` учитывает масштаб единиц сцены, разворачивает точки при
  необходимости, создаёт один mesh с вершинами без рёбер и граней и
  делает его дочерним объектом исходной кривой. Радиус LED — 5 мм,
  номинальный радиус провода — 1 мм (масштаб объекта может влиять на вид).
- Исходная кривая используется как провод через `bevel_depth`. При
  совместном использовании curve datablock создаётся копия; исходные
  данные и добавленный материал отслеживаются для восстановления.
- `LEDRemove` и `remove_generated()` удаляют помеченные дочерние объекты,
  освобождают неиспользуемые mesh, node groups и материалы, очищают реестр.

#### Визуализация

`build_nodes()` создаёт UV-сферу (12 сегментов, 8 колец), назначает материал
и инстансирует её на вершинах mesh через `Instance on Points`. Узел
`Realize Instances` не используется. Вместо отдельного Blender-объекта
для каждого LED создаётся один объект на ленту.

Цвет хранится в атрибуте `led_color` типа `FLOAT_COLOR`, домен `POINT`.
Материал читает атрибут через `ShaderNodeAttribute` с типом `INSTANCER`
и передаёт цвет в `Emission Color` узла Principled BSDF. Сила эмиссии
задаётся настройкой ленты. Ореол свечения и освещение окружающих объектов
зависят от настроек рендера; аддон не настраивает композитор автоматически.

#### Вычисление кадра

`update_frame()` зарегистрирован в `frame_change_pre`. Он обходит реестр
`_sources` и обновляет ленты текущей сцены через `update_source()`.
Время рассчитывается по формуле:

```python
fps = scene.render.fps / scene.render.fps_base
ms = int((scene.frame_current_final - scene.frame_start) / fps * 1000)
```

`algorithm_for()` выбирает встроенную функцию или функцию из внешнего
файла. `fill_colors()` вызывает её для всех индексов и перезаписывает RGB
в переиспользуемом `array('f')` с четырьмя каналами на LED. `LedStrip.flush()`
передаёт весь буфер через `foreach_set('color', colors)` и вызывает
`mesh.update()`.

При постоянной геометрии буфер не выделяется заново. Нет отдельной очистки
или dirty tracking: все RGB-значения перезаписываются. Для N светодиодов
стоимость заполнения — O(N) при O(1) на вычисление цвета, передачи — O(N),
память буфера — O(N) (обычно 16 байт на LED без накладных расходов).
Это не оценка FPS: стоимость пользовательской функции и рендера различна.

#### Кеш и жизненный цикл

- `_sources` хранит исходные кривые, `_strips` — экземпляры `LedStrip`,
  индексированные по указателям mesh. Полный поиск объектов выполняется
  при восстановлении реестра, а не на каждом кадре.
- `AnimationCache` хранит функции, версии файлов и ошибки по пути.
  Версия определяется парой `(mtime_ns, size)`. При изменении файл
  компилируется и выполняется в новом namespace. Отдельного наблюдателя
  файлов нет: проверка происходит при обновлении ленты.
- При ошибке загрузки сохраняется последняя успешно загруженная функция
  для этого пути, если она существует. Ошибка отображается в панели.
  Ошибка внутри самой функции при вычислении кадра печатается в консоль;
  пакетная передача незавершённого кадра не выполняется.
- `register()` регистрирует UI, свойства и обработчики; первоначальное
  восстановление реестра отложено через одноразовый таймер. `on_load()`
  очищает кеш и восстанавливает реестр после загрузки, undo и redo.
  `unregister()` снимает обработчики и очищает кеши.

### 6. Тестирование и ограничения

В архиве `led_0.5.0_tests.zip` находятся исходники и тесты. Распакуйте его
и из корня выполните:

```sh
python -m pip install pytest
python -m pytest -q
```

Тесты проверяют встроенные эффекты на детерминированность и диапазон RGB,
полную перезапись буфера, перезагрузку файла с ошибкой и независимость
буферов. Они не требуют Blender и не проверяют Geometry Nodes, UI,
рендеринг или обработчики Blender.

Ограничения v0.5.0: только Python-алгоритмы, нет прямой интеграции с
FastLED/WLED, моделирования питания, электрических сигналов и аппаратных
таймингов. Геометрия не перестраивается автоматически при изменении кривой.
Старый API `update_strip(strip, ms)` несовместим. Производительность
относительно v0.4.1 не подтверждена сравнительным бенчмарком.

---

## English version

### 1. Purpose

Blender LED Simulator is an add-on for developing and visually testing
addressable LED strip animation algorithms in 3D environments. Instead of
checking an effect on physical hardware, developers can place a virtual
strip on a Christmas tree, furniture, or another arbitrary path and
preview the result in Blender.

The add-on separates the mathematical color model from geometry and
rendering. Each LED color is a function of its index, the number of LEDs
in the strip, and animation time. It is not a FastLED or microcontroller
emulator: deploying an effect to hardware requires an adapter and,
where necessary, translating the algorithm to another language.

### 2. Installation

1. Download `led_0.5.0.zip` (do not extract the installation archive).
2. In Blender, open **Edit → Preferences → Add-ons**.
3. Choose **Install from Disk** in the installation menu and select the ZIP.
4. Enable **LED Simulator** if it is not enabled automatically.
5. Press `N` in the 3D Viewport and open the **LED** tab.

The add-on metadata declares Blender 4.2.0 as the minimum version. This
is a declared compatibility target, not a fully tested version matrix.
Scene generation and a test render were observed in Blender 5.3.1.
Disable or remove the previous add-on version before upgrading.

### 3. Creating a strip

1. Create or select a Curve object with one open Bezier or Poly spline
   containing at least two points.
2. Enter Object Mode and select the curve using the `curve` field in the
   LED panel.
3. Set `LEDs / m` (density, default 10, range 1–500), `Emission` (strength,
   default 5, range 0–100), and optionally `Reverse direction`.
4. Click **Generate LED Strip**.
5. Select `Rainbow`, `Chase`, `Blink`, or `Custom Python`.
6. Switch to Rendered or Material Preview and press Space to play the
   Timeline. Use Blender's regular rendering workflow for final output.

Regeneration replaces the previous strip on the selected curve. Changes
in density, direction, or curve shape require regeneration. Algorithm
and emission changes do not. **Remove Generated Strip** removes generated
objects and restores the original wire geometry within the saved settings.

Repeat the procedure with different curves to create independent strips.
Each has its own settings, geometry, and color buffer. Timeline time is
shared; individual time offsets are not implemented in v0.5.0.

### 4. Custom animation API

Create a file such as `running_light.py`:

```python
STEP_MS = 100
RGB_MAX = 255
RED = (RGB_MAX, 0, 0)
OFF = (0, 0, 0)


def get_color(index: int, length: int, ms: int) -> tuple:
    head = (ms // STEP_MS) % length
    return RED if index == head else OFF
```

Select `Custom Python`, specify the file in the `Python file` field, and
play the Timeline. The light advances by one LED every 100 ms. Saving
changes reloads the file on the next strip update; no geometry regeneration
is required.

#### Formal contract

| Element | Type and semantics |
| --- | --- |
| `get_color(index, length, ms)` | Required top-level function; three positional arguments |
| `index` | `int`, zero-based index, from 0 through `length - 1` |
| `length` | `int`, number of LEDs in the current strip (1–10,000), not meters |
| `ms` | `int`, milliseconds relative to the scene start frame; may be negative before it |
| Return value | Three finite numeric values `(r, g, b)` in the range 0–255; integers or floats |
| Off LED | `(0, 0, 0)` |

Type annotations in the example are optional. The core unpacks three
channels, converts them to floats, clamps them to 0–255, and normalizes
them to 0–1. Alpha remains 1.

Rules for developers and LLMs:

- Generate a standalone Python file with a top-level `get_color` function.
- Return a color for every index on every execution path.
- Identical arguments should produce identical colors regardless of call
  order, previous frames, or Timeline scrubbing direction.
- Use `ms`, not `time.time()`, `sleep()`, or a mutable frame counter.
- Do not call `strip.clear()`, `setLED()`, `show()`, or `bpy`: these are not
  part of the animation API. Do not create infinite loops.
- Do not return RGBA, HEX strings, or an entire color array.
- Handle `length == 1`; do not divide by `length - 1` without a guard.
- Prefer the Python standard library (`math`, `colorsys`). Third-party
  packages must be installed in Blender's Python environment.
- Avoid expensive computations and I/O inside the function: it is called
  for every LED on every strip update.

Example: a smooth brightness wave.

```python
import math

RGB_MAX = 255
PERIOD_MS = 2000


def get_color(index, length, ms):
    phase = index / length - ms / PERIOD_MS
    level = (1 + math.cos(math.tau * phase)) / 2
    return (0, 0, RGB_MAX * level)
```

**Security:** custom files execute via `exec` inside Blender without a
sandbox. Run only trusted code, including LLM-generated code.
Determinism is an API convention, not a Python-enforced restriction.

### 5. Architecture

```text
led_simulator/
    __init__.py          # Blender: UI, geometry, materials, events
    animation.py         # Pure Python: effects, buffer, script cache
tests/
    test_animation.py    # Animation core tests (source/test archive)
```

```mermaid
flowchart TD
    UI[LEDPanel / LEDSettings] --> GEN[LEDGenerate]
    GEN --> PATH[curve_points / sample_path]
    PATH --> MESH[Mesh: LED Points]
    GEN --> REG[_sources registry]
    TIME[Blender Timeline] --> FRAME[update_frame]
    REG --> FRAME
    FRAME --> UPDATE[update_source]
    UI --> UPDATE
    UPDATE --> ALG[algorithm_for / AnimationCache]
    ALG --> FILL[fill_colors]
    FILL --> BUF[LedStrip RGBA buffer]
    BUF --> FLUSH[LedStrip.flush / foreach_set]
    FLUSH --> MESH
    MESH --> GN[Geometry Nodes: Instance on Points]
    GN --> MAT[Emission material]
```

#### Geometry and generation (`__init__.py`)

- `curve_points(source)` converts a Poly or discretized Bezier curve to
  world-space points. Cyclic, NURBS, and multi-spline curves are rejected.
- `sample_path(points, spacing)` builds cumulative segment lengths and
  linearly interpolates positions at the specified spacing. The LED count
  is `floor(total / spacing) + 1`, capped at 10,000 per strip. The final
  LED does not necessarily coincide with the curve endpoint.
- `LEDGenerate` accounts for scene unit scale, reverses points if needed,
  creates one vertex-only mesh, and parents it to the source curve. LED
  radius is 5 mm; nominal wire radius is 1 mm (object scale can affect
  the appearance).
- The original curve serves as the wire through `bevel_depth`. Shared
  curve data is copied when needed; original data and added material are
  tracked for restoration.
- `LEDRemove` and `remove_generated()` delete tagged child objects, free
  unused meshes, node groups and materials, and clean the registry.

#### Visualization

`build_nodes()` creates a UV sphere (12 segments, 8 rings), assigns a
material, and instances it on mesh vertices using `Instance on Points`.
There is no `Realize Instances` node. One Blender object represents a
strip instead of creating a separate object for each LED.

Colors are stored in the `led_color` attribute (`FLOAT_COLOR`, `POINT`
domain). The material reads the attribute through `ShaderNodeAttribute`
with type `INSTANCER` and connects it to Principled BSDF's `Emission Color`.
Emission strength is controlled by strip settings. Glow halos and lighting
of surrounding objects depend on render settings; the add-on does not
configure the compositor automatically.

#### Frame evaluation

`update_frame()` is registered with `frame_change_pre`. It iterates over
`_sources` and updates strips belonging to the current scene through
`update_source()`. Time is calculated as follows:

```python
fps = scene.render.fps / scene.render.fps_base
ms = int((scene.frame_current_final - scene.frame_start) / fps * 1000)
```

`algorithm_for()` selects a built-in function or one from an external
file. `fill_colors()` calls it for every index and overwrites RGB values
in a reusable `array('f')` with four channels per LED. `LedStrip.flush()`
transfers the full buffer using `foreach_set('color', colors)` and calls
`mesh.update()`.

With unchanged geometry, the buffer is reused. There is no separate clear
pass or dirty tracking: all RGB values are overwritten. For N LEDs,
filling costs O(N) assuming O(1) color evaluation, transfer costs O(N),
and buffer space is O(N) (typically 16 bytes per LED excluding overhead).
This is not an FPS estimate: custom function and rendering costs vary.

#### Cache and lifecycle

- `_sources` stores source curves; `_strips` stores `LedStrip` instances
  keyed by mesh pointers. Full object scans occur during registry rebuilds,
  not on every frame.
- `AnimationCache` stores functions, file versions, and errors by path.
  A version is the pair `(mtime_ns, size)`. Changed files are compiled and
  executed in a fresh namespace. There is no separate file watcher:
  checks happen during strip updates.
- On a loading error, the last successfully loaded function for that path
  is retained if available. The panel displays the error. Exceptions inside
  the function during evaluation are printed to the console; the incomplete
  frame is not transferred to the mesh.
- `register()` registers UI, properties and handlers; a one-shot timer
  defers the initial registry rebuild. `on_load()` clears the cache and
  rebuilds the registry after loading, undo and redo. `unregister()`
  removes handlers and clears caches.

### 6. Testing and limitations

`led_0.5.0_tests.zip` contains source code and tests. Extract it and run
from its root directory:

```sh
python -m pip install pytest
python -m pytest -q
```

Tests cover built-in effect determinism and RGB ranges, complete buffer
overwrite, script reloading with errors, and independent buffers. They
require no Blender installation and do not test Geometry Nodes, UI,
rendering, or Blender event handlers.

Version 0.5.0 limitations: Python-only algorithms; no direct FastLED/WLED
integration, power consumption, electrical signal, or hardware timing
simulation. Geometry is not rebuilt automatically after curve edits.
The old `update_strip(strip, ms)` API is incompatible. Performance gains
relative to v0.4.1 have not been established by comparative benchmarks.
