# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('configs', 'configs'), ('data', 'data'), ('image', 'image'), ('test', 'test'), ('testData', 'testData')],
    hiddenimports=['keyboard', 'pyautogui', 'psutil', 'ctypes', 'win32api', 'win32gui', 'win32process'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'numpy', 'scipy', 'pandas', 'PIL.ImageQt', 'PIL.ImageTk', 'tkinter.test', 'unittest', 'test', 'distutils', 'setuptools', 'pkg_resources', 'email', 'html', 'http', 'urllib3', 'requests', 'certifi', 'charset_normalizer', 'idna', 'multiprocessing.pool', 'multiprocessing.managers', 'multiprocessing.synchronize', 'multiprocessing.heap', 'multiprocessing.queues', 'multiprocessing.sharedctypes'],
    noarchive=False,
    optimize=2,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [('O', None, 'OPTION'), ('O', None, 'OPTION')],
    name='流放之路工具',
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['game.ico'],
)
