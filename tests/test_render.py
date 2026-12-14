"""Exercise the real compiler, renderer and encoder across the starter's cut."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 192, 108


class StarterTest(unittest.TestCase):
    def render(self, layer, first, count):
        with tempfile.TemporaryDirectory(prefix='motion guide ') as folder:
            path = Path(folder) / 'preview.mp4'
            subprocess.run([sys.executable, ROOT / 'guide.py', 'starter', '--pass', layer,
                            '--start', str(first), '--frames', str(count), '--out', path],
                           cwd=folder, check=True)
            info = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
            self.assertEqual((info['first'], info['frames'], info['layer']), (first, count, layer))
            self.assertEqual((info['film_frames'], info['fps']), (96, 24))
            self.assertEqual([s['first'] for s in info['shots']], [0, 48])
            self.assertTrue(info['adapter'])
            self.assertAlmostEqual(float(info['video']['duration']), count / 24, places=5)
            self.assertEqual(info['mp4_sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
            raw = subprocess.check_output([
                'ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={WIDTH}:{HEIGHT}:flags=area',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-threads', '1', 'pipe:1'])
        size = WIDTH * HEIGHT * 3
        self.assertEqual(len(raw), count * size)
        pixels = list(zip(raw[::3], raw[1::3], raw[2::3]))
        area = WIDTH * HEIGHT
        return [pixels[i:i + area] for i in range(0, len(pixels), area)]

    def test_camera_cut(self):
        frames = self.render('guide', 44, 8)
        wide, track = frames[3:5]
        for frame, x, y in [(wide, 153, 47), (track, 96, 40)]:
            red, green, blue = frame[y * WIDTH + x]
            self.assertGreater(red, 1.5 * green)
            self.assertGreater(green, 1.25 * blue)
        orange = [sum(r > 1.5 * g for r, g, b in frame) for frame in frames]
        self.assertGreater(min(orange[4:]), 5 * max(orange[:4]))

    def test_passes(self):
        center = 40 * WIDTH + 96
        clean, = self.render('clean', 48, 1)
        self.assertFalse(any(r > 1.5 * g for r, g, b in clean))
        ids, = self.render('ids', 48, 1)
        for actual, expected in zip(ids[center], (255, 203, 108)):
            self.assertAlmostEqual(actual, expected, delta=10)
        depth, = self.render('depth', 48, 1)
        self.assertLess(max(depth[center]) - min(depth[center]), 5)
        self.assertGreater(depth[center][0], depth[0][0] + 60)
        wide, track = self.render('wire', 47, 2)
        self.assertLess(max(wide[95 * WIDTH + 40]), 45)
        self.assertGreater(max(r for r, g, b in track), 80)


if __name__ == '__main__':
    unittest.main()
