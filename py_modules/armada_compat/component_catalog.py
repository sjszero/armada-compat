"""Reviewed DroidDeck payloads, pinned to GitHub release asset SHA-256 (2026-11-30).

The remote components.json is a reference, never an executable installation plan.
Source: https://api.github.com/repos/Droid-Deck/DroidDeck-Components/releases/tags/system-libraries-v1
"""
BASE_URL = 'https://github.com/Droid-Deck/DroidDeck-Components/releases/download/system-libraries-v1/'
ASSETS = {
    'vc2010': ('vcredist2010_dll__libs.tar.xz', 838056, '3fe0b5ca1026de4f0ba4ff1e59a382541f8f4fdec2d75290a0d2a85ca5e08ba0'),
    'vc2012': ('vcredist2012_dll__libs.tar.xz', 907224, '60d4a7836b78a25d5a8346a6b4df7c0795fc14a46263467c304b45287016f79e'),
    'vc2013': ('vcredist2013_dll__libs.tar.xz', 978360, '6ad7d326689c5bfbe52fb268dcb3efe8cd19f1718cafa4d14f461304f9201137'),
    'vc2022': ('vcredist2022_full__libs.tar.xz', 5686372, '5e77f5dbe0896c7b8e5b19cccfb7a624cd8ba22ff8f6188d18f1c76916e39983'),
    'directx': ('d3dx9.tar.xz', 19651992, 'f721f99d535d8e09dd8675b741c6c431fcee50c498a69f4db79953c2195ea9ab'),
    'xinput': ('xinput__libs.tar.xz', 120360, 'ab610934d88f304596a706fd411df264742d2a4264c261c8e84e0ced9542aed3'),
    'cjkfonts': ('cjkfonts.zip', 95184312, '6f59118a9adda5a7fe4e9e6bb538309f7e1d3c5411f9a9d32af32a79501b7e4f'),
}
VC14 = tuple('concrt140 msvcp140 msvcp140_1 msvcp140_2 msvcp140_atomic_wait msvcp140_codecvt_ids vcamp140 vccorlib140 vcomp140 vcruntime140 mfc140 mfc140u mfcm140 mfcm140u'.split())
COMPONENTS = {
    'vcrun2022': {'name': 'VC++ 2015–2022 · CRT + MFC', 'description': '补充 VC14 运行库 DLL，含 MFC。UCRT 继续使用 Proton 自带版本；不运行安装器，不伪造 MSI 登记。', 'asset': 'vc2022', 'dlls': VC14, 'extra64': ('vcruntime140_1',)},
    'vcrun2013': {'name': 'VC++ 2013 · 核心 CRT', 'description': '补充 msvcp120 / msvcr120；此精简包不含 ATL、MFC 或 vcomp。', 'asset': 'vc2013', 'dlls': ('msvcp120', 'msvcr120')},
    'vcrun2012': {'name': 'VC++ 2012 · 核心 CRT', 'description': '补充 msvcp110 / msvcr110，供较早期 Windows 游戏按需使用。', 'asset': 'vc2012', 'dlls': ('msvcp110', 'msvcr110')},
    'vcrun2010': {'name': 'VC++ 2010 · 核心 CRT', 'description': '补充 msvcp100 / msvcr100，保留其他版本的运行库。', 'asset': 'vc2010', 'dlls': ('msvcp100', 'msvcr100')},
    'd3dx9': {'name': 'DirectX 9 · D3DX 辅助库', 'description': '补充 d3dx9_24–43；不替换 d3d9、DXVK 或 VKD3D。与下方编译器共用下载缓存。', 'asset': 'directx', 'dlls': tuple('d3dx9_'+str(n) for n in range(24, 44))},
    'd3dcompiler_43': {'name': 'D3DCompiler 43', 'description': '旧游戏着色器编译辅助库。只替换所选前缀中的同名 DLL。', 'asset': 'directx', 'dlls': ('d3dcompiler_43',)},
    'd3dcompiler_47': {'name': 'D3DCompiler 47', 'description': '部分游戏需要的原生着色器编译器；仅在确有需要时安装。', 'asset': 'directx', 'dlls': ('d3dcompiler_47',)},
    'xinput': {'name': '旧版 XInput', 'description': '补充 XInput 1.1 / 1.2 / 1.3 / 9.1.0；可能影响手柄映射，优先使用 Steam Input，遇到缺库再装。', 'asset': 'xinput', 'dlls': ('xinput1_1', 'xinput1_2', 'xinput1_3', 'xinput9_1_0')},
    'cjkfonts': {'name': '思源黑体 · 中日韩字体', 'description': '可选的大体积字体包，下载约 91 MiB。不强制替换已有字体或修改全局字体映射。', 'asset': 'cjkfonts', 'dlls': (), 'font': 'SourceHanSans.ttc'},
}
FONT_NAMES = tuple('Source Han Sans'+suffix for suffix in (' SC', ' TC', '', ' K'))

def public_catalog():
    return [dict(id=key, name=spec['name'], description=spec['description'],
                 bytes=ASSETS[spec['asset']][1], sha256=ASSETS[spec['asset']][2],
                 source='DroidDeck Components · 固定 SHA-256', revision=1)
            for key, spec in COMPONENTS.items()]
