# Face Control

**A hands-free way to use a computer.** Face Control lets someone who cannot use their hands drive a normal Windows PC with head movement, eye blinks, gaze, mouth and voice: move the cursor, click, drag, scroll, type on an on-screen keyboard, and run the machine by speaking.

It exists so that a person who cannot use a mouse or keyboard can still use a computer on their own terms, at their own desk, without waiting for someone to move the pointer for them.

Version 8.0.0 · Python · PySide6 (Qt) · MediaPipe · Windows 10/11

---

## Demo

A screen recording of Face Control running on Windows: the control panel, the live camera view, and the Arabic on-screen keyboard opening as a key highlights. The face in the video is mosaicked on purpose.

[Watch the full demo, 19 seconds](docs/demo/facecontrol-demo.mp4)

![Face Control demo: the control panel, the camera view and the Arabic on-screen keyboard with one key highlighted](docs/demo/facecontrol-preview.gif)

## What it looks like

![Face Control running: the control panel, the camera view with the face mesh, the on-screen Arabic keyboard and the action buttons](docs/screenshots/control-panel.png)

The control panel on the right, the camera with the live face mesh in the middle, the on-screen Arabic keyboard across the bottom, and the action buttons on the left. The face in the camera is a test frame, not a user: it is there to show the landmark mesh and the blink and mouth signals being read.

## Who it is for

People with little or no use of their hands, for example from ALS, a spinal cord injury, cerebral palsy, muscular dystrophy, a stroke, a severe tremor or a repetitive strain injury. It is built to be set up once by a helper (a family member, carer or occupational therapist) and then used day to day by the person it is for.

Nothing about it needs a special device. A webcam and a normal PC are enough, which also means it can be tried before anything is bought.

## What it does

- **Head movement moves the pointer.** Turn or tilt your head and the cursor follows, smoothed so it does not jitter and with a gentle acceleration curve so small movements near the centre are precise.
- **Blinks are the buttons.** A short deliberate blink is a left click, two blinks a double click, a longer one a right click, a longer one still starts a drag that the next deliberate blink releases. Involuntary blinking is filtered out by duration.
- **Dwell mode** clicks by staring: hold the pointer inside a small circle for about a second.
- **Opening the mouth** starts and stops scrolling, and while scrolling the head scrolls.
- **An on-screen keyboard** with Arabic, English, numbers, shortcuts, app launchers and quick phrases, with word prediction.
- **Voice commands**, either fully offline (Vosk) or online (Google speech), in Arabic or English, plus spoken feedback.
- **A companion can pause it instantly** with `Ctrl+Alt+P` from any program.

## Architecture

Four parts, and only one of them touches the camera.

```mermaid
flowchart TB
  APP["Application (app.py)<br/>wires the parts together, owns the global hotkey"]
  subgraph UI["Qt interface"]
    MW["MainWindow<br/>control panel, camera view, settings pages"]
    KB["KeyboardWindow<br/>Arabic, English, numbers, shortcuts, apps, phrases"]
    OV["Toolbar and progress ring<br/>floating windows that never take focus"]
    HUB["DwellHub<br/>dwell timer for on-screen buttons"]
  end
  subgraph CAM["Camera thread"]
    CW["CameraWorker<br/>owns the camera, 640x480 at 30 fps"]
    FD["FaceDetector<br/>MediaPipe FaceLandmarker"]
  end
  CORE["Controller (engine.py)<br/>pure logic: no camera, no Qt"]
  subgraph OUT["Output"]
    SO["SystemOutput<br/>cursor, clicks, keystrokes, text"]
    SN["Sounds<br/>short beeps"]
  end
  subgraph VOICE["Voice, optional"]
    VS["VoiceService<br/>Vosk offline or Google online"]
    CM["commands.match()<br/>phrase to action"]
  end
  CFG["Config<br/>settings.json"]
  PRED["Predictor<br/>word suggestions"]

  APP --> MW
  APP --> KB
  APP --> OV
  APP --> CORE
  APP --> VS
  CW --> FD
  FD --> CORE
  CORE --> SO
  CORE --> SN
  CORE -.->|"state for the UI"| MW
  KB --> HUB
  OV --> HUB
  HUB -.->|"suppress the general dwell"| CORE
  VS --> CM
  CM --> CORE
  KB --> SO
  CFG -.-> CORE
  CFG -.-> CW
  PRED -.-> KB
```

