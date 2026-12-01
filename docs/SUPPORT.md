# 支持矩阵与验证边界

状态：v0.0.1 开发预览。`main` 面向原生 ArmadaOS-Freedom，`ds` 保留容器版本。适配日期：2026-12-01。

## 原生目标与证据

| 层 | 目标或来源 | 当前证据 |
| --- | --- | --- |
| 系统 | ArmadaOS-Freedom，bootc / Fedora 44，ARM64 | 对照 `armadaos-freedom` 提交 `cce3119c`；尚未在原生安装部署 |
| 用户与 Steam | `armada`，`/var/home/armada/.local/share/Steam` | 与原生启动器、Freedom Control 路径一致；隔离目录发现测试 |
| Decky | root 后端，清单 API v1；固定 SDK 前端协议 v2 | 已保留协议适配；原生 loader 加载尚未实测 |
| 工具安装 | `/var/lib/armada-compat-tools`，用户目录降权注册 | 软件测试执行真实子进程安装/注册、去重、冲突拒绝和失败回滚 |
| 游戏设置 | Armada 预设、覆盖 JSON 与启动包装器 | 源码契约对照与既有字段恢复测试；原生启动尚未实测 |
| 组件 | 固定 9 类可选组件，降权至前缀属主 | 既有软件回归；原生 Proton/游戏组合未验证 |
| 内存回收 | pidfd / process_madvise，默认关闭 | 不假定 root 可绕过内核/SELinux；原生权限与性能未测 |
| 软件门禁 | Python / Node、typecheck、安装及依赖审计、构建、ZIP 校验 | 结果见 `validation/STATUS.md`；GitHub hosted CI 未在本轮执行 |

原生默认路径与权限说明见 [ARMADAOS.md](ARMADAOS.md)。软件测试不代表 SELinux、Steam 工具重扫、真实游戏、实体输入、冷启动或长期稳定性通过。

## 容器分支的历史证据

`ds` 提交 `679fc0b` 保存此前 Droidspaces/ArmadaOS 容器适配：Qualcomm Pineapple MTP、ArmadaOS-Freedom 20261123.455c0f8 用户空间、6.1.25-sjszero、ARM64 Steam manifest 1792618285、Decky v3.3.1-pre1。此前真实 RPC、四页 UI、导出、设置恢复、受限 PAGEOUT 与隔离前缀组件生命周期属于该组合。

这些记录不是原生 bootc 部署证明；历史原始材料保留在维护机并由 Git 忽略。完整容器验证摘要可通过 `git show ds:validation/STATUS.md` 查阅。文档截图和组件矩阵也来自该历史环境。

## 不适用与尚未支持

- 其他用户布局、发行版、设备、内核、Steam/Decky 版本：未验证。
- x86_64 Steam Deck / SteamOS：不是本分支支持目标。
- Android/Bionic 原生 Proton 归档：拒绝安装；原生分支运行于 glibc Linux。
- 联机反作弊、比赛环境或完整性保护游戏：不要注入可选 DLL。
- 真实游戏兼容、性能收益、实体输入与 Steam 冷启动：均需单独硬件记录。

正式发布前应在目标原生系统完成 Decky 安装/重载、SELinux 权限、Steam 工具重扫、启动选项恢复、游戏启动退出和稳定性验证。当前继续标为 development。
