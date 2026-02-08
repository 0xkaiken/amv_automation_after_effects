# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an **Anime Clip Analyzer & Auto-Renamer** toolkit for After Effects AMV editing workflows. It uses AI vision models to analyze anime video clips and automatically rename them based on detected motion, action, and visual effects.

## Architecture

### AMV Editing Pipeline (4 Steps)

The main workflow for syncing clips to beat markers in After Effects:

#### Step 1: Export Markers from After Effects
- **Script**: `export_markers.jsx` (run in AE: File > Scripts > Run Script File)
- **Input**: After Effects timeline with beat markers
- **Output**: `ae_markers.json`

#### Step 2: Analyze Clips with Gemini
- **Script**: `amv_analyzer_gemini25.py`
- **API**: Gemini 2.5 Flash
- **Input**: Video clips in `CLEAN_CLIPS/` folder
- **Output**: `synced_clips_gemini.json`

#### Step 3: Generate Clip Placement Instructions
- **Script**: `ae_flow_generator.py`
- **API**: Gemini 2.5 Flash
- **Input**: `ae_markers.json` + `synced_clips_gemini.json`
- **Output**: `ae_instructions.json`

#### Step 4: Apply Automation in After Effects
- **Script**: `apply_automation.jsx` (run in AE: File > Scripts > Run Script File)
- **Input**: `ae_instructions.json`
- **Output**: Clips placed on AE timeline at correct markers

### After Effects Scripts

- `export_markers.jsx` - Exports timeline markers to JSON for the Python pipeline
- `apply_automation.jsx` - Reads instructions JSON and places clips on the timeline

### Alternative Analyzers

For standalone clip renaming (not part of main AMV pipeline):

1. **Kimi Version** (`anime_clip_analyzer_kimi.py`) - Uses Kimi 2.5 Vision API (Moonshot)
2. **Local Version** (`anime_clip_analyzer_local.py`) - Uses Ollama + LLaVA (offline, free)

These analyzers extract frames, send to vision AI, and rename files based on detected motion/action/effects.

### Data Files

- `clips_library.json` - Master clip metadata
- `synced_clips_gemini.json` - Gemini-analyzed clip attributes
- `ae_markers.json` - Beat markers exported from After Effects
- `ae_instructions.json` - Final clip placement instructions for AE

## Common Commands

### AMV Pipeline (Main Workflow)

```bash
# Step 1: In After Effects, run File > Scripts > Run Script File > export_markers.jsx
# This creates ae_markers.json

# Step 2: Analyze clips
python amv_analyzer_gemini25.py
# Creates synced_clips_gemini.json

# Step 3: Generate placement instructions
python ae_flow_generator.py
# Prompts for API key and starting marker number
# Creates ae_instructions.json

# Step 4: In After Effects, run File > Scripts > Run Script File > apply_automation.jsx
# Places clips on timeline according to instructions
```

### Alternative Analyzers (Standalone Renaming)

```batch
# Kimi Vision analyzer (requires API key)
Run_Analyzer.bat
python anime_clip_analyzer_kimi.py "C:\path\to\clips" --api-key YOUR_KEY
python anime_clip_analyzer_kimi.py "C:\path\to\clips" --dry-run --frames 3

# Local LLaVA analyzer (requires Ollama)
Run_Local_Analyzer.bat
python anime_clip_analyzer_local.py "C:\path\to\clips" --model llava-phi3
```

## Dependencies

```bash
# Core (all versions)
pip install opencv-python

# Kimi version
pip install openai

# Local version
pip install requests
# Also requires: Ollama installed + `ollama pull llava`

# Gemini version
pip install google-generativeai
```

## Environment Variables

- `KIMI_API_KEY` or `MOONSHOT_API_KEY` - For Kimi analyzer
- Gemini API key is prompted interactively at runtime

## Naming Convention Output

Videos are renamed to format: `{direction}_{action}_{effect}_{number}.{ext}`

**Direction values:** left, right, forward, backward, up, down, zoom_in, zoom_out, static, diagonal

**Action values:** punch, kick, slash, stab, jump, run, dash, transform, energy_release, magic_cast, block, dodge, stand, walk, fall, clash, impact, explosion, spin, power_up

**Effect values:** fire, lightning, energy, glow, aura, blood, spark, speed_lines, shockwave, blue, red, purple, green, gold, orange, none

## Folder Structure

- `CLEAN_CLIPS/` - Source clips for analysis (v_XXXX format)
- `TOXIC_CLIPS/` - Already-analyzed clips with descriptive names
- `[Anime Name] (count)/` - Organized clips by anime series