### One frame, from camera to action

```mermaid
flowchart LR
  A["Camera frame<br/>BGR, 640x480"] --> B["Flip horizontally,<br/>convert to RGB"]
  B --> C["MediaPipe FaceLandmarker<br/>landmarks, blendshapes,<br/>transformation matrix"]
  C --> D["FaceSignals<br/>yaw, pitch, nose x and y,<br/>blink left and right, jaw"]
  D --> E["Controller.step()"]
  E --> F["Pointer target<br/>head rotation or nose position"]
  F --> G["One Euro filter<br/>and acceleration curve"]
  G --> H["Cursor move"]
  E --> I["Blink classifier<br/>how long the eyes stayed shut"]
  I --> J["Click, right click, double click,<br/>drag start and drag end"]
  E --> K["Dwell timer<br/>pointer held inside the radius"]
  K --> L["Dwell action<br/>left, right, double, drag, scroll"]
  E --> M["Mouth open<br/>held for the mouth hold time"]
  M --> N["Scroll on or scroll off"]
  H --> O["Windows input<br/>cursor position, clicks, keystrokes"]
  J --> O
  L --> O
  N --> O
```

## How it works

Three layers, and the camera code never touches the control logic.

**1. Vision thread** (`facecontrol/vision.py`)

One thread owns the camera and nothing else does. Each frame goes to MediaPipe's FaceLandmarker in video mode, which returns face landmarks, blendshape scores for the eyes and mouth, and a facial transformation matrix. Head rotation comes from the transformation matrix (yaw and pitch in degrees), eye closure from `eyeBlinkLeft` / `eyeBlinkRight`, mouth opening from `jawOpen`. Those are packed into a small `FaceSignals` record and handed to the engine.

The model file, `face_landmarker.task`, is downloaded automatically the first time the camera starts (internet needed once). It is read as bytes rather than by path, so a Windows user name in Arabic or any other non-ASCII characters does not break it.

**2. Control engine** (`facecontrol/engine.py`)

Pure Python. No camera, no Qt, no screen calls of its own: it receives signals, a clock value, and an output object that it drives. `Controller.step(signals, now)` runs one frame and returns a snapshot the UI can draw. Inside it:

- pointer mapping, with a **One Euro filter** (strong smoothing when the head is still, little lag when it moves) and an acceleration curve;
- the blink classifier, which turns a sequence of closed/open states into click, double click, right click, drag start and drag end;
- the dwell timer;
- mouth and scroll state;
- calibration, pause, and the safety releases when the face is lost.

All state sits behind one lock, and time is passed in rather than read from the system clock, which is why the whole thing is testable with synthetic signals and a fake output (see `tests/test_engine.py`).

**3. Qt interface** (`facecontrol/app.py`, `facecontrol/ui/`)

The main window shows the live camera preview with landmarks drawn over the face, the current state, and every setting as a slider or toggle. Background threads hand events to the UI thread through Qt signals, so nothing touches widgets from the wrong thread.

Two floating windows sit on top of everything:

- a **progress ring around the cursor** that fills while a blink is being held or while a dwell is in progress, so the user can see what the computer is about to do;
- a **toolbar** showing the current dwell action, with pause, recenter, keyboard and settings buttons.

The keyboard and toolbar are created as no-activate, click-through-capable windows, so pressing them does not steal focus from the program being used. Dwell over the app's own buttons is suppressed, because those buttons run their own timers.

### Pointer mapping

By default the pointer follows head rotation: about 16° of yaw and 12° of pitch carry the cursor from the centre of the screen to the edge. Sensitivity, vertical boost and direction inversion are adjustable, and a **nose position** mode is available for someone who can move their head only a little. Recentring resets the neutral point to wherever the head is right now.

