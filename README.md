# SwimAnalyzer

A native Mac app that analyzes swim videos using AI-powered pose estimation. Upload a video, enter the swimmer's biometrics, and get a full biomechanical breakdown — dive angle, underwater distance, stroke rate, propulsive force, and an overall optimality score.

---

## How it works

1. **SwiftUI Mac app** — the UI where you upload videos and view results
2. **Python backend** — runs MediaPipe pose estimation and computes all metrics
3. **JSON bridge** — Swift calls Python as a subprocess and reads structured output

---

## Requirements

- **Mac** with macOS 13 (Ventura) or later
- **Xcode 15+** (free on the Mac App Store)
- **Python 3.10+** (`python3 --version` to check)

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/SwimAnalyzer.git
cd SwimAnalyzer
```

### 2. Install Python dependencies

```bash
pip3 install -r requirements.txt
```

This installs:
- `mediapipe` — Google's pose estimation library
- `opencv-python` — video frame extraction
- `numpy` — numerical computation

### 3. Test the Python backend (optional)

```bash
cd analyzer
python3 main.py --video /path/to/test_video.mp4 --profile '{"height_cm":178,"weight_kg":72,"level":"intermediate","stroke":"freestyle","pool_length":50,"name":"Test"}'
```

You should see JSON output with the full analysis report.

### 4. Open in Xcode

```bash
open SwimAnalyzer.xcodeproj
```

Hit **Cmd+R** to build and run.

---

## Using the app

1. Fill in the swimmer's **height, weight, experience level, and stroke**
2. **Drag a video** into the drop zone (or click to browse)
   - Side-view angle gives the best results
   - MP4, MOV, AVI all work
3. Click **Analyze Swim**
4. Wait ~30–60 seconds while MediaPipe processes the video
5. Review the results — score, phase breakdown, metrics, and coaching feedback

---

## Tips for best results

- **Camera angle**: side-on view at pool level is ideal
- **Lighting**: good lighting improves pose detection accuracy
- **Resolution**: 720p or higher recommended
- **Full swim**: include the dive, full underwater phase, and at least 10 strokes

---

## Project structure

```
SwimAnalyzer/
├── SwimAnalyzer/              ← SwiftUI Mac app
│   ├── App.swift              ← App entry point
│   ├── ContentView.swift      ← Main layout + sidebar
│   ├── ResultsView.swift      ← Analysis dashboard
│   ├── AnalyzerViewModel.swift← Calls Python, manages state
│   └── Models.swift           ← Data models
├── analyzer/                  ← Python backend
│   ├── main.py                ← Entry point (called by Swift)
│   ├── pose.py                ← MediaPipe pose extraction
│   ├── phases.py              ← Phase segmentation
│   ├── metrics.py             ← Speed, force, stroke rate, DPS
│   └── scorer.py              ← Personalized scoring engine
├── requirements.txt
└── README.md
```

---

## Metrics explained

| Metric | What it measures | How it's computed |
|---|---|---|
| Top speed | Peak horizontal velocity | Keypoint displacement × real-world scale |
| Stroke rate | Strokes per minute | FFT of wrist Y-position over time |
| Underwater distance | Distance during underwater phase | Velocity × time integration |
| Propulsive force | Estimated thrust (N) | Mass × peak acceleration (75th percentile) |
| Distance per stroke | Propulsion efficiency | Avg speed ÷ stroke frequency |
| Body roll | Hip-shoulder rotation | Shoulder keypoint angle vs horizontal |
| Dive angle | Entry angle | Spine vector angle during dive phase |

> **Note on force**: Propulsive force is estimated from video-derived acceleration × body mass. For true force measurement, a force plate or instrumented paddle is needed.

---

## Contributing

PRs welcome! Areas for improvement:
- Underwater pose detection (lighting/refraction correction)
- Multi-lap analysis
- Butterfly and breaststroke phase detection refinement
- Comparison across multiple swims

---

## License

MIT
