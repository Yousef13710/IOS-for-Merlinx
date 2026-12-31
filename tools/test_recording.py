"""Check --frames exports without a phone or ffmpeg."""
import contextlib
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

import recording


class FrameExport(unittest.TestCase):
    def export(self, frames, began=None, oldest=0):
        magic = b'RWREC002' if began is None else b'RWREC003'
        header = struct.pack('<8sIIII', magic, 1, 1, len(frames), oldest)
        if began is not None:
            header += struct.pack('<Q', began)
        body = b''.join(struct.pack('<Q', t) + pixel for t, pixel in frames)
        with tempfile.TemporaryDirectory() as tmp:
            src, folder = Path(tmp) / 'raw', Path(tmp) / 'frames'
            src.write_bytes(header + body)
            args = ['recording.py', str(src), 'out.mp4', '--frames', str(folder)]
            with patch.object(sys, 'argv', args), patch('subprocess.Popen') as encoder, \
                    contextlib.redirect_stdout(io.StringIO()):
                encoder.return_value.wait.return_value = 0
                recording.main()
            return {p.name: p.read_bytes()[-3:] for p in folder.glob('*.ppm')}

    def test_exact_millisecond_boundary(self):
        files = self.export([(0, b'abc')], began=1_001_000_000)
        self.assertEqual(files, {'0000001001.ppm': b'abc'})

    def test_ring_keeps_both_frames_in_one_millisecond(self):
        files = self.export([(800_000, b'new'), (100_000, b'old')], began=2_000_000, oldest=1)
        self.assertEqual(files, {'0000000002.ppm': b'old', '0000000002_001.ppm': b'new'})

    def test_legacy_recording(self):
        files = self.export([(0, b'one'), (40_000_000, b'two')])
        self.assertEqual(files, {'0000000000.ppm': b'one', '0000000040.ppm': b'two'})

    def test_empty_export(self):
        with self.assertRaisesRegex(SystemExit, 'no frames'):
            self.export([], began=0)


if __name__ == '__main__':
    unittest.main()
