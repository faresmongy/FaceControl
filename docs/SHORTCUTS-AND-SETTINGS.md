# Shortcuts and settings

Everything Face Control responds to, and every setting it stores. The names in
`code` are the keys in `settings.json` and in `facecontrol/config.py`; the
Arabic labels are what the window shows.

The settings file lives in `%APPDATA%\FaceControl\settings.json` on Windows
(`~/.config/facecontrol/settings.json` elsewhere, or under `FACECONTROL_HOME`
when that variable is set). Changes in the window are saved about a second
after you make them.

## Keyboard and system shortcuts

| Shortcut | Where | What it does |
|---|---|---|
| `Ctrl` + `Alt` + `P` | Anywhere in Windows | Pauses or resumes clicking and pointer movement. Registered globally when the app starts, and only on Windows. |
| `--version` | Command line | Prints the version and exits. |
| `--self-test` | Command line | Checks the Python modules, the MediaPipe model, the word lists and the font folder, then exits with 0 or 1. Used on a built copy. |

The global hotkey is registered once at startup. If another program already
owns `Ctrl` + `Alt` + `P`, Windows refuses the registration and the app keeps
running without it: there is no warning in the window, so if the hotkey does
nothing, that is the reason. Pause and resume from the window or the toolbar
still work.

Starting the app twice does not open a second copy: a lock file in the data
folder makes the second launch show "البرنامج يعمل بالفعل" and exit.

## Main window

| Control | What it does |
|---|---|
| ابدأ التحكم | Starts the camera thread and tracking. |
| إيقاف التحكم | Stops tracking. The button asks for a second press within four seconds, because stopping takes the pointer away from a user who cannot click to undo it. |
| إيقاف مؤقت / استئناف | Pauses clicking, dwell and scrolling. Pointer movement keeps working, so the user can reach the resume button. |
| توسيط المؤشر | Sets the current head position as the centre of the screen mapping. |
| معايرة العين | Two-phase calibration: three seconds looking forward with the eyes open, then three seconds with the eyes closed. It sets `blink_thresh` from the two measured levels. |
| الكيبورد | Opens or closes the on-screen keyboard. |
| تشغيل الصوت / إيقاف الصوت | Starts or stops voice recognition. |
| بالرمش / بالتحديق / الاثنان | Sets `blink_click` and `dwell_click` together. |

## Floating toolbar

Shown while tracking when `show_toolbar` is on, and always while paused.

| Button | What it does |
|---|---|
| نقرة / يمين / مزدوج / سحب / تمرير | Chooses what the next dwell click does. The choice applies to one click and then returns to نقرة. These buttons only appear when dwell clicking is on. |
| كيبورد | Opens or closes the keyboard. |
| توسيط | Recentres the pointer. |
| إيقاف مؤقت / استئناف | Pauses or resumes. |

Every button in the toolbar and the keyboard is a dwell button: hold the
pointer on it for the dwell time and it fires. The progress ring around the
pointer shows how far along the dwell is.

## On-screen keyboard

| Control | What it does |
|---|---|
| عربي / English / 123 | Letter and number layouts. Shift (⇧) applies to letters only. |
| عبارات | Sixteen ready phrases. Picking one puts it in the line and speaks it out loud. |
| اختصارات | Twenty-five shortcut keys, sent as real keystrokes: copy, paste, cut, undo, redo, select all, save, find, new tab, close tab, switch window, show desktop, zoom in, zoom out, refresh, full screen, the four arrows, home, end, Tab, Esc, Delete. |
| برامج | Opens the browser, Notepad, Calculator or File Explorer. The list is fixed in the code. |
| إرسال | Types the line into the program that has focus, and learns the words if `learn_words` is on. |
| انطق | Speaks the line instead of typing it. |
| مسح | Clears the line. |
| مباشر | `type_direct`: every key goes straight to the focused program as you press it, instead of collecting a line first. |
| ▲ / ▼ | Moves the keyboard to the top or bottom of the screen. |
| ✕ | Closes the keyboard. |

