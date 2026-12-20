# -*- mode: python ; coding: utf-8 -*-
# البناء:  pyinstaller --noconfirm FaceControl.spec   (أو ببساطة build.bat)
import os
import sys

from PyInstaller.utils.hooks import collect_all, collect_data_files

if not os.path.exists('face_landmarker.task'):
    raise SystemExit('face_landmarker.task is missing - run build.bat or see README')

datas = [('face_landmarker.task', '.'), ('data', 'data'), ('assets', 'assets')]
binaries, hidden = [], []
for package in ('mediapipe', 'vosk'):
    try:
        d, b, h = collect_all(package)
        datas, binaries, hidden = datas + d, binaries + b, hidden + h
    except Exception as e:
        print('warning: could not collect', package, e)
datas += collect_data_files('speech_recognition', excludes=['pocketsphinx-data/**'])
if sys.platform == 'win32':
    hidden += ['pyttsx3.drivers', 'pyttsx3.drivers.sapi5', 'comtypes.stream']
hidden += ['pyaudio', 'speech_recognition', 'pyperclip', 'platformdirs']

a = Analysis(['run.py'], pathex=[], binaries=binaries, datas=datas, hiddenimports=hidden,
             excludes=['tkinter', 'mouseinfo', 'PySide6.QtWebEngineCore', 'PySide6.QtQuick', 'PySide6.Qt3DCore',
                       'scipy', 'pandas', 'skimage', 'pytest', 'IPython'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='FaceControl', console=False,
          upx=False, icon='assets/icon.ico')
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='FaceControl')
