# 开发验证状态

当前为原生 ArmadaOS-Freedom `main` 分支，版本 v0.0.1，开发预览。`ds` 保留容器版本与此前真机历史。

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
