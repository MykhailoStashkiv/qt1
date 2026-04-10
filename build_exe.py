"""
Build script for TradingTerminal.exe
Run:  python build_exe.py

Output: dist/TradingTerminal/TradingTerminal.exe
"""
import os
import PyInstaller.__main__

ROOT = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(ROOT, "openai_api_key.txt")

# Create a placeholder key file if it doesn't exist
if not os.path.exists(KEY_FILE):
    with open(KEY_FILE, "w") as f:
        f.write("")

PyInstaller.__main__.run([
    os.path.join(ROOT, "stock_filter.py"),
    "--name=TradingTerminal",
    "--noconfirm",
    "--windowed",           # no console window on Windows
    "--distpath=dist",
    "--workpath=build",
    "--specpath=.",
    f"--add-data={KEY_FILE};.",
    # Source files
    f"--add-data={os.path.join(ROOT, 'config.py')};.",
    f"--add-data={os.path.join(ROOT, 'glb.py')};.",
    # Hidden imports
    "--hidden-import=PyQt5",
    "--hidden-import=PyQt5.QtWidgets",
    "--hidden-import=PyQt5.QtCore",
    "--hidden-import=PyQt5.QtGui",
    "--hidden-import=PyQt5.sip",
    "--hidden-import=pyqtgraph",
    "--hidden-import=pyqtgraph.graphicsItems",
    "--hidden-import=yfinance",
    "--hidden-import=pandas",
    "--hidden-import=numpy",
    "--hidden-import=openai",
    "--hidden-import=requests",
    "--hidden-import=urllib3",
    "--hidden-import=certifi",
    "--hidden-import=charset_normalizer",
    "--hidden-import=lxml",
    "--hidden-import=lxml.html",
    "--hidden-import=html5lib",
    "--hidden-import=bs4",
    "--hidden-import=multitasking",
    "--hidden-import=appdirs",
    "--hidden-import=platformdirs",
    "--hidden-import=frozendict",
    "--collect-all=frozendict",
    "--collect-all=openai",
    "--collect-all=pyqtgraph",
    "--collect-all=yfinance",
    "--collect-all=pandas",
])

print("\n=== Build complete ===")
print("Executable: dist/TradingTerminal/TradingTerminal.exe")
