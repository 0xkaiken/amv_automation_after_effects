#!/usr/bin/env python3
"""
ITEM-PERFECT AMV Analyzer using Gemini 2.5 Flash API
Production-ready script with security, resilience, and persistence features.
"""

import google.generativeai as genai
import json
import os
import re
import time
import signal
import sys
import cv2
from pathlib import Path
from getpass import getpass
from datetime import datetime

# ============================================================================
# CONFIGURATION (Easily adjustable at top of file)
# ============================================================================
INPUT_DIRECTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CLEAN_CLIPS")
OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_NAME = "gemini-2.5-flash"
POLL_INTERVAL = 2  # seconds between file state checks
MAX_CLIP_DURATION = 60  # seconds — clips longer than this are skipped

# EXCLUSION LIST: Files to ignore (not anime clips)
# v_0001 (single clip) AND v_0004 through v_0074 (range)
IGNORE_SINGLE = 1  # v_0001
IGNORE_RANGE_START = 4  # v_0004
IGNORE_RANGE_END = 74  # v_0074 (inclusive)

# ============================================================================
# GLOBAL STATE
# ============================================================================
SHUTDOWN_REQUESTED = False


def signal_handler(sig, frame):
    """Graceful shutdown on Ctrl+C"""
    global SHUTDOWN_REQUESTED
    print("\n\n⚠️  Shutdown signal received. Saving progress and exiting...")
    SHUTDOWN_REQUESTED = True
    sys.exit(0)


def get_api_key_securely():
    """
    Securely prompt for API key without echoing to console.
    """
    print("🔐 Gemini API Key Required")
    print("=" * 50)
    api_key = getpass("Enter your Gemini API key (input hidden): ")

    if not api_key or not api_key.strip():
        print("❌ API key cannot be empty. Exiting.")
        sys.exit(1)

    return api_key.strip()


def get_output_filename():
    """Prompt user for the output JSON filename."""
    print("\n📁 Output File Name")
    print("=" * 50)
    name = input("Enter output JSON filename (without .json): ").strip()
    if not name:
        print("❌ Filename cannot be empty. Exiting.")
        sys.exit(1)
    # Sanitize: remove .json if user added it
    if name.endswith(".json"):
        name = name[:-5]
    output_path = os.path.join(OUTPUT_DIR, f"{name}.json")
    print(f"📄 Output: {output_path}")
    return output_path


def select_clips(video_files):
    """Let user choose which clips to analyze by list position."""
    total = len(video_files)
    print(f"\n🎯 Clip Selection")
    print("=" * 50)
    print(f"Total eligible clips: {total}")
    print()
    print("Options:")
    print("  all       — Analyze all clips")
    print("  42        — Analyze only clip #42")
    print("  100-200   — Analyze clips #100 through #200")
    print()

    while True:
        choice = input("Enter selection: ").strip().lower()

        if not choice:
            print("❌ Selection cannot be empty.")
            continue

        if choice == "all":
            print(f"✅ Processing all {total} clips")
            return video_files

        # Try range: "100-200"
        range_match = re.match(r"^(\d+)\s*-\s*(\d+)$", choice)
        if range_match:
            start = int(range_match.group(1))
            end = int(range_match.group(2))
            if start < 1 or end > total or start > end:
                print(f"❌ Invalid range. Must be between 1 and {total}.")
                continue
            selected = video_files[start - 1:end]
            print(f"✅ Selected {len(selected)} clips (#{start} to #{end})")
            return selected

        # Try single number: "42"
        if choice.isdigit():
            idx = int(choice)
            if idx < 1 or idx > total:
                print(f"❌ Must be between 1 and {total}.")
                continue
            selected = [video_files[idx - 1]]
            print(f"✅ Selected clip #{idx}: {selected[0].name}")
            return selected

        print("❌ Invalid input. Enter 'all', a number, or a range like '100-200'")


def load_existing_data(output_path):
    """
    Load existing analysis data from JSON file if it exists.
    Returns dict with 'clips' and 'metadata' keys.
    """
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            print(
                f"📂 Loaded existing data: {len(data.get('clips', {}))} clips already analyzed"
            )
            return data
        except (json.JSONDecodeError, IOError) as e:
            print(f"⚠️  Could not load existing JSON: {e}. Starting fresh.")
            return {"clips": {}, "metadata": {}}

    return {"clips": {}, "metadata": {}}


def clear_existing_data(output_path):
    """
    Clear the existing JSON file to start fresh.
    Removes old analyses for a clean restart.
    """
    if os.path.exists(output_path):
        try:
            os.remove(output_path)
            print("🗑️  Cleared existing analysis data for fresh start")
        except IOError as e:
            print(f"⚠️  Could not clear existing JSON: {e}")


def save_data(data, output_path):
    """
    Save analysis data to JSON file.
    """
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except IOError as e:
        print(f"❌ Error saving JSON: {e}")


