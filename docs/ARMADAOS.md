# 原生 ArmadaOS-Freedom 适配

`main` 是原生系统版本，`ds` 是 Droidspaces 容器版本；两者版本号均为 v0.0.1。原生契约对照本机 `armadaos-freedom` 的 `cce3119c` 源码，不意味着该系统版本已经部署验证。

## 路径与权限

| 内容 | 原生路径与约定 |
| --- | --- |
| Steam | `/var/home/armada/.local/share/Steam`，兼容同一家目录的 `.steam/root`、`.steam/steam` 链接 |
| Decky 插件 | `/var/home/armada/homebrew/plugins/armada-compat`，由 Decky ZIP 安装流程管理 |
| 镜像预置 | `/usr/share/decky-plugins/armada-compat`，由既有 `armada-decky-sync` 首次种入用户目录 |
| 新 Proton 工具 | `/var/lib/armada-compat-tools`，root 属主、0755；不会写入只读 `/usr` |
| Steam 工具注册 | 以 Steam 根目录属主运行隔离 Python worker，在其 `compatibilitytools.d` 创建链接 |
| 预装工具 | 只读扫描 `/usr/share/steam/compatibilitytools.d`，并与用户注册项按真实路径去重 |
| 状态、安装台账、导出 | `/var/lib/armada-compat`，0700；导出 ZIP 0600 |
| 游戏设置 | 默认 `/usr/share/armada/game-tweaks.json`，覆盖 `/etc/armada/game-tweaks.json` |
| 启动包装器与预设 | `/usr/libexec/armada/armada-game-launch`；`/usr/share/armada/fex-profiles.json` |

root 后端只在可信系统目录管理下载、工具和台账；用户家目录的注册链接由 `/usr/bin/python3 -I` 降权进程创建。拒绝覆盖现有文件、其他链接或链接形式的注册目录。注册失败时回滚本次工具目录和台账；不运行下载的 Proton。系统 Python 3.11+ 必须可用，不能把 Decky 冻结加载器自身当作 Python CLI。

## 安装与镜像集成

运行中的系统使用 Decky 安装构建 ZIP；首次 Steam 初始化必须由 `armada` 用户完成。新工具注册后可能仍需用户手动重启 Steam 扫描。插件不会重启 Steam 或桌面。

镜像构建阶段可在可写根文件系统中执行 `scripts/install.py`，将已构建内容预置到 `/usr/share/decky-plugins`。若发行版选择内置本插件，还需要在发行版的来源目录、前端构建阶段与插件清单中正式登记，并由其构建流水线验证。本次仅整理插件仓库 `main`，未修改 `armadaos-freedom`、其来源清单或镜像构建流程。

依据：`system_files/usr/libexec/armada/launch-steam`、Freedom Control 的 `py_modules/armada_control/steam.py`、`system_files/usr/lib/decky-loader/armada-decky-sync`、`build_files/45-install-decky-plugins.sh`。

## 验证边界

软件门禁覆盖原生目录发现、真实子进程注册/冲突拒绝、安装与台账回滚、系统工具只读发现。维护机另执行真实 root→Steam 属主的注册探针。它们都是隔离目录测试，尚不能证明原生系统 SELinux、Steam 重扫、Decky 加载、PAGEOUT、游戏运行或性能已通过。完整状态见 [SUPPORT.md](SUPPORT.md)。

## 与容器转换脚本的区别

已对照 Droidspaces-rootfs-KDE-builder 的 `scripts/armada/port-fex-to-box64.py`。该脚本会增加 `box64-profiles.json`、`box64Profile` / `box64Config`、`BOX64_RCFILE`，并在 Freedom Control 中保留 FEX/Box64 旧别名、双预设及 Code Cache WIP 项，还修改 FEX 预设默认值。它不属于原生 ArmadaOS 契约。

原生 `main` 仅管理 `fexProfile`，游戏页只显示 FEX，不提供容器 Box64 或 WIP 缓存开关，不要求 `ARMADA_X86_TOOL`。原生包装器负责生成 `FEX_APP_CONFIG`，配置值始终取系统的 `fex-profiles.json`；插件不复制容器脚本的预设值，也不改写全局 FEX/Thunk/缓存默认值。外部已有 Box64 字段视作未知配置保留，不将其重命名成 FEX 或静默删除。