## Gestures

| Movement | Result |
|---|---|
| Turn / tilt the head | Move the pointer |
| Close the eyes about half a second | Left click |
| Two deliberate blinks | Double click |
| Keep the eyes closed 1 to 2 seconds | Right click |
| Keep the eyes closed 2 seconds or more | Start dragging; a deliberate blink releases |
| Hold the pointer still (dwell mode on) | The action chosen in the sidebar: left, right, double, drag or scroll |
| Open the mouth for about 0.6 s | Start or stop scrolling |
| `Ctrl+Alt+P` | Pause or resume (for the helper) |

Details worth knowing:


**A hands-free way to use a computer.** Face Control lets someone who cannot use their hands drive a normal Windows PC with head movement, eye blinks, gaze, mouth and voice: move the cursor, click, drag, scroll, type on an on-screen keyboard, and run the machine by speaking.

It exists so that a person who cannot use a mouse or keyboard can still use a computer on their own terms, at their own desk, without waiting for someone to move the pointer for them.

Version 8.0.0 · Python · PySide6 (Qt) · MediaPipe · Windows 10/11

---

## Demo

A screen recording of Face Control running on Windows: the control panel, the live camera view, and the Arabic on-screen keyboard opening as a key highlights. The face in the video is mosaicked on purpose.

[Watch the full demo, 19 seconds](docs/demo/facecontrol-demo.mp4)

![Face Control demo: the control panel, the camera view and the Arabic on-screen keyboard with one key highlighted](docs/demo/facecontrol-preview.gif)

## What it looks like

![Face Control running: the control panel, the camera view with the face mesh, the on-screen Arabic keyboard and the action buttons](docs/screenshots/control-panel.png)

The control panel on the right, the camera with the live face mesh in the middle, the on-screen Arabic keyboard across the bottom, and the action buttons on the left. The face in the camera is a test frame, not a user: it is there to show the landmark mesh and the blink and mouth signals being read.

## Who it is for

People with little or no use of their hands, for example from ALS, a spinal cord injury, cerebral palsy, muscular dystrophy, a stroke, a severe tremor or a repetitive strain injury. It is built to be set up once by a helper (a family member, carer or occupational therapist) and then used day to day by the person it is for.

Nothing about it needs a special device. A webcam and a normal PC are enough, which also means it can be tried before anything is bought.

## What it does

- **Head movement moves the pointer.** Turn or tilt your head and the cursor follows, smoothed so it does not jitter and with a gentle acceleration curve so small movements near the centre are precise.
- **Blinks are the buttons.** A short deliberate blink is a left click, two blinks a double click, a longer one a right click, a longer one still starts a drag that the next deliberate blink releases. Involuntary blinking is filtered out by duration.
- **Dwell mode** clicks by staring: hold the pointer inside a small circle for about a second.
- **Opening the mouth** starts and stops scrolling, and while scrolling the head scrolls.
- **An on-screen keyboard** with Arabic, English, numbers, shortcuts, app launchers and quick phrases, with word prediction.
- **Voice commands**, either fully offline (Vosk) or online (Google speech), in Arabic or English, plus spoken feedback.
- **A companion can pause it instantly** with `Ctrl+Alt+P` from any program.

## Architecture

Four parts, and only one of them touches the camera.

