# -*- mode: python ; coding: utf-8 -*-
"""单文件打包：小旺数码-电脑端.exe
- pymobiledevice3 的整个包 + 数据文件都要收进去（它按命令行子模块动态加载）
- qrcode 的 SVG 工厂要显式声明，否则运行时才报 ImportError
"""
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all("pymobiledevice3")
hiddenimports += [
    "qrcode",
    "qrcode.image.svg",
    "qrcode.image.base",
    "qrcode.constants",
    "qrcode.util",
]

a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "PIL.ImageQt"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="小旺数码-电脑端",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