Six suggestion buttons sit above the keys. They come from the predictor, which
learns from what you type and keeps that on this machine only. "مسح الكلمات
المتعلمَّه" on the الكيبورد page forgets everything it learned.

## Voice commands

Recognition is optional and works with or without tracking. A phrase has to be
said as the whole command for the commands marked exact; the others also match
inside a short sentence (at most one word longer than the phrase).

| Command | Phrases | Exact only |
|---|---|:-:|
| نقرة | كليك، انقر، اضغط، click | ✔ |
| نقرة يمين | كليك يمين، يمين، right click | ✔ |
| نقر مزدوج | نقر مزدوج، دبل، دبل كليك، double click | ✔ |
| بدء السحب | اسحب، سحب، drag | |
| إفلات | إفلات، افلت، سيب، drop | |
| تمرير لأعلى | لأعلى، فوق، scroll up | ✔ |
| تمرير لأسفل | لأسفل، تحت، scroll down | ✔ |
| تكبير | تكبير، كبر، zoom in | |
| تصغير | تصغير، صغر، zoom out | |
| نسخ | نسخ، انسخ، copy | |
| لصق | لصق، الصق، paste | |
| قص | قص، cut | ✔ |
| تراجع | تراجع، undo | |
| إعادة | إعادة، redo | |
| تحديد الكل | تحديد الكل، select all | |
| حذف | حذف، امسح، delete | ✔ |
| إدخال | إدخال، إنتر، enter | |
| هروب | هروب، escape | ✔ |
| تبديل النوافذ | تبديل، switch window | |
| سطح المكتب | سطح المكتب، show desktop | |
| فتح المتصفح | افتح جوجل، افتح المتصفح، open google | |
| فتح المفكرة | افتح المفكرة، مفكرة، open notepad | |
| فتح الحاسبة | افتح الحاسبة، حاسبة، calculator | |
| لوحة المفاتيح | كيبورد، لوحة المفاتيح، افتح الكيبورد، keyboard | |
| إغلاق الكيبورد | اقفل الكيبورد، أغلق الكيبورد، close keyboard | |
| معايرة | معايرة، calibrate | |
| توسيط المؤشر | توسيط، وسط، center | ✔ |
| إيقاف مؤقت | توقف مؤقت، استراحة، pause | |
| استئناف | استئناف، كمل، resume | |
| بدء التحكم | ابدأ التحكم، start tracking | |
| إيقاف التتبع | إيقاف التتبع، stop tracking | ✔ |
| كتابة بالصوت | اكتب ... / type ... | |

While paused, only استئناف، بدء التحكم، إيقاف التتبع and معايرة are accepted.

## Settings

### Pointer

| Key | Default | Range | What it does |
|---|---|---|---|
| `pointer_source` | `rotation` | rotation, nose | What moves the pointer: head rotation in degrees, or the position of the nose in the frame. |
| `sensitivity` | 1.0 | 0.4 to 2.5 | How far the pointer travels for the same head movement. |
| `vertical_boost` | 1.25 | 0.6 to 2.0 | Extra gain on vertical movement, because screens are wider than they are tall. |
| `smoothing` | 5 | 1 to 10 | Sets the One Euro filter cutoff (3.0 divided by this). Higher is steadier and slightly slower. |
| `acceleration` | on | on, off | More precision near the centre, more speed towards the edges. |
| `invert_x` | off | on, off | Reverses horizontal movement. |
| `invert_y` | off | on, off | Reverses vertical movement. |

### Blink clicking

| Key | Default | Range | What it does |
|---|---|---|---|
| `blink_click` | on | on, off | Turns blink clicking on. |
| `blink_thresh` | 0.45 | 0.2 to 0.85 | How closed the eyes must read before the app counts them as closed. Calibration sets this from your own eyes. |
| `blink_min_s` | 0.35 | 0.2 to 0.8 | Shortest closure that counts as a click. Anything shorter is treated as an involuntary blink. |
| `right_click_s` | 1.0 | 0.7 to 2.0 | Closure length that becomes a right click. |
| `drag_hold_s` | 2.0 | 1.5 to 4.0 | Closure length that starts a drag. |
| `double_click_gap` | 0.55 | 0.35 to 1.2 | How long a single click waits to see whether a second blink makes it a double click. |
| `blink_drag` | on | on, off | Allows the long closure to start a drag. |
| `wink_double` | off | on, off | One eye closed for `wink_hold_s` while the pointer is still counts as a double click. |
| `wink_hold_s` | 0.45 | 0.25 to 1.0 | How long the wink must be held. No control in the window; edit `settings.json` or change the default in `config.py`. |