```mermaid
flowchart TB
  APP["Application (app.py)<br/>wires the parts together, owns the global hotkey"]
  subgraph UI["Qt interface"]
    MW["MainWindow<br/>control panel, camera view, settings pages"]
    KB["KeyboardWindow<br/>Arabic, English, numbers, shortcuts, apps, phrases"]
    OV["Toolbar and progress ring<br/>floating windows that never take focus"]
    HUB["DwellHub<br/>dwell timer for on-screen buttons"]
  end
  subgraph CAM["Camera thread"]
    CW["CameraWorker<br/>owns the camera, 640x480 at 30 fps"]
    FD["FaceDetector<br/>MediaPipe FaceLandmarker"]
  end
  CORE["Controller (engine.py)<br/>pure logic: no camera, no Qt"]
  subgraph OUT["Output"]
    SO["SystemOutput<br/>cursor, clicks, keystrokes, text"]
    SN["Sounds<br/>short beeps"]
  end
  subgraph VOICE["Voice, optional"]
    VS["VoiceService<br/>Vosk offline or Google online"]
    CM["commands.match()<br/>phrase to action"]
  end
  CFG["Config<br/>settings.json"]
  PRED["Predictor<br/>word suggestions"]

  APP --> MW
  APP --> KB
  APP --> OV
  APP --> CORE
  APP --> VS
  CW --> FD
  FD --> CORE
  CORE --> SO
  CORE --> SN
  CORE -.->|"state for the UI"| MW
  KB --> HUB
  OV --> HUB
  HUB -.->|"suppress the general dwell"| CORE
  VS --> CM
  CM --> CORE
  KB --> SO
  CFG -.-> CORE
  CFG -.-> CW
  PRED -.-> KB
```

### One frame, from camera to action

```mermaid
flowchart LR
  A["Camera frame<br/>BGR, 640x480"] --> B["Flip horizontally,<br/>convert to RGB"]
  B --> C["MediaPipe FaceLandmarker<br/>landmarks, blendshapes,<br/>transformation matrix"]
  C --> D["FaceSignals<br/>yaw, pitch, nose x and y,<br/>blink left and right, jaw"]
  D --> E["Controller.step()"]
  E --> F["Pointer target<br/>head rotation or nose position"]
  F --> G["One Euro filter<br/>and acceleration curve"]
  G --> H["Cursor move"]
  E --> I["Blink classifier<br/>how long the eyes stayed shut"]
  I --> J["Click, right click, double click,<br/>drag start and drag end"]
  E --> K["Dwell timer<br/>pointer held inside the radius"]
  K --> L["Dwell action<br/>left, right, double, drag, scroll"]
  E --> M["Mouth open<br/>held for the mouth hold time"]
  M --> N["Scroll on or scroll off"]
  H --> O["Windows input<br/>cursor position, clicks, keystrokes"]
  J --> O
  L --> O
  N --> O
```

## How it works

Three layers, and the camera code never touches the control logic.

**1. Vision thread** (`facecontrol/vision.py`)

One thread owns the camera and nothing else does. Each frame goes to MediaPipe's FaceLandmarker in video mode, which returns face landmarks, blendshape scores for the eyes and mouth, and a facial transformation matrix. Head rotation comes from the transformation matrix (yaw and pitch in degrees), eye closure from `eyeBlinkLeft` / `eyeBlinkRight`, mouth opening from `jawOpen`. Those are packed into a small `FaceSignals` record and handed to the engine.

The model file, `face_landmarker.task`, is downloaded automatically the first time the camera starts (internet needed once). It is read as bytes rather than by path, so a Windows user name in Arabic or any other non-ASCII characters does not break it.

**2. Control engine** (`facecontrol/engine.py`)

Pure Python. No camera, no Qt, no screen calls of its own: it receives signals, a clock value, and an output object that it drives. `Controller.step(signals, now)` runs one frame and returns a snapshot the UI can draw. Inside it:

- pointer mapping, with a **One Euro filter** (strong smoothing when the head is still, little lag when it moves) and an acceleration curve;
- the blink classifier, which turns a sequence of closed/open states into click, double click, right click, drag start and drag end;
- the dwell timer;
- mouth and scroll state;
- calibration, pause, and the safety releases when the face is lost.

All state sits behind one lock, and time is passed in rather than read from the system clock, which is why the whole thing is testable with synthetic signals and a fake output (see `tests/test_engine.py`).

**3. Qt interface** (`facecontrol/app.py`, `facecontrol/ui/`)

The main window shows the live camera preview with landmarks drawn over the face, the current state, and every setting as a slider or toggle. Background threads hand events to the UI thread through Qt signals, so nothing touches widgets from the wrong thread.

Two floating windows sit on top of everything:

