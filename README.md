# AMV Studio - AI-Powered AMV Automation for After Effects

An end-to-end toolkit that uses **Google Gemini 2.5 Flash Vision AI** to analyze anime clips and automatically place them on an **Adobe After Effects** timeline, synchronized to beat markers.

Built with AI-assisted development (vibecoding).

## What It Does

Creating an AMV (Anime Music Video) traditionally takes **4-8 hours** of manual clip selection and timeline placement. AMV Studio automates this:

1. **Exports beat markers** from your After Effects timeline
2. **Analyzes each clip** with Gemini 2.5 Flash (motion direction, energy, impact frame, shot type - 10 dimensions total)
3. **Assigns optimal clips** to each beat marker using a weighted scoring algorithm (energy match + motion continuity + shot type alternation)
4. **Places clips on the AE timeline** with frame-accurate synchronization via ExtendScript

**Result:** Initial assembly in under 1 hour instead of 4-8 hours.

## Architecture

```
After Effects              Python / AI                    After Effects
============              ==========                     ==============
[Beat Markers]
      |
      v
export_markers.jsx
      |
      v
ae_markers.json -------> amv_analyzer_gemini25.py
                                |
CLEAN_CLIPS/ (videos) -> [Gemini 2.5 Flash Vision]
                                |
                                v
                         synced_clips_gemini.json
                                |
                                v
                         AMV Studio Flow Engine
                         (or ae_flow_generator.py)
                                |
                                v
                         ae_instructions.json -------> apply_automation.jsx
                                                            |
                                                            v
                                                     [Clips on Timeline]
```

Three technology layers communicate via JSON:
- **After Effects (ExtendScript)** - Marker export & clip placement
- **Python + Gemini AI** - Clip analysis & intelligent matching
- **Streamlit Web UI** - Visual workflow with real-time preview

## Quick Start

### Prerequisites

```bash
pip install google-generativeai opencv-python streamlit
```

You'll need a [Gemini API key](https://aistudio.google.com/apikey) (free tier available).

### Option A: Web UI (AMV Studio)

```bash
# Windows
Run_AMV_Studio.bat

# Or manually
streamlit run amv_studio/app.py
```

Open `http://localhost:8501` and follow the 3-step wizard.

### Option B: CLI Pipeline

```bash
# Step 1: In After Effects, run export_markers.jsx
# (File > Scripts > Run Script File)

# Step 2: Analyze clips
python amv_analyzer_gemini25.py

# Step 3: Generate flow
python ae_flow_generator.py

# Step 4: In After Effects, run apply_automation.jsx
```

## The 4-Step Pipeline

### Step 1: Export Markers (`export_markers.jsx`)
Run inside After Effects. Reads composition/layer markers and exports them as JSON with timestamps and durations.

### Step 2: AI Clip Analysis (`amv_analyzer_gemini25.py`)
Uploads each video clip to Gemini 2.5 Flash and receives structured analysis:

| Attribute | Description |
|-----------|-------------|
| `energy_score` | Intensity rating (1.0 - 10.0) |
| `impact_frame_percent` | Where the visual peak occurs (0-100%) |
| `motion_direction` | Camera/subject movement type |
| `action_type` | Combat, energy blast, reaction shot, etc. |
| `shot_type` | Wide, medium, close-up, extreme close-up |
| `entry_motion` | How the clip starts |
| `exit_motion` | How the clip ends |
| `vibe` | Emotional category |
| `visual_weight` | Screen space occupation |
| `motion_speed` | Energy curve description |

### Step 3: Flow Generation

**AMV Studio (local, zero API cost):** Weighted scoring algorithm:
```
score = (energy_match * w1 + motion_continuity * w2 + shot_alternation * w3) / (w1 + w2 + w3)
```

**Standalone CLI:** One Gemini API call per marker with retry logic.

### Step 4: Apply to After Effects (`apply_automation.jsx`)
Reads the instructions JSON and places each clip on the timeline. The impact frame aligns exactly with the beat marker:
```
timeline_start = marker_time - (clip_duration * impact_percent / 100)
```

## AMV Studio Web UI

The Streamlit app provides:
- **3-step wizard** with visual progress tracking
- **Configurable weights** for energy, continuity, and shot type matching
- **Flow preview** with motion icons, energy bars, and continuity indicators
- **Continuity report** detecting rough transitions
- **Incremental save** - crash-resilient, resumes from last analyzed clip

## Project Structure

```
.
├── export_markers.jsx          # AE: Export beat markers to JSON
├── apply_automation.jsx        # AE: Place clips on timeline (surgical trim)
├── clip_automator.jsx          # AE: Place clips on timeline (interval-based)
├── amv_analyzer_gemini25.py    # CLI: Gemini clip analyzer
├── ae_flow_generator.py        # CLI: Gemini flow generator
├── Run_AMV_Studio.bat          # One-click launcher
├── requirements.txt            # Python dependencies
├── amv_studio/                 # Streamlit Web App
│   ├── app.py                  # Main entry point
│   ├── core/
│   │   ├── analyzer.py         # ClipAnalyzer + Gemini integration
│   │   ├── flow_engine.py      # Weighted scoring algorithm
│   │   ├── marker_reader.py    # Marker JSON parser
│   │   └── instruction_writer.py   # AE instruction generator
│   └── ui/
│       ├── sidebar.py          # Settings panel
│       ├── preview.py          # Flow visualization
│       └── progress.py         # Live logging
└── CLEAN_CLIPS/                # Your source clips go here
```

## Key Engineering Decisions

- **JSON as universal interchange** - All components communicate via JSON files. Any step can be re-run independently.
- **Impact frame alignment** - Clips are placed so the action peak (not frame 0) aligns with the beat. This produces dramatically better sync than naive placement.
- **Local Flow Engine vs API** - Initial version used one Gemini call per marker (slow, expensive). The Flow Engine runs locally with zero API cost and configurable weights.
- **Incremental persistence** - Results saved after every clip analysis. A crash at clip 300/500 loses zero progress.
- **ExtendScript undo groups** - All timeline modifications can be reversed with Ctrl+Z.

## Tech Stack

| Component | Technology |
|-----------|-----------|
| AI Model | Google Gemini 2.5 Flash (multimodal video) |
| Backend | Python 3.8+ |
| Web UI | Streamlit |
| Video Processing | OpenCV |
| AE Scripting | ExtendScript (JSX) |
| Data Format | JSON |

## License

MIT