def wait_for_file_active(file_obj, timeout=300):
    """
    Poll file state until it becomes 'ACTIVE'.
    Timeout after 5 minutes.
    """
    start_time = time.time()

    while file_obj.state.name != "ACTIVE":
        if time.time() - start_time > timeout:
            raise TimeoutError(f"File processing timeout after {timeout}s")

        time.sleep(POLL_INTERVAL)
        # Re-fetch the file to get updated state
        file_obj = genai.get_file(file_obj.name)

    return file_obj


def extract_json_from_response(response_text):
    """
    Extract JSON from Gemini response.
    Handles both raw JSON and markdown-wrapped JSON.
    Also handles case where API returns a list instead of a dictionary.
    """
    response_text = response_text.strip()

    # Try to find JSON block if wrapped in markdown
    if "```json" in response_text:
        start = response_text.find("```json") + 7
        end = response_text.find("```", start)
        if end > start:
            response_text = response_text[start:end].strip()
    elif "```" in response_text:
        start = response_text.find("```") + 3
        end = response_text.find("```", start)
        if end > start:
            response_text = response_text[start:end].strip()

    # Parse JSON
    try:
        result = json.loads(response_text)
        # Handle case where API returns a list instead of a dictionary
        if isinstance(result, list):
            result = result[0] if len(result) > 0 else {}
        return result
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Could not parse JSON from response: {e}\nResponse: {response_text}"
        )


def analyze_clip(client, video_path):
    """
    Analyze a single video clip using Gemini 2.5 Flash.
    Returns analysis dict or None if failed.
    """
    try:
        # Upload file
        print(f"  📤 Uploading {Path(video_path).name}...", end=" ", flush=True)
        video_file = genai.upload_file(path=video_path)
        print("✓")

        # Wait for file to be processed
        print(f"  ⏳ Processing...", end=" ", flush=True)
        video_file = wait_for_file_active(video_file)
        print("✓")

        # Prepare prompt - Elite AMV Director Analysis
        prompt = """You are an Elite AMV Director & Professional Editor specialized in high-energy rhythmic synchronization.

Analyze this anime clip with frame-by-frame precision for AMV synchronization. Your analysis will be used to map clips to specific beat markers.

CRITICAL ANALYSIS REQUIREMENTS:

1. IMPACT_FRAME_PERCENT (0-100): This is CRUCIAL for sync calculations.
   - Locate the EXACT frame where the visual peak/impact occurs
   - This is the frame where the action hits hardest (sword impact, explosion, punch landing)
   - DO NOT default to 0 or 100 unless the entire clip is truly uniform
   - Example: A 2-second clip at 30fps = 60 frames. If impact is at frame 24, impact_frame_percent = 40

2. ENERGY_SCORE (1-10, use decimals like 8.5):
   - 9.0-10.0: Maximum intensity drops (explosions, heavy impacts, climactic moments)
   - 8.0-8.9: High energy action (fast combat, dramatic reveals)
   - 6.0-7.9: Medium energy (character movement, dialogue with emotion)
   - 4.0-5.9: Low-medium (walking, environmental shots)
   - 1.0-3.9: Stillness, build-ups, atmospheric shots

3. MOTION_DIRECTION: Be specific for continuity planning
   - camera_movement: fast_zoom_in, slow_zoom_out, pan_left, pan_right, tilt_up, tilt_down
   - subject_motion: character_enters_left, character_exits_right, chaotic_rotation, shaky_static
   - transition_types: whip_pan, match_cut_ready, speed_ramp_in, speed_ramp_out

4. MOTION_SPEED: Describe the energy curve
   - accelerating, decelerating, constant_fast, constant_slow, abrupt_stop, slow_build

5. ACTION_TYPE: Precise categorization
   - Combat: sword_slash, sword_clash, punch_impact, kick_landing, block_parry, dodge_roll
   - Energy: energy_blast, aura_burst, transformation_sequence, power_up
   - Character: eye_close_up, reaction_shot, scream_shout, determined_expression
   - Impact: heavy_impact, ground_shatter, explosion, debris_scatter
   - Movement: falling, jumping, landing, running, sliding

6. VIBE: Specific emotional categories for thematic grouping
   - High Intensity: high_octane_aggression, bloodlust, fierce_anticipation, determined_rage
   - Medium: tension_building, dramatic_reveal, heroic_resolve
   - Low: stillness, mysterious, melancholic, ethereal, contemplative

7. VISUAL_WEIGHT: light/medium/heavy - How much screen space the action occupies

Return ONLY JSON:
{
  "motion_direction": "specific_camera_or_subject_motion",
  "motion_speed": "energy_curve_description",
  "action_type": "precise_action_category",
  "energy_score": 8.5,
  "impact_frame_percent": 45,
  "vibe": "specific_emotional_category",
  "visual_weight": "light/medium/heavy"
}"""

        # Call Gemini
        print(f"  🤖 Analyzing...", end=" ", flush=True)
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content([prompt, video_file])
        print("✓")

        # Parse response
        analysis = extract_json_from_response(response.text)

        # Clean up uploaded file
        try:
            genai.delete_file(video_file.name)
        except Exception:
            pass  # Ignore cleanup errors

        return analysis

    except Exception as e:
        print(f"\n  ❌ Error: {str(e)}")
        return None