- a **progress ring around the cursor** that fills while a blink is being held or while a dwell is in progress, so the user can see what the computer is about to do;
- a **toolbar** showing the current dwell action, with pause, recenter, keyboard and settings buttons.

The keyboard and toolbar are created as no-activate, click-through-capable windows, so pressing them does not steal focus from the program being used. Dwell over the app's own buttons is suppressed, because those buttons run their own timers.

### Pointer mapping

By default the pointer follows head rotation: about 16° of yaw and 12° of pitch carry the cursor from the centre of the screen to the edge. Sensitivity, vertical boost and direction inversion are adjustable, and a **nose position** mode is available for someone who can move their head only a little. Recentring resets the neutral point to wherever the head is right now.

## Gestures

| Movement | Result |
|---|---|
| Turn / tilt the head | Move the pointer |
| Close the eyes about half a second | Left click |
| Two deliberate blinks | Double click |
| Keep the eyes closed 1 to 2 seconds | Right click |
| Keep the eyes closed 2 seconds or more | Start dragging; a deliberate blink releases |
| Hold the pointer still (dwell mode on) | The action chosen in the sidebar: left, right, double, drag or scroll |
| Open the mouth for about 0.6 s | Start or stop scrolling |
| `Ctrl+Alt+P` | Pause or resume (for the helper) |

Details worth knowing:

- A blink shorter than 0.35 s is ignored as involuntary, so ordinary blinking never clicks.
- The left click is delayed by about half a second to see whether a second blink is coming; if it does, the click becomes a double click.
- While the eyes are closing, the pointer jumps back a fraction of a second and freezes, so a click does not drift away from its target.
- If the face is lost for more than a second during a drag or a scroll, the button is released rather than left held down.
- An optional single-eye wink can be used as the double-click gesture, for people who find two blinks hard.
- Every threshold above is adjustable in the settings: blink sensitivity, minimum blink time, right-click and drag hold times, double-click gap, dwell time and radius, mouth threshold, scroll speed.

## Voice

Two engines, chosen on the Voice page:

- **Offline (default):** Vosk. Download an Arabic or English model from <https://alphacephei.com/vosk/models>, unpack it into `%APPDATA%\FaceControl` as a folder named `vosk-ar` or `vosk-en`. Nothing leaves the machine.
- **Online:** the Google recogniser through the `SpeechRecognition` library. Audio is sent to Google, so it needs internet and gives up some privacy.

Speech output uses `pyttsx3`. Arabic speech needs an Arabic voice installed in Windows (Settings → Time & Language → Speech).

About thirty commands, in Arabic and English, for example: click, right click, double click, drag, drop, scroll up, scroll down, zoom, copy, paste, cut, undo, redo, select all, delete, enter, escape, switch windows, show desktop, open the browser, open Notepad, open the calculator, open the keyboard, close the keyboard, calibrate, recenter, pause, resume, start and stop tracking. Saying `اكتب ...` or `type ...` types the rest of the phrase.

Arabic is normalised before matching (diacritics and tatweel removed, alef and yaa and taa marbuta folded), and matching is on whole words, so a phrase inside a longer sentence does not fire. Commands that do something irreversible, like delete, cut, click, scroll, escape or stop, only fire when the whole utterance is the command. The full table is in `facecontrol/commands.py`.

## On-screen keyboard

Arabic, English and numbers/symbols layouts, a shortcuts page (`Ctrl+C`, `Ctrl+V`, `Alt+Tab`, arrows, `Tab`, `Esc`, `F5` and more), a page that launches the browser, Notepad, the calculator and File Explorer, and sixteen quick phrases such as "I need help", "I'm in pain", "call the doctor", "I need the bathroom", "I'm fine".

Keys can be pressed by **dwell** (about a second on a key) instead of by blinking, which is much less tiring for longer text. Word prediction draws on an 8,000-word Arabic list and an 8,000-word English list and on what the user actually types, learned locally into `words.json`.

## Shortcuts and settings

