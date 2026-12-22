import colorsys
import math
from pathlib import Path

RGB_MAX = 255
CHANNELS = 4
RAINBOW_MS = 3000
CHASE_STEP_MS = 80
CHASE_TAIL = 8
BLINK_PERIOD_MS = 2000
GREEN_PEAK = 180


def rainbow(index, length, ms):
    hue = (index / length - ms / RAINBOW_MS) % 1
    r, g, b = colorsys.hsv_to_rgb(hue, 1, 1)
    return r * RGB_MAX, g * RGB_MAX, b * RGB_MAX


def chase(index, length, ms):
    head = int(ms / CHASE_STEP_MS) % length
    level = max(0, 1 - ((head - index) % length) / CHASE_TAIL)
    return 0, GREEN_PEAK * level, RGB_MAX * level


def blink(index, length, ms):
    level = (1 - math.cos(math.tau * ms / BLINK_PERIOD_MS)) / 2
    return 0, GREEN_PEAK * level, RGB_MAX * level


def fill_colors(colors, length, ms, get_color):
    for index in range(length):
        r, g, b = get_color(index, length, ms)
        offset = index * CHANNELS
        colors[offset] = max(0, min(RGB_MAX, float(r))) / RGB_MAX
        colors[offset + 1] = max(0, min(RGB_MAX, float(g))) / RGB_MAX
        colors[offset + 2] = max(0, min(RGB_MAX, float(b))) / RGB_MAX


class AnimationCache:
    def __init__(self):
        self.functions = {}
        self.versions = {}
        self.errors = {}

    def clear(self):
        self.functions.clear()
        self.versions.clear()
        self.errors.clear()

    def get(self, path):
        try:
            file = Path(path)
            stat = file.stat()
            version = (stat.st_mtime_ns, stat.st_size)
            if self.versions.get(path) != version:
                self.versions[path] = version
                namespace = {'__file__': path, '__name__': '__led_script__'}
                exec(compile(file.read_bytes(), path, 'exec'), namespace)
                fn = namespace.get('get_color')
                if not callable(fn):
                    raise TypeError('get_color must be callable')
                self.functions[path] = fn
                self.errors.pop(path, None)
        except Exception as exc:
            self.errors[path] = f'{type(exc).__name__}: {exc}'
        if path not in self.functions:
            raise RuntimeError(self.errors.get(path, 'No valid algorithm'))
        return self.functions[path]
