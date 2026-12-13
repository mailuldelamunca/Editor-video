"""Test: proxy-urile Sony (SUB/…S03.MP4) și folderul destinație nu intră în scanare.  Rulare: python test_proxy_filter.py"""
import os, subprocess, tempfile, unittest
from media_organizer import MediaScanner
from resolve_timeline import FFMPEG_BIN

def mk(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run([FFMPEG_BIN, "-v", "quiet", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=1:r=25",
                    "-c:v", "libx264", path], check=True)

class ProxyFilterTest(unittest.TestCase):
    def test_proxies_and_destination_are_excluded(self):
        with tempfile.TemporaryDirectory() as root:
            mk(os.path.join(root, "PRIVATE", "M4ROOT", "CLIP", "C0001.MP4"))
            mk(os.path.join(root, "PRIVATE", "M4ROOT", "SUB", "C0001S03.MP4"))
            mk(os.path.join(root, "Altceva", "C0002_proxy.mp4"))
            mk(os.path.join(root, "Organizat", "01_Moment", "Video", "C0001.MP4"))

            scanner = MediaScanner()
            names = sorted(
                media.filename for media in scanner.scan_directory(
                    root, exclude_dirs=[os.path.join(root, "Organizat")]
                )
            )
            self.assertEqual(names, ["C0001.MP4"])
            self.assertEqual(len(scanner.skipped), 3)


if __name__ == "__main__":
    unittest.main()
