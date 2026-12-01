# Armada Compat

原生 ArmadaOS-Freedom 的中文 Decky 插件：补充 ARM64 Proton 与工具检查、可撤销运行库与字体、诊断包，以及 Steam 轻量界面和实验性内存回收。

**已发布基线为 `v0.0.1`，仍为开发预览；当前工作区收敛改动尚未发布。** `main` 面向原生 ArmadaOS-Freedom（bootc / Fedora 44、默认用户 `armada`）；`ds` 保留 Droidspaces 容器版本。原生分支以 ArmadaOS 源码契约适配并运行软件门禁，尚未在原生设备完成部署与游戏回归。容器分支的历史真机证据不能代替原生验证，准确范围见[支持矩阵](docs/SUPPORT.md)。

默认路径、只读系统适配及镜像集成说明见[原生 ArmadaOS 适配](docs/ARMADAOS.md)。

## 开始使用

1. 在 Decky 打开 Armada Compat，先查看“工具”和“日志”页的本机环境。
2. 单游戏预设、图形选项和 Proton 选择请使用 Armada Control 的“兼容性”页；DroidDeck / GE-Proton 安装与更新请使用 Armada Store。
3. 遇到启动问题，先检查诊断线索。优先使用 Steam 自带运行库；有证据且确有需要时再到“组件”页安装可撤销组件。
4. 求助时默认生成精简包。确认后只保存在本机；可直接查看文件清单摘要。由管理员检查原包后再分享。
5. “内存”页可启用 Steam 轻量界面并恢复原设置。自动回收初始关闭，属于实验功能，先阅读[使用说明](docs/USAGE.md)。

功能分工与旧版迁移见[与 Armada 上游的功能分工](docs/UPSTREAM.md)。当前工作区已移除重复编辑与下载入口，已发布 v0.0.1 不包含本轮改动。

## 四个页面

| 页面 | 用途 |
| --- | --- |
| 工具 | CachyOS、Proton ARMv8.0 的补充安装；所有本机工具的结构、权限与历史台账检查 |
| 组件 | 按 AppID 安装、校验和撤销 9 类可选组件；有旧版备份时提供恢复入口 |
| 日志 | 带来源和线索强度的诊断；默认精简导出、完整导出及本机清单摘要 |
| 内存 | Steam CPU/PSS、PSI/zRAM；轻量界面恢复、实验性回收与本次会话摘要 |

顶部导航固定，内容独立滚动；L1/R1（LB/RB）循环切页。原生菜单和确认弹窗返回后保留当前会话的页面、选择及焦点。

[查看真实设备截图](docs/USAGE.md#界面截图) · [FAQ 与错误码](docs/FAQ.md) · [组件与 Proton 矩阵](docs/COMPONENTS.md)

## 哪些情况不要用

- 联机反作弊、比赛环境或完整性校验保护的游戏，不要注入可选 DLL。
- 游戏/Wine 正在运行、前缀未初始化或属主不明确时，不要尝试绕过组件写入阻断。
- 没有明确缺库证据时，不要批量装组件；“声明依赖”“已有 DLL”和历史日志都不能证明当前缺失。
- 内核权限不足、进程忙碌或 swap 不足时，不要强制回收；不要把提交量当作实际释放量。
- 需要正式游戏兼容承诺、稳定公开发行或未验证系统上的 root 插件时，当前开发包不适用。

## 构建与安装

需要 Node 22+、Python 3.11+、Linux/ARM64 Steam 和 Decky。开发依赖安装与全部软件门禁：

```sh
npm ci --ignore-scripts
npm run check
```

门禁运行类型检查、Python/Node 测试、安装脚本审计、依赖审计、构建、打包和内容校验。结果包与 SHA256SUMS 位于 `artifacts/`。在已启动过 Steam、装有 Decky 的原生 ArmadaOS 上，通过 Decky 的 ZIP 安装流程安装 `artifacts/armada-compat-dev.zip`，然后重载本插件。插件目录由 Decky 管理，默认为 `/var/home/armada/homebrew/plugins/armada-compat`。

`scripts/install.py` 仅供镜像构建阶段向 `/usr/share/decky-plugins` 预置插件；运行中的 bootc 系统请使用 Decky 安装 ZIP。不要为安装插件解锁 `/usr`。镜像与维护约定见[原生适配](docs/ARMADAOS.md)和[维护说明](docs/DEVELOPMENT.md)。

## 源码与验证材料

前端位于 `src/`，后端入口为 `main.py`，后端模块位于 `py_modules/armada_compat/`；`tests/`、`scripts/` 和 `.github/workflows/` 保存测试、构建与门禁入口。目录约定见[开发说明](docs/DEVELOPMENT.md#仓库结构)。

Git 跟踪源码、依赖锁文件、测试、文档及四页说明截图；`node_modules/`、`dist/`、`artifacts/` 和检查缓存由本机构建生成。`validation/` 仅跟踪目录说明 `README.md` 和验证摘要 `STATUS.md`，原始设备日志、临时脚本、截图与备份留在维护机。

## 限制

前端依赖 Steam/Decky 未承诺稳定的内部接口，包括 `appDetailsStore.GetAppDetails/RequestAppDetails`、`SteamClient.Apps` 的启动选项与兼容工具方法、`settingsStore.GetClientSetting`、`Router.MainRunningApp`、`FocusNavController.DispatchVirtualGamepad` 及 `vgp_onbuttondown`/`vgp_onbuttonup` 事件。Steam 或 Decky 更新可能改变方法、返回值、事件格式和加载时序，影响设置回读、轻量界面、游戏预选或肩键导航。当前验证仅覆盖[支持矩阵](docs/SUPPORT.md)中的组合；升级后需重跑 RPC、设置回读/恢复及导航回归。启动设置无法回读时会停止写入并提示接口缺失或数据未就绪。

清单 `api_version: 1` 与前端 SDK 的 `API_VERSION = 2` 分别选择后端加载协议和前端连接协议，版本号相互独立；容器分支 `ds` 的 loader 组合已有实测，原生 `main` 尚未部署验证；详细关系与回退行为见[开发说明](docs/DEVELOPMENT.md#decky-api-版本)。

## 权限与支持范围

后端以 root 运行，按旧版备份恢复 Armada 游戏设置、安装补充工具、读取跨用户进程指标并尝试 PAGEOUT。组件写入由独立进程降权为前缀属主。状态目录与导出目录为 `0700`，日志 ZIP 为 root 属主 `0600`；旧包加载时收紧权限。没有上传接口、任意命令执行接口或任意 URL 下载接口。

[安全审计与迁移策略](docs/SECURITY.md)记录路径、链接、并发写、导出权限及已知边界。源码、构建包、已部署文件的一致性证据保留在开发副本 `validation/`；该目录不进入发布 ZIP。

参考 SteamDeckHomebrew Decky template/API、Armada Freedom Control 的接口约定及 DroidDeck 设计。独立实现；不复制 Android UI 或预载回收库。不含插帧、存档管理、工具卸载或自动升级。