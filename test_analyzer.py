import os
import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path
import xml.etree.ElementTree as ET

FFPROBE = r"C:\Users\gugum\AppData\Local\Microsoft\WinGet\Links\ffprobe.exe"
if not os.path.exists(FFPROBE):
    FFPROBE = "ffprobe"

def probe_file(file_path):
    cmd = [
        FFPROBE,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(file_path)
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    if res.returncode != 0:
        return None
    try:
        return json.loads(res.stdout)
    except:
        return None

def check_sony_xml(file_path):
    # e.g. C0149.MP4 -> C0149M01.XML
    p = Path(file_path)
    stem = p.stem
    xml_path = p.with_name(f"{stem}M01.XML")
    if not xml_path.exists():
        xml_path = p.with_name(f"{stem}M01.xml")
    if not xml_path.exists():
        xml_path = p.with_suffix(".xml")
    if xml_path.exists():
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            ns = {'ns': 'urn:schemas-professionalDisc:nonRealTimeMeta:ver.2.20'}
            # Try with or without namespace
            device = root.find('.//{*}Device')
            creation_date = root.find('.//{*}CreationDate')
            ltc_change = root.find('.//{*}LtcChange')
            dev_str = ""
            if device is not None:
                dev_str = f"{device.attrib.get('manufacturer', '')} {device.attrib.get('modelName', '')}".strip()
            c_date = creation_date.attrib.get('value', '') if creation_date is not None else ""
            tc = ltc_change.attrib.get('value', '') if ltc_change is not None else ""
            return {
                "device": dev_str,
                "creation_date": c_date,
                "raw_tc": tc
            }
        except Exception as e:
            pass
    return None

def scan_dir(target_dir):
    p = Path(target_dir)
    files = []
    for ext in ["*.mp4", "*.mov", "*.mxf", "*.wav", "*.mp3", "*.braw"]:
        files.extend(p.rglob(ext))
    
    results = []
    for f in sorted(files):
        data = probe_file(f)
        if not data:
            continue
        fmt = data.get("format", {})
        streams = data.get("streams", [])
        
        v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
        
        file_type = "Video" if v_stream else ("Audio" if a_stream else "Unknown")
        duration = float(fmt.get("duration", 0.0))
        
        # Tags
        tags = fmt.get("tags", {})
        v_tags = v_stream.get("tags", {}) if v_stream else {}
        a_tags = a_stream.get("tags", {}) if a_stream else {}
        
        # Search for timecode
        timecode = None
        for s in streams:
            stags = s.get("tags", {})
            if "timecode" in stags:
                timecode = stags["timecode"]
                break
        if not timecode:
            timecode = tags.get("timecode", None)
            
        # Device
        device = tags.get("encoded_by", "")
        if not device and v_stream:
            # Check Sony XML
            xml_info = check_sony_xml(f)
            if xml_info and xml_info.get("device"):
                device = xml_info["device"]
            else:
                device = tags.get("com.apple.quicktime.model", "")
        
        if not device and a_stream:
            device = "Audio Recorder"
            
        creation_time = tags.get("creation_time") or v_tags.get("creation_time") or a_tags.get("creation_time") or ""
        time_ref = tags.get("time_reference") or a_tags.get("time_reference")
        
        results.append({
            "path": str(f),
            "name": f.name,
            "parent": f.parent.name,
            "type": file_type,
            "device": device,
            "duration": round(duration, 2),
            "timecode": timecode,
            "creation_time": creation_time,
            "time_reference": time_ref,
            "sample_rate": a_stream.get("sample_rate") if a_stream else None,
            "bits_per_sample": a_stream.get("bits_per_sample") if a_stream else (v_stream.get("bits_per_raw_sample") if v_stream else None),
            "channels": a_stream.get("channels") if a_stream else None
        })
    return results

if __name__ == "__main__":
    target = r"D:\000 test sunet 3"
    res = scan_dir(target)
    print(f"Total media files scanned: {len(res)}\n")
    print(f"{'Folder':<18} | {'File':<16} | {'Type':<5} | {'Device':<18} | {'Dur(s)':<7} | {'Timecode':<12} | {'Creation Time':<24} | {'TC Ref':<10}")
    print("-" * 125)
    for r in res:
        print(f"{r['parent']:<18} | {r['name']:<16} | {r['type']:<5} | {r['device']:<18} | {r['duration']:<7} | {str(r['timecode']):<12} | {str(r['creation_time']):<24} | {str(r['time_reference']):<10}")
