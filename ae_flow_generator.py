#!/usr/bin/env python3
"""
AE FLOW GENERATOR - BRUTE FORCE VERSION
Single marker per call, 1000 RPM exploitation
"""

import google.generativeai as genai
import json
import os
import re
import sys
from pathlib import Path
from getpass import getpass
from datetime import datetime
from typing import Dict, List, Any, Optional
import time

# ============================================================================
# BRUTE FORCE CONFIGURATION
# ============================================================================
WORKING_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_MARKERS_JSON = os.path.join(WORKING_DIR, "ae_markers.json")
OUTPUT_INSTRUCTIONS_JSON = os.path.join(WORKING_DIR, "ae_instructions.json")
MODEL_NAME = "gemini-2.5-flash"

# BRUTE FORCE SETTINGS
BATCH_SIZE = 1  # ONE marker per call
MAX_OUTPUT_TOKENS = 1024  # Tiny output
TEMPERATURE = 0.0
TOP_P = 1.0
TOP_CLIPS = 50  # Send only top 50 clips per marker
RATE_LIMIT_DELAY = 0.15  # 150ms between calls (1000 RPM = ~16 calls/sec max)

DEFAULT_CLIP_DURATION = 2.5


def get_api_key_securely():
    """Securely prompt for API key."""
    print("🔐 Gemini API Key Required")
    print("=" * 50)
    api_key = getpass("Enter your Gemini API key (input hidden): ")
    if not api_key or not api_key.strip():
        print("❌ API key cannot be empty. Exiting.")
        sys.exit(1)
    return api_key.strip()


def pick_markers_file():
    """List available marker JSON files and let user choose."""
    print("\n📍 Select Markers File")
    print("=" * 50)

    json_files = []
    for f in sorted(Path(WORKING_DIR).glob("*.json")):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if "markers" in data and len(data["markers"]) > 0:
                json_files.append((f, len(data["markers"])))
        except Exception:
            continue

    if not json_files:
        print("❌ No marker files found. Run export_markers.jsx in After Effects first.")
        sys.exit(1)

    if len(json_files) == 1:
        print(f"  [1] {json_files[0][0].name}  ({json_files[0][1]} markers)")
        print(f"✅ Auto-selected: {json_files[0][0]}")
        return str(json_files[0][0])

    for i, (f, count) in enumerate(json_files, 1):
        print(f"  [{i}] {f.name}  ({count} markers)")

    while True:
        try:
            choice = int(input(f"\nChoose file (1-{len(json_files)}): "))
            if 1 <= choice <= len(json_files):
                selected = str(json_files[choice - 1][0])
                print(f"✅ Using: {selected}")
                return selected
        except ValueError:
            pass
        print(f"❌ Enter a number between 1 and {len(json_files)}")


