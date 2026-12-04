# 更新记录

## v0.0.2 — 2026-12-04

- 同步两个正式版本：`main` 面向原生 ArmadaOS-Freedom，`ds` 面向 Droidspaces 容器。版本号、后端 bootstrap、诊断导出和发布清单统一为 `0.0.2`，发布状态为 `release`。
- 单游戏兼容设置与 Proton 选择交由 Armada Control，DroidDeck / GE-Proton 安装更新交由 Armada Store。Compat 保留 CachyOS、Proton ARMv8.0 补充来源，以及工具检查、9 类可撤销组件、诊断、日志导出和内存页。
- 按 `toolmanifest.vdf` 检查实际启动器，支持 Proton、FEX、Lepton 和 box64；不再把合法的非 Proton 工具误报为缺少 `proton`。检查不会执行启动命令，拒绝无效或穿越路径。
- 保留 v0.0.1 游戏设置备份恢复、已有工具与台账；升级不自动改写游戏配置或 Steam 启动参数。
- 提供带版本及平台标识的确定性 ZIP、逐文件 SHA-256 清单与 `SHA256SUMS`；校验版本一致性、目标平台、源文件新旧和包内容。

| 分支 | 目标 | 正式包 |
| --- | --- | --- |
| `main` | 原生 ArmadaOS-Freedom | `armada-compat-v0.0.2.zip` |
| `ds` | Droidspaces / ArmadaOS 容器 | `armada-compat-ds-v0.0.2.zip` |

正式版本号不扩大硬件或游戏支持范围。`main` 尚无原生系统部署证据；容器已有插件 RPC/UI 与游戏启动、预载、主菜单驻留记录，不能代替两个分支的完整游玩、实体输入、冷启动、长期性能或其他设备验证。详见 [支持矩阵](docs/SUPPORT.md) 与 [验证记录](validation/STATUS.md)。

## v0.0.1

保留原生与容器分支的既有版本历史；旧开发包、设备原始日志及内部试装记录不进入正式 ZIP。