| Where | What |
|---|---|
| `Ctrl` + `Alt` + `P` | Pause or resume from any program. Windows only, registered when the app starts. |
| `--version`, `--self-test` | Print the version, or check the modules, the model and the data files. |
| Main window | Start and stop, pause, recentre, two-phase eye calibration, keyboard, voice, and the blink, dwell or both method. |
| Floating toolbar | The next dwell action, keyboard, recentre, pause. |
| On-screen keyboard | Arabic, English and number layouts, 16 phrases, 25 shortcut keys, 4 programs, word suggestions, speak instead of type. |
| Voice | 31 commands, with or without tracking. |

Every setting, with its default, its range and what it does, is in
[docs/SHORTCUTS-AND-SETTINGS.md](docs/SHORTCUTS-AND-SETTINGS.md), together with
the voice command table and the handful of settings that have no control in the
window.

## First run

A short setup wizard: choose the click method (blink, dwell, or both), check the camera, then calibrate. Calibration has two phases: look normally at the screen, then close the eyes until a tone sounds. Both phases set the neutral head position and the blink threshold for this person, in this chair, with this lighting.

### Before handing it to a real user

Try it with a companion holding the mouse:

- [ ] The pointer moves in the **same direction** as the head (if it is mirrored, turn on "invert direction").
- [ ] Normal blinking does not click, and a deliberate blink does.
- [ ] Dwell click, drag and scroll all work.
- [ ] The keyboard types Arabic into Notepad, and the keyboard window does not steal focus.
- [ ] `Ctrl+Alt+P` pauses and resumes.
- [ ] At 125% and 150% display scaling the ring is drawn exactly around the cursor.
- [ ] Voice input and speech output work.
- [ ] Thirty minutes of continuous use without fatigue or misfires (check `%APPDATA%\FaceControl\logs`).

## Install and run from source

Requirements: Windows 10 or 11, 64-bit; Python 3.11 or 3.12, 64-bit; a webcam.