def pick_analysis_file():
    """List available analysis JSON files and let user choose."""
    print("\n📂 Select Analysis File")
    print("=" * 50)

    # Find all .json files in working dir that contain clip analysis data
    json_files = []
    for f in sorted(Path(WORKING_DIR).glob("*.json")):
        if f.name in ("ae_markers.json", "ae_instructions.json"):
            continue
        try:
            with open(f, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if "clips" in data and len(data["clips"]) > 0:
                json_files.append((f, len(data["clips"])))
        except Exception:
            continue

    if not json_files:
        print("❌ No analysis files found. Run amv_analyzer_gemini25.py first.")
        sys.exit(1)

    for i, (f, count) in enumerate(json_files, 1):
        print(f"  [{i}] {f.name}  ({count} clips)")

    while True:
        try:
            choice = int(input(f"\nChoose file (1-{len(json_files)}): "))
            if 1 <= choice <= len(json_files):
                selected = str(json_files[choice - 1][0])
                print(f"✅ Using: {selected}")
                return selected
        except ValueError:
            pass
        print(f"❌ Enter a number between 1 and {len(json_files)}")


def get_starting_marker_number(total_markers: int) -> int:
    """Ask user for the starting marker number."""
    print(f"\n📍 Marker Selection")
    print(f"Total markers available: {total_markers}")
    print("-" * 50)

    while True:
        try:
            user_input = input(
                f"Enter the starting marker number (1 to {total_markers}): "
            ).strip()
            start_num = int(user_input)

            if 1 <= start_num <= total_markers:
                return start_num
            else:
                print(f"❌ Please enter a number between 1 and {total_markers}")
        except ValueError:
            print("❌ Please enter a valid number")


def load_clips_metadata(clips_json_path: str) -> Dict[str, Any]:
    """Load analyzed clips metadata from JSON."""
    print(f"📂 Loading clips metadata...")
    try:
        with open(clips_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        clips = data.get("clips", {})
        print(f"✅ Loaded {len(clips)} analyzed clips")
        return clips
    except (json.JSONDecodeError, IOError, FileNotFoundError) as e:
        print(f"❌ Error loading clips metadata: {e}")
        sys.exit(1)


def load_markers(markers_json_path: str) -> tuple[List[Dict[str, Any]], int]:
    """Load beat markers from JSON."""
    print(f"📂 Loading markers...")
    try:
        with open(markers_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        all_markers = data.get("markers", [])

        if not all_markers:
            print("❌ No markers found in file!")
            sys.exit(1)

        print(f"✅ Loaded {len(all_markers)} total markers")

        start_marker_num = get_starting_marker_number(len(all_markers))

        start_index = start_marker_num - 1
        selected_markers = all_markers[start_index:]

        print(
            f"🎯 Processing {len(selected_markers)} markers (from #{start_marker_num})"
        )
        print(f"⚡ BRUTE FORCE MODE: 1 marker per call")
        print(f"🚀 Exploiting 1000 RPM capacity")

        for i, marker in enumerate(selected_markers, start=start_marker_num):
            marker["marker_number"] = i

        return selected_markers, start_marker_num

    except (json.JSONDecodeError, IOError, FileNotFoundError) as e:
        print(f"❌ Error loading markers: {e}")
        sys.exit(1)


def get_marker_time(marker: Dict[str, Any]) -> float:
    """Extract time from marker."""
    if "start_time" in marker:
        return float(marker["start_time"])
    elif "time" in marker:
        return float(marker["time"])
    elif "timestamp" in marker:
        return float(marker["timestamp"])
    return 0.0


def get_marker_intensity(marker: Dict[str, Any]) -> int:
    """Extract intensity from marker."""
    if "intensity" in marker:
        return int(marker["intensity"])
    elif "duration" in marker:
        duration = float(marker.get("duration", 1.0))
        if duration < 0.5:
            return 10
        elif duration < 0.8:
            return 8
        elif duration < 1.0:
            return 6
        return 4

    marker_num = marker.get("marker_number", 1)
    if marker_num % 8 == 0:
        return 10
    elif marker_num % 4 == 0:
        return 7
    return 5


def select_top_clips(
    clips: Dict[str, Any], target_intensity: int, used_clips: set
) -> List[tuple]:
    """Select top 50 clips matching target intensity."""
    scored = []
    for name, meta in clips.items():
        if name in used_clips:
            continue
        energy = meta.get("energy_score", 5.0)
        impact = meta.get("impact_frame_percent", 50)
        # Score by how close energy is to target intensity
        score = abs(energy - target_intensity)
        scored.append((name, energy, impact, score))

    # Sort by score (lower is better match)
    scored.sort(key=lambda x: x[3])
    return scored[:TOP_CLIPS]


def build_brute_prompt(marker: Dict[str, Any], top_clips: List[tuple]) -> str:
    """Build ultra-simple prompt for single marker."""

    marker_num = marker.get("marker_number", 0)
    marker_time = get_marker_time(marker)
    intensity = get_marker_intensity(marker)

    # Simple text format for clips (NO JSON!)
    clip_lines = []
    for name, energy, impact, _ in top_clips:
        clip_lines.append(f"{name} E:{energy} I:{impact}")

    clips_text = " | ".join(clip_lines)

    prompt = f"""MARKER: #{marker_num} | Time: {marker_time}s | Intensity: {intensity}/10

TOP 50 CLIPS (pick one):
{clips_text}

RULE: Match clip E to marker intensity ({intensity}).
CALC: t = {marker_time} - (2.5 * clip_I / 100)

OUTPUT ONLY:
{{"m":{marker_num},"c":"CLIP_NAME","t":TIMESTAMP}}

NO TEXT. ONLY JSON."""

    return prompt


def parse_brute_response(response_text: str) -> Optional[Dict[str, Any]]:
    """Parse brute force response."""
    text = response_text.strip()

    # Remove markdown code block markers
    text = re.sub(r"^```json\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    # Find JSON
    start = text.find("{")
    if start == -1:
        return None

    end = text.find("}", start)
    if end == -1:
        return None

    json_str = text[start : end + 1]

    try:
        data = json.loads(json_str)
        return {
            "marker_number": data.get("m") or data.get("marker_number"),
            "clip_name": data.get("c") or data.get("clip_name"),
            "timeline_start_time": data.get("t") or data.get("timeline_start_time"),
        }
    except:
        return None


def call_gemini_brute(prompt: str, api_key: str) -> Optional[Dict[str, Any]]:
    """Call Gemini with brute force config."""

    try:
        genai.configure(api_key=api_key)

        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            generation_config={
                "temperature": TEMPERATURE,
                "top_p": TOP_P,
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "response_mime_type": "application/json",
            },
        )

        response = model.generate_content(
            contents=prompt,
            generation_config={
                "temperature": TEMPERATURE,
                "top_p": TOP_P,
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "response_mime_type": "application/json",
            },
        )

        return parse_brute_response(response.text)

    except Exception as e:
        return None


def process_markers_brute(
    clips: Dict[str, Any],
    markers: List[Dict[str, Any]],
    api_key: str,
) -> List[Dict[str, Any]]:
    """Process markers one by one - BRUTE FORCE."""

    all_instructions = []
    used_clips = set()
    failed_markers = []

    total_markers = len(markers)

    print(f"\n⚡ BRUTE FORCE MODE")
    print(f"🎯 Processing {total_markers} markers ONE BY ONE")
    print(f"🚀 Using 1000 RPM capacity")
    print(f"⏱️  Rate limit: {RATE_LIMIT_DELAY}s between calls")
    print("=" * 70)

    for idx, marker in enumerate(markers, 1):
        marker_num = marker.get("marker_number", 0)

        print(f"\n[{idx}/{total_markers}] Marker #{marker_num}", end=" ")

        # Select top clips for this marker
        intensity = get_marker_intensity(marker)
        top_clips = select_top_clips(clips, intensity, used_clips)

        if not top_clips:
            print("⚠️  No clips available")
            failed_markers.append(marker_num)
            continue

        # Build prompt
        prompt = build_brute_prompt(marker, top_clips)

        # Call Gemini
        result = call_gemini_brute(prompt, api_key)

        # RETRY LOGIC: If first call fails, retry once with temperature=0.8
        if not result or not result.get("clip_name"):
            print("⚠️  Retrying with temperature=0.8...", end=" ")
            # Temporarily increase temperature for retry
            original_temp = TEMPERATURE
            globals()["TEMPERATURE"] = 0.8
            result = call_gemini_brute(prompt, api_key)
            globals()["TEMPERATURE"] = original_temp

        if result and result.get("clip_name"):
            clip_name = result["clip_name"]

            # Validate clip exists
            if clip_name not in clips:
                print(f"❌ Invalid clip: {clip_name}")
                failed_markers.append(marker_num)
                continue

            # Check not already used
            if clip_name in used_clips:
                print(f"⚠️  Clip already used: {clip_name}")
                failed_markers.append(marker_num)
                continue

            # Calculate timeline_start_time
            marker_time = get_marker_time(marker)
            clip_meta = clips[clip_name]
            impact_percent = clip_meta.get("impact_frame_percent", 50)

            if result.get("timeline_start_time") is None:
                timeline_start = marker_time - (
                    DEFAULT_CLIP_DURATION * (impact_percent / 100)
                )
            else:
                timeline_start = float(result["timeline_start_time"])

            # Build instruction
            instruction = {
                "marker_number": marker_num,
                "marker_time": marker_time,
                "clip_name": clip_name,
                "timeline_start_time": round(timeline_start, 3),
                "impact_frame_percent": impact_percent,
                "clip_energy_score": clip_meta.get("energy_score", 5.0),
                "clip_vibe": clip_meta.get("vibe", "neutral"),
            }

            all_instructions.append(instruction)
            used_clips.add(clip_name)
            print(f"✅ {clip_name} @ {timeline_start:.2f}s")

        else:
            print("❌ Failed")
            failed_markers.append(marker_num)

        # Rate limiting (1000 RPM = ~16 calls/sec, we use 20/sec with 0.05s delay)
        if idx < total_markers:
            time.sleep(RATE_LIMIT_DELAY)

        # Progress update every 10 markers
        if idx % 10 == 0:
            print(
                f"\n📊 Progress: {idx}/{total_markers} | Success: {len(all_instructions)} | Failed: {len(failed_markers)}"
            )

    print("\n" + "=" * 70)
    print(f"✅ Complete: {len(all_instructions)}/{total_markers} markers processed")
    if failed_markers:
        print(
            f"⚠️  Failed markers: {failed_markers[:10]}{'...' if len(failed_markers) > 10 else ''}"
        )

    return all_instructions


def save_instructions(instructions: List[Dict[str, Any]], start_marker_num: int):
    """Save the final AE instructions to JSON."""

    output_data = {
        "instructions": instructions,
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "model": MODEL_NAME,
            "mode": "BRUTE_FORCE_SINGLE_MARKER",
            "start_marker": start_marker_num,
            "total_instructions": len(instructions),
            "batch_size": BATCH_SIZE,
        },
    }

    try:
        with open(OUTPUT_INSTRUCTIONS_JSON, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
        print(f"\n💾 Saved: {OUTPUT_INSTRUCTIONS_JSON}")
        print(f"📊 Total: {len(instructions)} clips assigned")
    except IOError as e:
        print(f"❌ Error saving: {e}")
        sys.exit(1)


def print_summary(instructions: List[Dict[str, Any]]):
    """Print summary."""
    print("\n" + "=" * 70)
    print("🎬 BRUTE FORCE COMPLETE")
    print("=" * 70)

    if not instructions:
        print("⚠️  No instructions!")
        return

    print(f"\n🎬 First 3 assignments:")
    for inst in instructions[:3]:
        print(
            f"   Marker #{inst['marker_number']} → {inst['clip_name']} @ {inst['timeline_start_time']:.2f}s"
        )

    print(f"\n🎯 Ready for After Effects!")
    print("=" * 70 + "\n")


def main():
    """Main execution - BRUTE FORCE."""
    print("\n" + "=" * 70)
    print("🎬 AE FLOW GENERATOR - BRUTE FORCE MODE")
    print("=" * 70)
    print(f"⚡ 1 marker per call")
    print(f"🚀 Exploiting 1000 RPM")
    print(f"🎯 {BATCH_SIZE} marker(s) per API call")
    print("=" * 70 + "\n")

    api_key = get_api_key_securely()
    clips_json_path = pick_analysis_file()
    clips = load_clips_metadata(clips_json_path)
    markers_json_path = pick_markers_file()
    markers, start_marker_num = load_markers(markers_json_path)

    if not markers:
        print("❌ No markers!")
        sys.exit(1)

    try:
        instructions = process_markers_brute(clips, markers, api_key)

        if not instructions:
            print("❌ No instructions generated!")
            sys.exit(1)

        save_instructions(instructions, start_marker_num)
        print_summary(instructions)

    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Exiting...")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        sys.exit(1)
