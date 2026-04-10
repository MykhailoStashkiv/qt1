# -*- mode: python ; coding: utf-8 -*-
# TradingTerminal PyInstaller spec file
# To build: pyinstaller trading_app.spec

from PyInstaller.utils.hooks import collect_all

block_cipher = None

# Collect all files (including data files) for packages that embed non-Python resources
_datas, _binaries, _hiddenimports = [], [], []
for pkg in ('frozendict', 'openai', 'pyqtgraph', 'yfinance', 'pandas'):
    d, b, h = collect_all(pkg)
    _datas     += d
    _binaries  += b
    _hiddenimports += h

a = Analysis(
    ['stock_filter.py'],
    pathex=['.'],
    binaries=_binaries,
    datas=_datas + [
        ('openai_api_key.txt', '.'),
        ('config.py', '.'),
        ('glb.py', '.'),
    ],
    hiddenimports=_hiddenimports + [
        'PyQt5',
        'PyQt5.QtWidgets',
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.sip',
        'pyqtgraph',
        'pyqtgraph.graphicsItems',
        'pyqtgraph.graphicsItems.PlotCurveItem',
        'pyqtgraph.graphicsItems.ArrowItem',
        'pyqtgraph.graphicsItems.InfiniteLine',
        'pyqtgraph.graphicsItems.TextItem',
        'yfinance',
        'pandas',
        'pandas.core',
        'numpy',
        'openai',
        'requests',
        'urllib3',
        'certifi',
        'charset_normalizer',
        'lxml',
        'lxml.html',
        'html5lib',
        'bs4',
        'multitasking',
        'appdirs',
        'platformdirs',
        'frozendict',
        'json',
        'csv',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'scipy',
        'IPython',
        'jupyter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='TradingTerminal',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,          # no console window
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,              # add path to .ico file here if you have one
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='TradingTerminal',
)