```bat
git clone https://github.com/faresmongy/FaceControl.git
cd FaceControl
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

The first camera start downloads the face model into `%APPDATA%\FaceControl\face_landmarker.task`. You can also put `face_landmarker.task` in the project folder yourself.

Settings, the model, learned words and logs live in `%APPDATA%\FaceControl` (`settings.json`, `logs\facecontrol.log`). Set the `FACECONTROL_HOME` environment variable to keep them somewhere else.

The engine and the settings layer have no Windows dependency, and the test suite runs headless through Qt's offscreen platform. The shipped product targets Windows: the pause hotkey, Unicode text injection and autostart are Windows features.

## Build a Windows installer

`build.bat` runs the whole chain: creates the virtual environment, installs dependencies, downloads the model, runs the tests, builds with PyInstaller, runs the built program's `--self-test`, and then builds the installer with Inno Setup 6 if it is installed.

```bat
build.bat
```

Result: `dist\FaceControl` (the program folder) and, with Inno Setup installed, `Output\FaceControl-Setup.exe`. Without Inno Setup you still get `dist\FaceControl`.

## Tests

```bash
python -m pytest -q
```

54 tests, all of them headless. `tests/test_engine.py` drives the blink, dwell, drag and scroll state machines with synthetic signals and a fake output object; `tests/test_vision.py` checks the signal extraction from a MediaPipe result; `tests/test_ui.py` builds the real application with Qt's offscreen platform and exercises the wizard, keyboard and settings; `tests/test_text_and_config.py` covers settings validation and command matching. The test suite never touches a camera or the real mouse. Two of the tests run the real MediaPipe model on a still frame; they skip until `face_landmarker.task` has been downloaded, which the app does the first time the camera starts.

## Technical decisions

- **The signal pipeline is pure.** `facecontrol/engine.py` imports no Qt and never touches the camera; time is passed in rather than read from the clock. The blink, dwell, drag and scroll state machines are the part most likely to break, and this way they can be driven with synthetic signals and a fake output in tests instead of a face and a webcam.
- **The camera lives on its own thread and reaches the interface only through Qt signals.** A slow frame or a camera that stops answering cannot block the drawing or the 33 ms timer that moves the pointer.
- **One model, one frame in, landmarks out.** MediaPipe FaceLandmarker is used as shipped, with no training and no dataset, because the target is a normal laptop with no GPU.
- **Settings are validated on load and anything unreadable falls back to the default.** A hand-edited settings file should never stop the app from starting.
- **One log file, written by one configured handler, with excepthooks on the main thread and on worker threads.** A problem a user reports arrives as a log file, not as a stack trace in a console they never open.

## Problems hit and how they were fixed

- A camera reopen that raised killed the tracking thread and left the device open. The capture is now released before the retry, and a failed reopen is logged and retried instead of ending the thread.
- A camera held by another program was reported as a missing camera. The open path now tells the two apart.
- When frames stopped arriving, nothing said so. A stall notice now appears after about two seconds and the worker tries to reopen.
- The pause hotkey could fail to register and say nothing. The window now reports it.
- Logging was pinned at INFO, so the debug lines added to the dwell hub would never have been written. The level is now read from `FACECONTROL_LOG_LEVEL`.

## Troubleshooting

### The camera does not open

The app opens the camera with OpenCV's DirectShow backend on Windows, at the index in `camera_index`. If the device cannot be opened, tracking stops and the camera panel shows one of two messages. "لم يتم العثور على كاميرا متصلة" means the device could not be opened at all: check that the camera is plugged in, that its privacy shutter is open, and that Windows Settings, Privacy, Camera allows desktop apps. "الكاميرا موجودة لكن برنامجاً آخر يستخدمها" means the device answered a probe but DirectShow could not take it, so another program is holding it. In both cases `camera_index` has to point at the right camera, because a laptop with an external camera often lists the external one as index 1.

Before the camera is opened, the app loads the MediaPipe model and downloads it the first time. If that download fails, the message is different: "توقف التتبع بسبب خطأ:" followed by the network error. So a first run without internet looks like a tracking failure, not a camera failure.

### The camera is already in use by another program

Depending on the driver, this either gives the "الكاميرا موجودة لكن برنامجاً آخر يستخدمها" message straight away, or the app opens the device and is handed no frames. In the second case the camera panel goes dark and, after 2.5 seconds without a frame, shows "لا تصل صور من الكاميرا. قد تكون مستخدمة في برنامج آخر، وسأحاول فتحها مرة أخرى." The camera thread also releases the device after 40 empty frames (about two seconds), waits a second and opens it again, so tracking recovers by itself once the other program lets go. Closing the other program, or setting it to release the camera when it is in the background, is the fix.

### No face detected

The status pill shows "لا يوجد وجه" and the pointer stops moving, because MediaPipe has not found a face at its detection confidence of 0.5. Put the light in front of you rather than behind, sit about an arm's length from the camera, keep the whole face in the frame, and take off anything that shades the eyes. If a drag or a scroll was running when the face went away, the app releases it after a second, so a lost face never leaves a mouse button held down.

### The pointer jitters

The pointer goes through a One Euro filter, and "تنعيم الاهتزاز" sets its cutoff: higher is steadier and a little slower to follow. Raise it a step, and lower "سرعة المؤشر" if the pointer overshoots. A camera that is not rigid, on a laptop lid that flexes or a stand that shakes, shows up directly in the pointer, and so does a moving chair. If the jitter only appears when you try to click, turn on "تسريع ذكي" for finer control near the middle of the screen. While the eyes are closing the pointer freezes and steps back to where it was 120 ms earlier, so a blink does not drag the cursor off the target.

### Blinks click when they should not

A closure shorter than "أقل مدة إغماض للنقرة" (0.35 s by default) is ignored on purpose, so ordinary blinking does nothing. If clicks still fire on their own, run "معايرة العين": it measures how closed your eyes read when they are open and when they are shut, and puts the threshold between the two. If it keeps happening, raise "عتبة الإغماض" a little or raise "أقل مدة إغماض للنقرة". Glasses, a bright window behind you and a low frame rate all move the measured score, which is why calibrating again after a change of light or after putting glasses on is worth the ten seconds. Dwell clicking has its own version of this: if the pointer comes to rest on something, the dwell fires, and "هامش الارتعاش" and "مدة التثبيت" are the two values to change.

### The machine has no camera

Tracking cannot start, and "ابدأ التحكم" ends with the camera message above. What still works without a camera: the on-screen keyboard opens from the window and can be used with a mouse, and voice commands work on their own if you start the microphone, because recognition does not touch the camera. Dwell clicking does not work, because the dwell timer only runs while tracking is on.

## Known limits

**No performance numbers are published here.** Frame rate and end-to-end latency depend on the camera, the processor and the display, and they have not been measured on real hardware yet, so this README does not quote any. The camera panel shows a live frame counter while tracking runs; that is the only performance figure the app reports, and it is measured on the machine it runs on, not in this repository.


- **Primary monitor only.** There is no multi-monitor support; the pointer is mapped to the main screen.
- **Elevated windows.** Windows will not let a normal program move the cursor inside a window that runs as administrator. Face Control has to run elevated itself to reach those.
- **Unsigned executable.** The built `.exe` and installer are not code-signed, so Windows SmartScreen will warn. For wide distribution, buy a code-signing certificate.
- **Not a medical device.** It is not certified or approved as a medical device, and it must not be the only way to call for help in an emergency.
- **Per-person setup.** Blink detection depends on lighting, glasses and the camera angle. Calibrate for each user, and re-check after moving the camera or changing display scaling.

- **One camera at a time.** The window offers cameras 1 to 4 by index, and a change takes effect the next time tracking starts.
- **The model is downloaded once.** The MediaPipe model is fetched the first time the camera starts, which needs internet that once. The vision side is offline after that.
- **Offline voice needs a model folder.** Vosk recognition looks for `vosk-ar` or `vosk-en` in the data folder; without it, offline recognition does not start. The online engine sends the audio to Google.
- **Sound cues are Windows only.** The beeps use `winsound`, so elsewhere the app runs silently.
- **Settings are global.** One settings file per user on the machine, with no per-person profiles, so a shared computer needs the settings changed back by hand.

## Project layout

```
run.py                  entry point
facecontrol/
  app.py                wires engine, camera, voice and UI; pause hotkey; command dispatch
  engine.py             control logic: pointer, blinks, dwell, scroll, calibration (no camera, no Qt)
  vision.py             camera thread and MediaPipe face signals
  commands.py           voice command table and Arabic-aware matching
  voice.py              Vosk / Google recognition and text to speech
  words.py              word prediction and local learning
  output.py             mouse, keyboard and text injection; app launching; autostart
  config.py             settings, paths, logging
  ui/                   main window, setup wizard, on-screen keyboard, overlay ring and toolbar