### Dwell clicking

| Key | Default | Range | What it does |
|---|---|---|---|
| `dwell_click` | off | on, off | Turns stare-to-click on. |
| `dwell_time` | 1.2 | 0.5 to 3.0 | How long the pointer must stay inside the radius. The same value is the dwell time for on-screen buttons. |
| `dwell_radius` | 32 | 12 to 80 | How far the pointer may drift, in pixels, and still count as staying in place. |

### Scrolling

| Key | Default | Range | What it does |
|---|---|---|---|
| `mouth_scroll` | on | on, off | Opening the mouth starts and stops scrolling. |
| `mouth_thresh` | 0.40 | 0.15 to 0.8 | How far the mouth must open to count. |
| `mouth_hold_s` | 0.6 | 0.3 to 1.5 | How long it must stay open. |
| `scroll_speed` | 10 | 3 to 30 | Wheel notches per second at full deflection. |

### Keyboard

| Key | Default | Range | What it does |
|---|---|---|---|
| `key_dwell` | on | on, off | Dwell on individual keys. While it is on, the general dwell click is suppressed over the keyboard window so the two do not both fire. |
| `key_dwell_time` | 1.0 | 0.4 to 2.5 | Dwell time for a key. |
| `word_prediction` | on | on, off | Shows the six suggestion buttons. |
| `learn_words` | on | on, off | Learns from what you type, on this machine only. |
| `type_direct` | off | on, off | Types every key straight into the focused program instead of collecting a line. |

### Voice and sound

| Key | Default | Range | What it does |
|---|---|---|---|
| `voice_engine` | `offline` | offline, online | Offline uses Vosk on this machine. Online sends audio to Google. |
| `voice_language` | `ar-EG` | ar-EG, ar-SA, en-US | Recognition language, and which Vosk model folder is used (`vosk-ar`, `vosk-en`). |
| `voice_on_start` | off | on, off | Starts the microphone together with tracking. |
| `tts_enabled` | on | on, off | Spoken feedback from the app. |
| `tts_speed` | 170 | 90 to 260 | Speaking rate. |
| `sounds` | on | on, off | Short beeps for clicks, calibration and errors. Windows only. |

### General

| Key | Default | Range | What it does |
|---|---|---|---|
| `theme` | `dark` | dark, light | Colour scheme. Switching rebuilds the windows so the icons are redrawn. |
| `camera_index` | 0 | 0 to 5 in the config, 0 to 3 in the window | Which camera OpenCV opens. Takes effect the next time tracking starts. |
| `start_tracking_on_launch` | off | on, off | Starts tracking as soon as the window opens. |
| `show_toolbar` | on | on, off | Shows the floating toolbar while tracking. |
| `onboarded` | off | on, off | Set to true after the setup wizard has been seen. Not shown in the window. |

There is also one setting that is not in `settings.json`: "تشغيل البرنامج مع
ويندوز" writes a value under the current user's `Run` key in the registry. It
is Windows only and the switch is disabled elsewhere.

## Things that are not wired up

- `wink_hold_s` has no control in the window. The wink option itself
  (`wink_double`) is there, so the timing can only be changed by editing
  `settings.json`.
- The camera list in the window offers cameras 1 to 4 (`camera_index` 0 to 3),
  although the config accepts 0 to 5. A fifth or sixth camera can only be
  chosen by editing the settings file.
- The global hotkey has no visible state. If Windows refuses the registration
  because another program owns the combination, the app does not say so.
- "فتح المتصفح" opens `https://www.google.com` through `os.startfile`, so it
  opens in whatever the system default browser is; it does not look for Chrome
  specifically even though the internal table has a `chrome` entry.
