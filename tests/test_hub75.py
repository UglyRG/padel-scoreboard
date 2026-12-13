import tempfile
from pathlib import Path
from threading import Event
import unittest
from unittest.mock import Mock, patch

from scoreboard import hub75
from scoreboard.feed import display_feed, packet
from scoreboard.engine import Match


class Frame:
    def Clear(self):
        self.pixels = {}

    def SetPixel(self, x, y, *rgb):
        self.pixels[x, y] = rgb


class Matrix:
    def __init__(self):
        self.front = Frame()
        self.frames = []
        self.cleared = False

    def CreateFrameCanvas(self):
        return Frame()

    def SwapOnVSync(self, back):
        assert self.front is not back
        self.front, old = back, self.front
        self.frames.append((self.brightness, back.pixels.copy()))
        return old

    def Clear(self):
        self.cleared = True


class PanelTests(unittest.TestCase):
    def test_calibrated_panel(self):
        state = dict(match=Match(0, games=(3, 3), points=(3, 2)),
                     elapsed=0, previous=None, brightness=10)
        frame = packet(state)
        m = Matrix()
        panel = hub75.Panel(m, swap_green_blue=True)
        panel.draw(frame[1:], frame[0])
        pixels = m.frames[-1][1]
        for half, rgb in enumerate(((34, 255, 138), (255, 28, 135))):
            self.assertEqual({value for (x, y), value in pixels.items()
                              if x > 5 and y // 16 == half}, {rgb})
        self.assertEqual(pixels[1, 6], (255, 255, 255))
        self.assertEqual(hub75.COLORS[1:3], ((34, 138, 255), (255, 135, 28)))
        for _, pattern, level, palette in list(hub75.patterns())[:3]:
            panel.draw(pattern, level, palette)
        self.assertEqual([pixels[0, 0] for _, pixels in m.frames[1:]],
                         [(255, 0, 0), (0, 0, 255), (0, 255, 0)])

    def test_driver_options(self):
        driver = Mock()
        with patch.dict("sys.modules", rgbmatrix=driver):
            hub75.open_panel(10)
        o = driver.RGBMatrix.call_args.kwargs["options"]
        self.assertEqual(o.pwm_bits, 8)
        self.assertEqual((o.cols, o.rows, o.hardware_mapping, o.parallel, o.chain_length,
                          o.gpio_slowdown, o.brightness, o.disable_hardware_pulsing),
                         (64, 32, "regular", 1, 1, 2, 10, True))

    def test_sequence(self):
        m = Matrix()
        stop = Mock()
        stop.is_set.return_value = False
        with patch.object(hub75, "open_panel", return_value=m), patch("builtins.print"):
            hub75.run(True, None, stop)
        self.assertTrue(m.cleared)
        self.assertEqual([x for x, _ in m.frames], [10]*5+[5,10,10,10])
        for i in range(3):
            pixels = m.frames[i][1]
            self.assertEqual(len(pixels), 2048)
            self.assertEqual(set(pixels.values()), {tuple(255 if i == j else 0 for j in range(3))})
        for i in (0, 1):
            self.assertEqual(set(m.frames[3+i][1]), {(x, y+16*i) for x in range(64) for y in range(16)})
            self.assertEqual(m.frames[7+i][1][1, 6+16*i], (255, 255, 255))
        self.assertEqual(m.frames[5][1], m.frames[6][1])

    def test_failure_clear(self):
        m = Matrix()
        m.SwapOnVSync = Mock(side_effect=RuntimeError)
        with patch.object(hub75, "open_panel", return_value=m), patch("builtins.print"):
            with self.assertRaises(RuntimeError):
                hub75.run(True, None, Event())
        self.assertTrue(m.cleared)

    def test_limits_and_dedup(self):
        m = Matrix()
        p = hub75.Panel(m)
        for size, index, level in [(2047,1,1),(2048,4,10),(2048,0,31),(2048,1,0)]:
            with self.assertRaises(ValueError):
                p.draw(bytes([index])*size, level)
        for level in (5,5,10):
            p.draw(bytes(2048), level)
        self.assertEqual(len(m.frames), 2)

    def test_live_feed(self):
        state = dict(match=Match(0), elapsed=0, previous=None, brightness=99)
        self.assertEqual(packet(state)[0], 30)
        stop = Event()
        m = Matrix()
        panel = hub75.Panel(m)
        original = panel.draw
        def draw(*args):
            original(*args)
            stop.set()
        panel.draw = draw
        with tempfile.TemporaryDirectory(dir="/private/tmp" if Path("/private/tmp").exists() else None) as tmp:
            path = Path(tmp)/"panel.sock"
            with display_feed(path, Mock(read=lambda: state)):
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                hub75.live(panel, stop, path)
            self.assertFalse(path.exists())
        self.assertEqual(m.frames[0][1][1,6], (255,255,255))