data/                   Arabic and English word lists
assets/                 icon and IBM Plex Sans Arabic fonts
tests/                  pytest suite
installer.iss           Inno Setup script
FaceControl.spec        PyInstaller spec
build.bat               one-command build
```

## Licences

- **PySide6 / Qt**: LGPL v3.
- **MediaPipe**: Apache 2.0. The `face_landmarker.task` model is downloaded from Google's MediaPipe model storage.
- **IBM Plex Sans Arabic** fonts: SIL Open Font License, copy in `assets/fonts/OFL.txt`.
- **Word lists** in `data/` were generated from [wordfreq](https://github.com/rspeer/wordfreq) with `tools/make_wordlists.py`; the underlying data is CC BY-SA 4.0, and the generated lists carry the same licence.

No affiliation with Google, MediaPipe or the Qt Company. The Arabic documentation is in [README_ar.md](README_ar.md).

## Licence

The code in this repository is released under the MIT licence; see [LICENSE](LICENSE). The third-party components listed above keep their own licences.

## Contact

Fares Mongy · [fmongy9@gmail.com](mailto:fmongy9@gmail.com) · [LinkedIn](https://www.linkedin.com/in/fares-mongy-1ba705391)

If you are trying Face Control for yourself or for someone you care for, open an issue with the camera you have, the version of Windows, and what the person needs to do with the computer.
