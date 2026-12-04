# 支持矩阵与验证边界

状态：v0.0.2 正式版本。版本日期：2026-12-04；下表历史测试日期为 2026-12-01。单台设备通过不代表其他内核、发行版、Steam 更新或游戏组合已受支持。

## 本轮功能收敛

对照 `armada-os/armada` 提交 `2e415a6`，重复功能的分工与旧版恢复策略见 [UPSTREAM.md](UPSTREAM.md)。本轮软件检查和容器只读探针单独记录在 `validation/STATUS.md`；下方既有真机记录不能代替收敛后 UI、原生部署或游戏回归。

## 本轮目标基线

| 层 | 实测配置 | 结论 |
| --- | --- | --- |
| 设备 | Qualcomm Technologies, Inc. Pineapple MTP | 本轮唯一真实设备 |
| 系统 | ArmadaOS-Freedom 20261123.455c0f8，Fedora 44 系 | 实测插件部署与 RPC |
| 内核 | 6.1.25-sjszero，aarch64 | pidfd/PAGEOUT 可用；独立无权进程实际得到 EPERM |
| Steam | steam_client_steamdeck_stable_linuxarm64，包 manifest version 1792618285 | 实际 steam/steamwebhelper 为 ARM64；真实 QuickAccess 与原生设置回归 |
| Decky | v3.3.1-pre1；插件 API v1 | 后端及前端重载、四页操作通过 |
| 设置接口 | GetClientSetting 返回 `[boolean, setter]` | 本机启用/恢复/回读通过；对象形状适配仅单测 |
| 内存层级 | cgroup v2，插件子组无完整 memory 指标 | 展示局限，不把插件 cgroup 当全系统 |

## 功能与回归

| 功能 | 本轮及已有证据 | 尚未验证 |
| --- | --- | --- |
| root 状态、配置与锁 | ARM64 多进程竞争、原子替换失败、链接/硬链接/特殊文件、未来 schema 拒绝与原文保留 | 独立外部安全审计、所有可能的内核/文件系统故障 |
| Steam 界面 | 真实菜单/确认、导出取消/两模式/摘要；设置拒绝后保留备份并成功重试 | 不同 Steam build 与实体手柄/Android consumer 触屏端到端 |
| 回收 | 忙碌时跳过；实际提交 64 MiB；PSS 486.4→469.3 MiB，观测下降 17.1 MiB；多时点快照留在 validation | 因果性能收益、Steam 重启后的启动期整理、长时间游戏稳定性 |
| 无权限暂停 | uid 65534 的独立进程真实 EPERM，策略未提交；将该快照临时回放到真实 UI，暂停文案和重试提示通过 | 未撤销生产后端权限；回放不等于生产进程真实丢失能力的端到端实验 |
| 日志与脱敏 | 确认取消、精简/完整真实 ZIP、清单摘要/权限/哈希；敏感样本脱敏单测 | 对任意第三方日志格式的零泄漏保证 |
| 旧版游戏设置历史 | v0.0.1 的 AppID 413150 诊断、启动包装器探针和设置恢复；本轮编辑入口移交 Control | 收敛后的真实 UI 恢复、完整游戏、性能及非 Steam 启动 |
| 可选组件 | 9 类真实归档在 DroidDeck 隔离 win64 前缀安装/校验/撤销；root 门面写入属主正确 | 真实游戏兼容性、其他 Proton/版本组合；详见组件矩阵 |
| Proton 工具 | v0.0.1 CachyOS 下载/摘要/隔离注册；旧版四来源列表历史。本轮只保留两补充来源 | 全部上游版本完整安装及实际游戏启动 |
| 软件门禁 | ARM64 本机 188 Python + 61 Node、typecheck、安装审计、依赖审计、构建、ZIP 内容校验 | GitHub hosted CI 尚未实际运行；仓库已提供 workflow |

## 其他平台

| 平台或组合 | 状态 |
| --- | --- |
| 其他 ArmadaOS 设备/内核 | 未验证；必须重新检查 Steam 根、进程权限和 PAGEOUT |
| 其他 ARM64 Linux/Steam | 未验证；Armada 游戏设置与启动器依赖可能不满足 |
| x86_64 Steam Deck / SteamOS | 未验证，不是本分支的支持目标 |
| Bionic/Android 原生 Proton 归档 | 不接受安装；本插件在 Linux 容器内工作 |
| 联机反作弊或比赛环境中的 DLL 注入 | 请勿使用 |

## 尚需补充的硬件记录

用明确设备、系统、内核、Steam build 和 Proton 版本记录真实游戏启动/退出及稳定性；验证实体输入、Steam 冷启动和较长观测窗口。不要以 CI 通过、模拟设置接口或隔离前缀成功替代这些证据。v0.0.2 按正式版本交付，上述未测项继续保留。

原始本机证据在开发副本 `validation/release-*.json`、`release-memory-samples.jsonl`、`release-ci.log`、`scroll-input-release-*.json` 与 `header-visibility-release*.json`；原始材料由 Git 忽略且不打入分发 ZIP，克隆仓库不包含这些设备记录。目录约定见源码仓库中的 `validation/README.md`。

## 2026-12-04 容器补充证据
此前已部署的功能收敛构建完成真实 RPC 与四页 UI 检查，工具清单检查覆盖 Proton、FEX、Lepton 和 box64。杀戮尖塔 2 的 x86-64 Linux / box64 路径完成启动、资源预载和主菜单驻留；fast 下捕获 Godot/.NET 终结器异常，系统通过单游戏 default 规避。该游戏配置属于发行版维护，不由 Compat 写入。原始证据在维护机 `~/.cache/armada-repo-optimization/deploy-test/`。本次 v0.0.2 正式 ZIP 另行通过软件门禁，尚未作为整包重新部署；既有运行记录不等同于新 ZIP 的部署证明。
