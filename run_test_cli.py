import sys
from pathlib import Path
from media_organizer import MediaScanner, ClusteringEngine

def main():
    target_dir = r"D:\000 test sunet 3"
    print(f"=== Scanare director: {target_dir} ===")
    scanner = MediaScanner()
    media_files = scanner.scan_directory(target_dir)
    print(f"Total fisiere media gasite: {len(media_files)}")

    print("\n=== Rulare algoritm de clustering pe momente (prag pauza: 15 minute) ===")
    clusters = ClusteringEngine.cluster_by_time_gap(media_files, gap_threshold_minutes=15.0)
    print(f"Momente detectate: {len(clusters)}\n")

    for c in clusters:
        print(f"[{c.name}] ({c.start_time.strftime('%H:%M:%S')} -> {c.end_time.strftime('%H:%M:%S')}) - {c.video_count} Video, {c.audio_count} Audio")
        print(f"   Dispozitive: {', '.join(c.devices)}")
        for f in c.files:
            sc_str = f" (+ {len(f.sidecars)} sidecar)" if f.sidecars else ""
            tc_str = f" [TC: {f.timecode}]" if f.timecode else ""
            print(f"      • {f.file_type:<5} | {f.filename:<16}{sc_str:<17} | {f.device_name} ({f.role_label or 'Direct'}){tc_str}")
        print()

if __name__ == "__main__":
    main()
