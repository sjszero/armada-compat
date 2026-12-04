# 版本与验证状态

当前为 `main` 分支的 v0.0.2 正式版本（2026-12-04），目标为 `native`。软件版本与硬件支持范围分别记录；下方历史开发记录保留当时结论。

## v0.0.2 正式版本

- 同步 npm 包、依赖锁、后端版本与 release 状态，诊断导出使用同一版本常量；保留分支原有路径与权限适配。
- 工具检查读取真实 toolmanifest 启动器，兼容 Proton/FEX/Lepton/box64；不执行被检查的命令。
- 正式包：`artifacts/armada-compat-v0.0.2.zip`，包含版本与目标标识、确定性 ZIP 和逐文件清单；同目录生成 `SHA256SUMS`。
- 软件门禁七项全部通过：Python 213 项、Node 56 项，TypeScript、安装脚本审计、npm 依赖审计、Rollup 构建、正式打包及内容校验均返回 0。新增发布包回归覆盖平台区分、确定性、版本错配、旧源文件、坏摘要和伪造清单。日志在维护机 `~/.cache/armada-compat-v0.0.2/main-release-check.log`；结构化门禁记录为 `.test-cache/release-checks.json`。
- 本次未重新部署正式 ZIP，未重启 Steam、Decky 或其他服务；此前容器证据与本次软件门禁分别记录。原生部署、完整游戏、实体输入、冷启动与跨设备验证范围保持支持矩阵所述。

## 以下为历史记录

当前为原生 ArmadaOS-Freedom `main` 分支，版本 v0.0.1，开发预览。`ds` 保留容器版本与此前真机历史。

## Armada 上游功能收敛（2026-12-01）
- 单游戏兼容设置（FEX 预设、图形选项、Proton 选择、覆盖开关与启动包装器）统一交由 Armada Control；Armada Proton、DroidDeck 与 GE-Proton 的安装更新交由 Armada Store。Compat 的补充下载源仅保留 CachyOS 与 Proton ARMv8.0。
- 保留工具检查、9 类运行库/字体组件、诊断、日志导出与内存页。v0.0.1 历史设置恢复入口仅在检测到历史备份时显示。上游对照基线为 `armada@2e415a6`，不代表目标系统已运行该版本。
- `npm run check` 七项软件门禁全部通过：Python 197 项、Node 56 项；`npm audit` 未发现漏洞。开发包 `artifacts/armada-compat-dev.zip`：33 个成员、446109 字节，SHA256 `422427590a5def1cc2493fa0b1d83f67ddc86b58bb86529f4a3c1b6291146abb`；包校验通过。
- 本轮改动未部署，未修改发行版仓库或容器镜像，未提交或推送。未在目标设备验证 Decky UI、历史设置恢复、真实游戏回归，亦未验证运行中的 Armada Control/Store 与本插件的实际协同。

## 原生适配（2026-12-01）

- 基线：从 `ds` 提交 `679fc0b` 整理；原生系统契约参考本机 `armadaos-freedom` 的 `cce3119c`。
- 默认使用 `/var/home/armada` 的 Steam；移除维护机用户名路径，日志按 Steam 属主家目录定位/脱敏。
- Proton 写入 `/var/lib/armada-compat-tools`，降权到 Steam 用户创建注册链接；只读扫描系统预装工具，注册项去重；失败回滚安装目录和台账。
- 镜像预置安装器默认 `/usr/share/decky-plugins`；运行系统使用 Decky ZIP 安装。文档明确 `main` / `ds` 与历史证据边界。
- 对照容器 `port-fex-to-box64.py` 与原生启动器，移除游戏页 Box64/双层预设、后端 Box64 写入口；仅按原生 FEX 契约生成变更，外部遗留 Box64 字段保留。
- 软件门禁：维护机 v22.23.5 / npm 10.9.9 / Python 3.14.10；七项全部通过（typecheck、测试、安装审计、依赖审计、Rollup 构建、打包、包校验）。
- 全部测试：Python 206 项、Node 62 项通过，0 失败；`npm audit` 为 0 漏洞。审计首次接口报错后按 CI 方式执行 `npm ci --ignore-scripts` 干净重装，完整重跑通过，未放宽门禁。
- 隔离权限探针：真实 root 后端（UID 0）降权注册；Steam 根目录与新注册链接属主均为 UID 1001。它只验证维护机上的权限链路，不代表原生 SELinux 或 Steam 重扫通过。
- 最终开发包：`artifacts/armada-compat-dev.zip`，v0.0.1，32 个 ZIP 成员，446709 字节；包含新增 `native.py` 与 `docs/ARMADAOS.md`。SHA256：`ea36072e01af1c316ce6589fc007659488360b881ef17616f0d637206469a71c`。
- 最终文档调整后重新打包及校验通过；包清单逐文件与当前源码一致。源码不再输出容器 Box64 预设字段，外部遗留字段保留的回归测试已通过。
- 本机原始材料：`native-armadaos-gates.log`、`native-armadaos-npm-ci.log`、`native-armadaos-root-registration.json`；门禁结构化报告在 `.test-cache/release-checks.json`。这些文件由 Git 忽略。
- 未修改发行版仓库、已部署插件或设备会话；未推送和创建 tag。未在原生系统验证 Decky 加载、SELinux、真实 Steam 重扫、PAGEOUT、游戏或性能。

容器分支的历史状态可通过 `git show ds:validation/STATUS.md` 查阅；原始材料仍在维护机，由 Git 忽略。