def extract_file_number(filename):
    """
    Extract the numeric portion from a filename like 'v_0001.mp4' -> 1.
    Returns None if no number found.
    """
    match = re.search(r"v_(\d+)", filename)
    if match:
        return int(match.group(1))
    return None


def should_ignore_file(filename):
    """
    Check if a file should be ignored based on exclusion rules.
    Ignores v_0001 (single) AND v_0004 through v_0074 (range).
    v_0002 and v_0003 are processed (anime clips).
    """
    file_num = extract_file_number(filename)
    if file_num is None:
        return False
    # Ignore v_0001 specifically
    if file_num == IGNORE_SINGLE:
        return True
    # Ignore range v_0004 to v_0074
    if IGNORE_RANGE_START <= file_num <= IGNORE_RANGE_END:
        return True
    return False


def get_clip_duration(video_path):
    """Get video duration in seconds using OpenCV."""
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    if fps > 0:
        return frame_count / fps
    return 0


def get_video_files():
    """
    Get all video files from INPUT_DIRECTORY.
    Supports .mp4 and .mov extensions.
    Filters out files in the ignore range (v_0001 to v_0074).
    Returns sorted list of file paths.
    """
    input_path = Path(INPUT_DIRECTORY)

    if not input_path.exists():
        print(f"❌ Input directory not found: {INPUT_DIRECTORY}")
        sys.exit(1)

    video_files = []
    ignored_count = 0
    for ext in ["*.mp4", "*.mov"]:
        for file_path in input_path.glob(ext):
            if should_ignore_file(file_path.name):
                ignored_count += 1
                continue
            video_files.append(file_path)

    # Sort alphabetically
    video_files.sort(key=lambda x: x.name)

    if ignored_count > 0:
        print(
            f"🚫 Ignored {ignored_count} non-anime clips (v_{IGNORE_SINGLE:04d} and v_{IGNORE_RANGE_START:04d} to v_{IGNORE_RANGE_END:04d})"
        )

    return video_files


def main():
    """
    Main execution flow.
    TURBO MODE: Processes clips at maximum speed with paid API limits (1000 RPM / 10K RPD).
    """

    # Register signal handler for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)

    print("\n" + "=" * 70)
    print("🎬 ITEM-PERFECT AMV ANALYZER (Gemini 2.5 Flash - TURBO MODE)")
    print("=" * 70)

    # Get API key securely
    api_key = get_api_key_securely()
    genai.configure(api_key=api_key)

    # Get output filename from user
    output_json = get_output_filename()

    print("\n✅ API key configured")
    print("🚀 TURBO MODE ENABLED - Processing at maximum speed!")
    print("🗑️  Starting FRESH - clearing old analyses\n")

    # Clear existing data for fresh start
    clear_existing_data(output_json)

    # Initialize fresh data structure
    data = {"clips": {}, "metadata": {}}

    # Get video files
    video_files = get_video_files()
    video_files = select_clips(video_files)
    total_clips = len(video_files)

    if total_clips == 0:
        print(f"❌ No video files found in {INPUT_DIRECTORY}")
        sys.exit(1)

    print(f"📊 Found {total_clips} video clips to process\n")

    # Process each clip
    success_count = 0
    skipped_long = 0

    for idx, video_path in enumerate(video_files, 1):
        filename = video_path.name

        # Check if already analyzed
        if filename in data["clips"]:
            print(f"⏭️  [{idx}/{total_clips}] Skipping {filename} - already analyzed")
            continue

        # Check clip duration
        duration = get_clip_duration(video_path)
        if duration > MAX_CLIP_DURATION:
            print(f"  Skipping {filename} — duration {duration:.1f}s exceeds {MAX_CLIP_DURATION}s cap\n")
            skipped_long += 1
            continue

        # Progress report
        print(f"🎬 [{idx}/{total_clips}] Analyzing: {filename}...")

        # Analyze clip
        analysis = analyze_clip(genai, str(video_path))

        if analysis:
            # Store result
            data["clips"][filename] = analysis
            success_count += 1

            # Print success with details
            energy = analysis.get("energy_score", "N/A")
            vibe = analysis.get("vibe", "N/A")
            print(f"✅ {filename} | Energy: {energy} | Vibe: {vibe}\n")

            # Save after every successful analysis
            save_data(data, output_json)
        else:
            print(f"❌ Error analyzing {filename}: Analysis failed\n")

    # Update metadata
    data["metadata"] = {
        "model": MODEL_NAME,
        "total_clips": total_clips,
        "analyzed_clips": len(data["clips"]),
        "analyzed_at": datetime.now().isoformat(),
    }

    # Final save
    save_data(data, output_json)

    # Summary
    print("\n" + "=" * 70)
    print(f"🏆 ANALYSIS COMPLETE! {success_count}/{total_clips} clips analyzed.")
    if skipped_long > 0:
        print(f"⏩ {skipped_long} clip(s) skipped (exceeded {MAX_CLIP_DURATION}s duration cap)")
    print(f"📁 Results saved to: {output_json}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user. Exiting...")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        sys.exit(1)
