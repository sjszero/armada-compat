# 版本与验证状态

当前为 `ds` 分支的 v0.0.2 正式版本（2026-12-04），目标为 `droidspaces`。软件版本与硬件支持范围分别记录；下方历史开发记录保留当时结论。

## v0.0.2 正式版本

- 同步 npm 包、依赖锁、后端版本与 release 状态，诊断导出使用同一版本常量；保留分支原有路径与权限适配。
- 工具检查读取真实 toolmanifest 启动器，兼容 Proton/FEX/Lepton/box64；不执行被检查的命令。
- 正式包：`artifacts/armada-compat-ds-v0.0.2.zip`，包含版本与目标标识、确定性 ZIP 和逐文件清单；同目录生成 `SHA256SUMS`。
- 软件门禁七项全部通过：Python 197 项、Node 56 项，TypeScript、安装脚本审计、npm 依赖审计、Rollup 构建、正式打包及内容校验均返回 0。新增发布包回归覆盖平台区分、确定性、版本错配、旧源文件、坏摘要和伪造清单。日志在维护机 `~/.cache/armada-compat-v0.0.2/ds-release-check.log`；结构化门禁记录为 `.test-cache/release-checks.json`。
- 本次未重新部署正式 ZIP，未重启 Steam、Decky 或其他服务；此前容器证据与本次软件门禁分别记录。原生部署、完整游戏、实体输入、冷启动与跨设备验证范围保持支持矩阵所述。

## 以下为历史记录

当前为 v0.0.1 开发预览，尚未正式发布。旧 0.1.x 内部试装归档保留在 previous-development-packages/；当前开发包为 artifacts/armada-compat-dev.zip。

## Armada 上游功能收敛（2026-12-01）
- 单游戏兼容设置（FEX/Box64 预设、图形选项、Proton 选择、覆盖开关与启动包装器）统一交由 Armada Control；Armada Proton、DroidDeck 与 GE-Proton 的安装更新交由 Armada Store。Compat 的补充下载源仅保留 CachyOS 与 Proton ARMv8.0。
- 保留工具检查、9 类运行库/字体组件、诊断、日志导出与内存页。v0.0.1 历史设置恢复入口仅在检测到历史备份时显示。上游对照基线为 `armada@2e415a6`，不代表目标系统已运行该版本。
- `npm run check` 七项软件门禁全部通过：Python 181 项、Node 56 项；`npm audit` 未发现漏洞。开发包 `artifacts/armada-compat-dev.zip`：31 个成员、441925 字节，SHA256 `e3493164add54f822f5577dc0cc316850f20e50dc9d9102615af864b1ddeca18`；包校验通过。
- 本轮改动未部署，未修改发行版仓库或容器镜像，未提交或推送。未在目标设备验证 Decky UI、历史设置恢复、真实游戏回归，亦未验证运行中的 Armada Control/Store 与本插件的实际协同。

## v0.0.1 版本记录（2026-12-01）

- npm 包、依赖锁根记录和后端版本统一为 `0.0.1`，对外版本写作 `v0.0.1`；后端 bootstrap 与诊断导出使用同一版本常量。
- 本次创建包含源码、依赖锁、测试、CI 与说明文档的仓库提交；原始设备材料和生成产物继续由 Git 忽略。
- 版本编号不扩大支持范围：仍为开发预览，既有真实游戏、冷启动、实体输入和跨设备的未验证边界继续有效。历史记录中的旧版本号保留。

## 仓库整理（2026-12-01）

- 用户已接入 Git；本次在既有 `ds` 分支整理源码，保留原有提交、GPLv3 LICENSE 与远程配置。下方早期记录中的“未 git 化”描述属于当时状态。
- 源码、依赖锁、Python/Node 测试、软件门禁、使用文档和四页说明截图纳入版本管理；生成产物、依赖与缓存由 Git 忽略。
- `validation/` 仅跟踪本摘要与 README，原始报告、日志、截图、临时脚本和旧包保留原位置。本机材料不会因克隆源码而自动取得。
- README、开发说明和支持矩阵补充仓库边界、干净检出构建步骤及本机部署脚本的适用范围。仓库整理不修改插件运行代码、已部署插件或生产设置。
- 本轮材料完整性与独立检出检查记录在本机 `validation/repository-final-report.json`；构建与测试日志同样只在本机保存。

## 第四轮评审整改（本机 2026-12-01；UTC 2026-11-30）

本轮 8 项建议已逐项核实、修复或按事实澄清。最终开发包已重建、部署并在目标 ARM64 Steam/Decky 上重载复验；无 git 仓库操作、提交或推送。

- 高：`Plugin.ready()` 拆为 `_initialize()` 工作线程和异步共享初始化任务，由 `asyncio.Lock` 协调并以 `shield` 防止单个取消等待者导致第二次构造。`rpc`、`_main`、`memory_loop` 和 `start_job` 全部异步等待；初始化失败可重试，卸载会等待未完成初始化并阻止关闭后启动 memory worker。新增并发循环响应、单次构造、等待者取消、失败重试、卸载顺序回归。
- 高：加入纯标准库 `armada_compat.validation` 及 `validate_rpc` 装饰器，按业务入口校验 AppID、来源、Release asset ID、工具路径 ID、组件 ID、任务类型、下载路由和导出模式。`verify/repair` 还要求工具 ID 命中当前 inventory。镜像 URL 在 RPC 初始化/网络前校验协议、受信 GitHub 仓库前缀、路径段、控制字符及 query/fragment；下载测速层复用同一规则。非法值矩阵测试确认拒绝时没有发现 Steam、网络请求或任务/状态副作用。
- 评审事实更正：`get_mirror_status` 的受信 URL 检查原已存在于下游 `download_routes`；本轮没有虚报缺失，而是将其提到 RPC 边界并强化 URL 解析规则。安装下游也已有来源/资源检查，本轮增加更早且一致的拒绝。
- 中：`initialiseGameSelection` 不是死代码：Content bootstrap 确有调用，既有三项 Node 回归覆盖保留手动选择行为。按实测保留该函数；将 `openGameComponent` 直接写状态的路径并入同一 UI 状态更新器，新增单次通知与不可变旧状态测试。ToolsPage 复制路径改用与其他页面一致的静态 `copy` 导入，消除局部动态导入差异。
- 中/低：README/开发文档说明 plugin 清单 API v1 与 `@decky/api` 前端连接 API v2 属独立协议，记录 SDK 的 v1 fallback 和前端控制台告警边界。本轮通过 CDP 在真实 loader 上观测到两次 `connect(2)` 均返回 API 2，重载/前端 import/RPC 正常，采集到 0 条 API 版本警告；目标 Decky 为 v3.3.1-pre1。
- 低：在开发环境安装 Ruff 0.17.6（不添加项目或运行时依赖）；`main.py` 与新校验模块格式化，格式检查及 lint 通过。README“限制”补 Steam/Decky 内部接口及升级风险。启动设置超时现在区分详情数据未就绪与详情接口缺失；相关 Node 用例覆盖接口缺失、启动中接口到达及可选请求方法缺失。
- 软件门禁：`scripts/ci.py` 七步全部通过：188 项 Python、61 项 Node、安装审计、npm audit（0 漏洞）、TypeScript 检查、Rollup 构建、打包及包校验。Ruff format/check 单独通过。
- 真机复验：导出 UI 四步通过；肩键导航 14 场景、完整按键期间 71 帧布局稳定；菜单/弹窗/关闭重开生命周期 4 项；四页静止/悬停/移开页眉 12 项；最终 UI 300px 宽、无横向溢出、无临时探针。独立低权限 uid 65534 仍得到真实 PAGEOUT EPERM，未提交回收。
- 测试状态保护：执行前记录 `/etc/armada/game-tweaks.json` 与三份插件 JSON 的摘要/属主/权限以及 14 个既有导出摘要；结束核对全部一致。本轮 UI 导出生成的两份临时 ZIP 经哈希/权限验证后删除；生产设置、memory 策略及已有导出未改变。
- 交付：`artifacts/armada-compat-dev.zip` SHA256 `ed0051db4ced62abc7a09f1deba42a05aee2b61b81da3c361974d574fd004901`，30 个成员。已部署至 `/home/Gold/homebrew/plugins/armada-compat`，重载后包内 30 个成员均逐字节匹配、root 属主/0644。综合核验见 `validation/review-final-report.json`；初始化/边界测试、门禁、部署、兼容探针和 UI 回归各有 `review-*` 日志/报告。
- 验证边界仍有效：没有运行真实游戏或测性能，没有 Steam 冷启动、实体手柄/Android consumer 端到端、其他设备组合或 GitHub hosted CI 证据；开发包仍为 `0.0.0-dev`，不代表正式发布。

## 第三轮发布审查收尾（本机 2026-12-01；UTC 2026-11-30）

本轮代码、文档、部署和当前设备上的插件流程复验已完成。该结论不等于正式发布门槛全部满足：实际游戏运行/性能、Steam 冷启动、实体输入端到端、其他支持组合以及 GitHub 托管执行仍未验证，包保持 development。

- P0 支持矩阵：docs/SUPPORT.md 明确本机 Qualcomm Pineapple MTP、ArmadaOS-Freedom 20261123.455c0f8（Fedora 44 系）、aarch64 / 6.1.25-sjszero、Steam steam_client_steamdeck_stable_linuxarm64 / manifest 1792618285、Decky v3.3.1-pre1。其他设备与版本均未宣称支持；cgroup v2 在容器内没有可用 memory 控制器指标。
- P0 root 与状态：完成固定目录 fd、O_NOFOLLOW、属主/权限/单硬链接检查、配置双锁、flock、独占临时文件、原子替换与 fsync 的审查和测试。无版本状态按 v0 读取，成功写入才迁移到 schema 1；损坏/未来版本拒绝覆盖。部署脚本也先完整验证包，并用持握目录 fd 写临时文件后原子替换，最后逐文件回读，main.py 最后写入。安全边界与外部不共享锁的限制见 docs/SECURITY.md；本轮属于项目内审查，非独立第三方审计。
- P0 内存实测：真实内核接受 PAGEOUT 建议范围 64 MiB；后测 Steam PSS 486.4 → 469.3 MiB，观测下降 17.1 MiB。建议范围不等于释放量，PSS 变化含 Steam 自身活动，不证明启动或长期性能收益。另验证忙碌目标安全跳过。独立 uid 65534 子进程真实得到 EPERM，策略暂停且无回收提交；暂停 UI 使用该真实错误快照临时回放，未撤销生产后端权限，结束后已移除回放。
- P0 迁移实测：自动策略关→开后，root 私有 memory-settings.json 为 schema_version=1、auto_enabled=true、0600；最终自动策略开启、手动试验关闭、无权限错误。
- P1 诊断与导出：置信度 high/medium/low 与脱敏样本测试通过；默认精简、完整模式另选、生成前确认、取消无任务或文件副作用、本机清单摘要均已验证。最终精简/完整包分别 6/14 文件，目录 0700、ZIP 0600、root 属主，ZIP 与清单逐文件哈希通过，旧包权限检查通过；精简不含原始日志或内存快照。修复 /etc/os-release 为链接时的采集缺失，安全回退 /usr/lib/os-release，最终两种包均有 624 字节版本信息。
- P1 Steam 设置：真实 getter 返回 [boolean, setter] 元组。恢复拒绝时保留备份、真实恢复回读、重新启用并写 schema 1、未知接口停写、界面重试恢复共 5 步通过。最终四项轻量设置均为 true，原值备份仍保留，临时 getter/RPC 补丁均已移除。组件与 Proton 的适用条件、优先用随游戏运行库、反作弊风险及不保证实际兼容的说明见 docs/COMPONENTS.md。
- P1 门禁：scripts/ci.py 的 7 个步骤全部 returncode=0：TypeScript、178 项 Python + 57 项 Node、安装审计（含真实非 root 拒绝）、依赖审计（0 漏洞）、构建、打包、包校验。.github/workflows/ci.yml 已接入同一入口；项目当前未 git 化，未运行 GitHub hosted CI，不将本地通过写成托管执行通过。
- P2 文档：分层 README、使用说明、支持矩阵、FAQ/错误码、组件说明、安全与开发文档齐备，共 7 个 Markdown 文件；docs/images/{tools,games,logs,memory}.png 四页真机截图已随包交付。补齐“哪些情况不要用”、导出隐私边界、本机日志清单和本次会话回收摘要。
- 最后一次导出复验曾在完整包确认框处偶发超时。验证脚本将滚动/焦点与点击拆成独立输入后，完整四步复跑通过；未因此改写生产导出逻辑。日志保留本次通过的结果，release-target-probes.py 随后通过，含新增 os-release 非空断言。
- 最终部署后界面回归：14 组 Steam FocusNavController 肩键、4 项菜单/弹窗/重开生命周期、四页 28 项滚轮/触摸/边界/焦点、12 组静止/悬停/移开页眉像素全部通过。最终回到 Stardew Valley 的游戏页，宽 300px、无横向溢出、根/正文滚动归零、页眉不透明、鼠标移出；无临时探针样式或 UI 补丁。
- 交付包 artifacts/armada-compat-dev.zip：426911 字节，29 个成员，SHA256 e7dca4e81cdfb583cec664e517a733d38bea7689676de1f44fcd79eb9713454d；同目录 SHA256SUMS 校验通过。最终已部署到 /home/Gold/homebrew/plugins/armada-compat，插件重载完成。源码、ZIP、部署目录 29 个成员逐字节匹配，部署文件 root 属主/0644、目录无组或全局写位。
- 生产配置：/etc/armada/game-tweaks.json 仍为 a007f43bb4642174761faf1b8f67138814772ff204db79e8b9bd26c99cf5785d，与本轮基线一致；Stardew Valley local={} 且无待恢复游戏覆盖。未为测试重启 Steam、桌面或 consumer，未向真实游戏前缀安装组件。
- 汇总证据：release-final-report.json（16 份运行报告和 7 项门禁全部通过）、release-final-ui.json/.png、release-target-probes.json、release-state-migration.json、release-ui-{exports,light,reclaim,sample,denial}.json、release-shoulder-navigation.json、release-lifecycle.json、scroll-input-release-*.json、header-visibility-release.json/.metrics.json；文档截图见 release-doc-screenshots.json，构建日志见 release-ci.log。
- 复跑最终只读审计：sudo python3 validation/release-final-audit.py。该脚本核对当前包、已部署成员、配置摘要、状态文件权限与上述证据，只在 validation/ 写审计报告。
- 正式发布前仍需补充：真实游戏启动/兼容性和性能回归、Steam 重启/冷启动收益、实体手柄与 Android consumer 输入链路、其他设备/内核/Steam/Decky 组合、GitHub 托管 CI。当前证据不得外推到这些范围。


## DroidDeck 对照完善：依赖证据与组件联动（2026-12-01）

- 对照本机 ~/DroidDeck，参考提交 e101a7879113aa54b9822012c3ae215dbc1869dd，参考仓库保持干净。结合 WinCompSources.kt、SteamRedists.kt、DependencyDetector.kt 与 AutoComponents.kt 的依赖来源和证据融合思路，补齐既有诊断；保持独立实现及逐项确认、可撤销的组件模型，不引入自动安装队列或安装器执行。
- 新增 dependencies.py：融合 Proton 错误日志、Steam SharedDepots、installscript*.vdf 的 Run Process、随包安装器路径和游戏目录已有 DLL 五类来源。每项显示来源、证据、路径、检查时间与限定说明，明确“声明依赖/已有 DLL 不代表缺失，历史日志不代表当前状态”。脚本解析保留重复 Run Process，忽略注释、注册表与命令参数，且不执行脚本。
- 补齐 VC++ 2010/2012、D3DCompiler 43/47 等清单内线索。修正 ucrtbase.dll 被推荐为 vcrun2022 的误导：UCRT 由 Proton 提供，内置 VC++ 包不替换，不显示快捷安装入口。ATL/MFC/OpenMP、年份不明的 VC++、.NET、PhysX、OpenAL、通用 DirectX 等不确定或不支持项只提示人工核实。日志先排除 which-is-needed-by 附注，防止把依赖方标成缺失；成功加载与普通 trace 不作为缺库推荐。
- “日志”页诊断可跳转到同一游戏的对应组件；“游戏 → 可选运行库与字体”可主动检查/刷新依赖线索，候选按组件去重，点击后选中并滚动、聚焦到组件选择器。菜单卸载和跨页返回保留选择；跳转不会启动安装任务，实际安装仍单独确认。会话诊断由两个页面共享；完整重载后重新检查。多库同 AppID 前缀不再自动选取。
- 扫描上限为 2500 个目录项、4 层深度、协作式 1 秒、最多 16 份每份 256 KiB 的安装脚本、64 条发现。拒绝越界和符号链接安装根，不跟随符号链接，跳过 DXVK/VKD3D、反作弊与 Managed 目录；达到上限明确提示。单测验证诊断零写入。未解析 Steam appinfo 二进制，未扫描 PE 导入表。
- 全套 163 Python + 52 Node 通过，TypeScript 检查、Rollup 构建和打包通过；其中新增 28 项后端依赖证据测试与 5 项前端引导测试。真实已部署后端对 Stardew Valley（413150）只读扫描 1971 项、未截断：UCRT 为 shipped-dll，显示“不代表缺失”且无组件入口。该游戏前缀现已存在；确定性无前缀用例改用未使用的手动 AppID 424243。
- 真实 Steam UI 的隔离 AppID 424242 验证五类来源齐备、13 条发现、不支持项无动作按钮、诊断跳转/主动检查/原生菜单/跨页选择保留，共 4 步通过。组件流程 7 阶段、10 步通过，包括 XInput 实际安装→校验→撤销、确认取消不写入、字体约 91 MiB 提示、运行中 Wine 阻断与无前缀阻断。证据夹具清理前哈希与目录身份不变；最终复核真实库无夹具残留，原隔离前缀已移回缓存，8 个原 XInput 文件哈希、目录身份与属主匹配。没有向真实游戏前缀安装组件。
- 既有界面回归全部通过：Steam FocusNavController 14 组肩键导航、4 项生命周期、四页 28 项滚轮/触摸/边界/尾部焦点、四页静止/悬停/移开共 12 组真实像素断言。最终恢复 Stardew Valley 的“游戏”页，300 px 宽、无横向溢出、根与内容滚动归零；头部不透明，鼠标移出，夹具标识不可见。最终只读检查未改变组件任务状态。
- 与 droiddeck-comparison-before.json 的 48 文件基线核对：7 个源码/测试/说明文件变化，新增 4 个源码/测试文件，另有开发 ZIP 更新，无文件缺失；构建后的 dist/index.js 由旧/新归档另行比对。旧包到新包仅 README.md、dist/index.js、steam.py 三个既有成员变化，新增 dependencies.py。修改/新增的受审计文件属主正确，参考仓库无变化。
- 已部署并重载本插件前后端；最初 CDP RPC 超时后先验证后端已加载新字段，再恢复前端挂载。最终源码、ZIP 与部署目录 17 个包成员逐字节一致。开发包 artifacts/armada-compat-dev.zip 为 82238 字节，SHA256 为 a43f6ee2a47c4ae2ae197f927e312b6b38b2e9765d5b2a9267ec998a8cce46dc，SHA256SUMS 已校验。系统 game-tweaks.json 与动手前逐字节摘要相同：a007f43bb4642174761faf1b8f67138814772ff204db79e8b9bd26c99cf5785d；导航和生命周期回归也确认 Steam 原生设置、启动参数与内存设置不变。
- 证据：droiddeck-comparison-before.json、before-droiddeck-comparison.zip；droiddeck-full-tests.log、droiddeck-typecheck.log、droiddeck-build.log、droiddeck-package.log；droiddeck-deploy.json、droiddeck-reload.json；droiddeck-ui.mjs/.json、droiddeck-components-ui.mjs/.json、droiddeck-fixture.py/.json、droiddeck-prefix-fixture.py/.json；droiddeck-shoulder-navigation.json、droiddeck-lifecycle.json、scroll-input-droiddeck-*.json、header-visibility-droiddeck.json/.metrics.json 及截图；droiddeck-real-diagnostic.json、droiddeck-final-ui.json、droiddeck-final.png、droiddeck-final-report.json。最终审计可复跑 python3 validation/droiddeck-final-audit.py。
- 验证边界：以上证明依赖识别、组件引导与隔离前缀操作流程，不证明实际游戏兼容性或性能改善；未运行真实游戏，未重启 Steam 做冷启动验证。CDP 与 FocusNavController 不等于实体手柄或 Android consumer 触屏端到端验证。当前仍为 0.0.0-dev 开发包，未正式发布。


## 可撤销运行库与字体小组件（2026-11-30）

- “游戏”页新增“可选运行库与字体”，按 AppID 安装、校验、撤销：VC++ 2010/2012/2013/2015–2022、D3DX9、D3DCompiler 43/47、旧版 XInput、思源黑体中日韩字体，共 9 类。组件默认不安装，先提示优先使用 Steam 游戏自带运行库；“可选”不代表 Proton 缺少组件。
- 使用 DroidDeck-Components system-libraries-v1 的 7 个预解包资产；清单内固定精确大小与 SHA-256，下载后逐项验证，DirectX 三类共用缓存。DLL 核对 PE32/PE32+ 的 machine 与目标 system32/syswow64 映射，字体核对 TTC 魔数；拒绝路径穿越、归档链接、重复和缺失成员。字体包 95184312 字节，界面确认提示约 91 MiB。不运行安装器、不依赖 wineserver，不执行远程步骤、不伪造 MSI 或 Winetricks 安装标记，不替换 DXVK/VKD3D。
- 后端虽以 root 运行，组件读取/写入通过独立 Python worker 降权为前缀属主。要求已初始化注册表、明确位数和完整系统目录；多库同 AppID、运行中游戏/Wine、不可检查 Wine 进程、符号链接系统路径均拒绝操作。不初始化空前缀、不停止进程、不改 Proton 默认模板、Steam 启动设置或存档。
- 每个组件在前缀 .armada-compat-components/ 保存恢复台账与原文件/链接/权限；写入使用临时文件和原子替换。取消、失败或中断可回滚/继续恢复。撤销先检查全部受管文件、对应注册表值和备份；发现外部后续改动则拒绝覆盖并保留备份。注册表按值合并重读后的最新 hive，保留其他程序无关编辑。
- 真实 Steam 原生下拉测试复现初版组件选择回到 VC++ 默认项：菜单会卸载 QuickAccess React 树。已将组件选择纳入现有会话状态并按 AppID 隔离，菜单旧回调、确认取消和跨页返回均保留选择与焦点；新增 1 项 Node 回归。components-ui-before-choice-fix.json 保存修复前复现。空前缀提示改为明确要求先用所选 Proton 正常启动并退出一次 Windows 游戏。
- 全套测试：135 Python + 47 Node 通过；TypeScript 检查、Rollup 构建、开发包打包通过。31 项组件单测覆盖前缀、归档、摘要、双架构、备份/注册表恢复、外部改动保护、取消、故障回滚、中断恢复、台账篡改与任务路由。
- 9 类真实组件归档均在 DroidDeck wineboot 创建的隔离 win64 前缀完成安装→校验→撤销，原文件及无关注册表项恢复；字体包完整下载通过，耗时约 216.8 秒。另经 sudo 的 root 门面实测 VC++ 2022，落盘属主仍为 uid 1001，没有 root 污染。
- 真实 Steam CDP 共 7 阶段、10 项流程检查通过：原生组件选择、取消不写入、跨页选择保留、XInput 实际安装/校验/撤销、撤销取消、字体下载量确认取消、真实 /proc 运行状态阻断、413150 未初始化前缀阻断。测试只临时移动隔离 AppID 424242 前缀到可发现的 Steam 库；恢复时核对原文件、相关注册表值、目录身份与属主，已移回缓存，实际库内测试目录已清除。没有向真实游戏前缀安装组件。
- 既有界面回归：Steam FocusNavController 14 组导航、四页 28 项滚轮/触摸/边界/焦点、4 项生命周期均通过；回归后标题/导航四页三态共 12 组真实像素断言通过。最终 games 页宽 300px、无横向溢出、内容滚动归零。系统配置、Steam 工具映射/启动参数与内存策略保持原值；配置 SHA256 为 a007f43bb4642174761faf1b8f67138814772ff204db79e8b9bd26c99cf5785d。
- 已部署开发包全部 16 个成员并重新加载本插件前后端；最终源码、ZIP 与安装目录逐字节一致。相对部署前归档，仅 main.py、README.md、dist/index.js、steam.py 有变化，新增 component_catalog.py 与 components.py。开发包 artifacts/armada-compat-dev.zip：76074 字节；SHA256：83ad0ccef26a3e60d7f934784d760217054403ee878b6367ebec795758818534，SHA256SUMS 同目录。
- 证据：components-full-tests.log、components-typecheck.log、build-components.log、package-components.log；components-smoke.py/.json 与 components-smoke-*.log、components-root-smoke.log；components-ui.mjs/.json、components-ui-*.log、components-ui-fixture.py/.json、components-installed.png、components-empty-prefix.png；components-shoulder-navigation.json/.log、components-lifecycle.json/.log、scroll-input-components-*.json、header-visibility-components.json/.metrics.json 及三态截图；deployed-components.json、components-reload.json、components-final-ui.json、components-final-report.json、components-final.png。备份：before-components-20261130-201457.zip、before-components-deploy.zip、before-components-regressions.zip。
- 验证边界：以上证明归档安装/恢复链路与真实 Steam 操作流程，不代表实际游戏兼容性或性能改善；没有运行真实游戏做兼容性回归，没有重启 Steam 做冷启动验证。输入回归为 CDP 与 Steam FocusNavController，不等于实体手柄/Android consumer 触屏端到端验证。未提供 .NET/PhysX 安装器。

## 顶部标题与导航仅悬停时绘制修复（2026-11-30）

- 已在真实 Steam QuickAccess 页面复现：旧包在鼠标移开/静止时，头部只剩背景；悬停导航按钮时恢复。四页三态截图中，旧包静止与移开共 8 组失败，悬停 4 组通过；DOM 文本、布局及计算样式始终存在。说明上一轮仅检查顶部位移为 0 的验证不足以覆盖实际绘制，本轮已补截图像素断言。
- 定位依据：保持其他结构不变，单独取消头部 z-index 能改变绘制结果，恢复 3 或改成 0 后再次消失；单独改根 overflow:hidden、头部 position:relative 或根 isolation:isolate 均无效。取消 z-index 虽恢复部分像素，截图透明度仍不完整，不作为修复。为头部设置 translateZ(0) 后，头部完整不透明且持续绘制。现象定位为 Steam/CEF 中此层叠 flex 头部的合成/重绘异常；未跟踪引擎内部，不能声称已证明具体 CEF 缺陷。
- 最小生产改动仅为 src/theme.ts 的 .ac-header 增加 transform:translateZ(0)，保持独立合成层，并添加原因注释。原 z-index:3、导航处理、Focusable 层级、固定头部与内容滚动结构保留；Content.tsx、panelNavigation.ts 与修复前备份逐字节一致。CSS 仍仅作用于 .armada-compat。
- 新增 header-visibility.mjs 与 header-visibility-check.py：四页分别截取静止、悬停当前导航项、鼠标移出三态；独立检查标题和四项导航文字的真实亮色像素、方差及头部 Alpha，防止仅 DOM 可见或部分透明也被判通过。修复部署后 12/12 通过（每次 60 个文字区域、头部不透明度均为 100%），导航/滚动/生命周期完成后再跑 12/12 仍通过。
- 实际执行通过：104 Python + 46 Node；TypeScript 检查、Rollup 构建、开发包打包；Steam FocusNavController 14 组导航；四页 28 项滚轮/触摸/边界/焦点回归；原生菜单返回、确认取消、关闭重开、肩键循环共 4 项生命周期。
- 已仅部署 dist/index.js 并通过 Decky 重新加载前端，运行样式来自正式 bundle，未残留临时探针样式。新包与旧包仅 dist/index.js 成员变化，源码/归档/安装目录共 14 个成员逐字节匹配。开发包 artifacts/armada-compat-dev.zip：61076 字节；SHA256：1820ea76c3984a8cd22af578af7fd8b1b7e3c5e1be13c2ccad02b6f4e4e460e2。
- 系统配置摘要保持 a007f43bb4642174761faf1b8f67138814772ff204db79e8b9bd26c99cf5785d；导航与生命周期检查也确认配置不变。最终页面为 games，内容滚动归零，鼠标在插件外；截图 header-fix-final.png。
- 证据：header-hover-before.zip；header-probe.json、header-probe.metrics.json 与 header-probe-*.png；header-confirm-*.png；header-visibility-{before,candidate,after,final}.json/.metrics.json 及对应三态截图；header-fix-{typecheck,tests,build,package}.log、header-fix-build.json；header-fix-shoulder-navigation.json/.log、header-fix-lifecycle.json/.log；scroll-input-header-{tools,games,logs,memory}.json、header-fix-scroll.json；deployed-header-fix.json、header-fix-reload.json、header-fix-final-state.json、header-fix-summary.json。
- 复跑：node validation/header-visibility.mjs after，然后 python3 validation/header-visibility-check.py after。临时 --candidate 模式只用于修复前的单属性验证，正式部署后的 after/final 均未使用该模式。
- 验证边界：以上为真实 Steam 页面中 CDP 鼠标/触摸注入与 FocusNavController 分发，不等于 Android consumer 实体触屏/实体手柄端到端验证；没有重启 Steam 做冷启动验证。

## L1/R1 切页与焦点归位修复（2026-11-30）

- 已复现连续输入丢页：同一轮渲染中连续三次 R1，旧实现最终仍为 games，而非 memory；直接 DOM 事件与 Steam FocusNavController 分发均能复现。原因是事件处理闭包读取旧 tab。新实现每次按键读取最新会话状态。
- 已复现关闭重开后焦点落在插件外的 Decky 按钮上，实际手柄事件因而无法进入插件。现在挂载时将外部焦点归位到当前导航项，并为当前导航项设置 preferredFocus；原生菜单/确认框返回仍恢复原控件与内部滚动位置。
- L1 上一页、R1 下一页，按可见顺序循环；在插件内的捕获阶段成对处理按下/抬起，长按及缺少 repeat 标志的重复 down 只切一次，对向同时按住不来回振荡。失焦及卸载释放按键状态，卸载移除监听。
- 切页前先把焦点移出将卸载的内容，提交后再确认目标导航项，均使用 preventScroll。根节点及内容区明确为纵向原生导航组；根节点使用 overflow:clip，内容滚动仍由 .ac-body 承担。所有样式限定在本插件内。
- 测试通过：104 Python + 46 Node（新增 11 项导航测试）、TypeScript 检查、Rollup 构建、开发包打包。
- Steam FocusNavController 完整 down/up 分发的 14 组回归全部通过：正反循环、同批次三连按、长按/重复 down、对向按住、四页底部切页及向下进入内容、方向键内部滚动、原生下拉/复选控件、事件不泄漏给外层。逐帧变化快照中顶部位移为 0、根节点 scrollTop 为 0、全部外层滚动范围为 0。
- 原生菜单卸载/返回、安装确认取消、关闭重开以及真实分发的 L1/R1 生命周期回归通过。另行确认重开后无需测试脚本手动聚焦即可直接 R1 切页。四页共 28 项滚轮、触摸、边界及焦点回归全部通过。
- 配置逐字节不变，Steam 原生兼容工具及启动参数、内存自动策略及手动状态不变。系统配置 SHA256：a007f43bb4642174761faf1b8f67138814772ff204db79e8b9bd26c99cf5785d。
- 已仅部署 dist/index.js 并热重挂前端。源码/归档/安装目录的 14 个包成员逐一匹配；包 artifacts/armada-compat-dev.zip，60996 字节，SHA256：000f93626c66456599d61738ed00c1b3cd2ec0126f4ad1e56deea003facbc4ae。
- 证据：shoulder-navigation.json/.log、shoulder-reentry-before.json、shoulder-lifecycle.log、scroll-lifecycle.json、scroll-input-shoulder-{tools,games,logs,memory}.json/.log、deployed-shoulder-fix.json、shoulder-fix-final.png；源码与原包备份 shoulder-fix-before.zip。shoulder-probe-before.json 仅为早期分散按键探针，未覆盖同批次三连按，不能当作缺陷不存在的证据。
- 验证边界：连续按键丢页与重开焦点错误已复现并修复；用户所述顶部隐藏的实体输入路径本轮未完整复现。已收紧焦点滚动及导航层级，当前真实 Steam 页面事件注入回归顶部位移为 0，但不等于 Android consumer 实体触屏/实体手柄端到端已验证。

## 固定头部与内部滚动修复（2026-11-30）

- 已复现用户截图中的整块滑动：Decky 的插件直属包装层设置 height:100%，再加顶部 padding 和前置标题，令外层仍有约 34px 滚动范围。在顶部滚轮或触摸滑动时，插件整体上移 33.5366px。
- 上一轮布局检查只验证手动设置 .ac-body.scrollTop 后的头部位置，遗漏外层滚动范围及实际输入；本轮已补齐，不能把旧检查当作滚轮/触摸链路已验证。
- 新增 fitPanelToHost 布局生命周期：仅将本插件直属的百分比高度包装层改为 auto，保持内部 .ac-body 的固定高度滚动；不修改共享滚动容器。插件卸载时恢复原 height 值与优先级，若外部已改动该属性则不覆盖。现有尺寸观察与窗口 resize 更新保留。
- 新增 7 项布局单测，合计 104 项 Python + 35 项 Node 全过；TypeScript 检查、Rollup 构建、开发打包通过。
- 真实 Steam 页面 CDP 输入回归：四页各 7 项，共 28 项通过；覆盖顶部滚轮、内容滚轮、上下边界、内容 touchStart/Move/End 序列、顶部触摸、末端控件焦点可见性。修复后外层滚动范围与滚动偏移均为 0，插件顶部位移为 0，内容滚轮前进 200px、触摸前进约 155px（以内容长度为限）。
- 原生游戏下拉与安装确认打开时，实际观察到旧包装层恢复 height:100%；返回后重新应用 auto。确认取消的内容滚动位置与 install 焦点完整保留；关闭重开插件及 LB/RB 正反循环切页时，外层保持不动。
- 只部署变化的 dist/index.js 并热重载前端，未重载后端或重启 Steam/桌面/其他服务；没有实际确认工具安装、应用游戏兼容性或改变内存设置。生命周期验证前后系统配置字节、Steam 原生设置和内存策略均一致。
- 验证边界：输入通过真实 Steam 页面的 CDP 注入，尚非 Android consumer 实体触屏或实体手柄端到端验证；本轮未做游戏运行/性能回归。

本轮证据：scroll-input-before.json/.png、scroll-input-before-games.json/.log 与顶部截图；scroll-input.mjs、scroll-input-after-{tools,games,logs,memory}.json/.log 及截图；scroll-lifecycle.mjs/.json/.log、scroll-fix-final.png；test-scroll-fix.log、typecheck-scroll-fix.log、build-scroll-fix.log、package-scroll-fix.log、deployed-scroll-fix.json、scroll-fix-final-report.json。改动前备份：scroll-fix-before.zip、scroll-fix-before-package.zip。
当前开发包：artifacts/armada-compat-dev.zip，60330 字节，14 个文件，SHA256 e7a493bf4940b6d24c0008ae4e22c6e761bc4ab69d940385c128776068bbd1c3。

## 前端整体美化（2026-11-30）

- 工具、游戏、日志、内存四页统一为深色卡片、薄荷绿主操作、SVG 图标、状态徽章与折叠详情；品牌头与四页导航固定，内容区独立滚动。样式全部限定在 .armada-compat，不修改 Steam 菜单、弹窗或其他插件的样式。
- 工具来源与版本使用 Steam 原生下拉，长版本名可换行；来源、版本、折叠状态、测速地址与任务结果收起状态在侧栏卸载后保留。安装确认取消后恢复原滚动位置与焦点。
- 游戏页新增待应用修改汇总与放弃草稿，六项设置继续走原有字段级应用/恢复契约；日志页优先显示最近 3 个日志包；内存页新增四宫格实时指标与占用进度条。后端与 RPC 契约未改。
- 测试：104 项 Python + 28 项 Node 全过，TypeScript 检查、Rollup 构建与开发打包通过。新增草稿修改汇总、放弃草稿及折叠状态跨原生菜单卸载回归。
- 真实 Steam CDP 六阶段回归通过：四页布局、原生下拉与折叠状态、安装确认取消、六项草稿与确认取消/放弃、实际应用及 Steam 原生回读、日志诊断与恢复、LB/RB 循环切页及重复/非肩键守卫。
- 最终重新挂载后复核：四页均为 300px 宽、无横向溢出、固定导航不随内容滚动；操作目标最小高度约 39px。抽查 11 项文字对比度最低 8.60:1。焦点环声明为 2px，Steam 当前 devicePixelRatio≈1.64 时回读为 1.82927px，与独立 2px 对照元素一致；终验同时校验声明、颜色、实线、焦点与像素取整范围。
- 测试后 /etc/armada/game-tweaks.json 的 JSON 与本轮基线一致，文件字节与原始配置备份一致；本轮 JSON 快照仅省略末尾换行。所选游戏原配置与 Steam 工具映射/启动参数均已恢复，恢复记录清除；内存自动策略与手动试验开关未变，未切换轻量界面设置。
- 开发包已经部署并热重载。最终源码、ZIP 与安装目录中的 14 个文件逐一字节匹配；未重启 Steam、桌面会话或其他服务。
- 验证边界：本轮为界面与设置流程回归，未验证完整游戏运行/性能、真实非 Steam 快捷方式启动、Steam 重启或实体手柄；LB/RB 使用真实 Steam 页面事件验证。

本轮证据：test-ui-refresh.log、typecheck-ui-refresh.log、build-ui-refresh.log、package-ui-refresh.log、deployed-ui-refresh.json；ui-refresh.mjs/.json 及六阶段日志；ui-refresh-final.mjs/.json/.log、ui-refresh-package-final.json、ui-refresh-system-final.json；ui-refresh-tools.png、ui-refresh-games.png、ui-refresh-logs.png、ui-refresh-memory.png，以及草稿/确认/诊断截图。改造前备份：ui-refresh-before.zip、ui-refresh-before.png。
当前开发包：artifacts/armada-compat-dev.zip，60041 字节，14 个文件，SHA256 8800f25992f4036977d4f5e985344cd84a98f22ff114e77a362651358063404d。

## 游戏快速适配与诊断归并（2026-11-30）

- “游戏”页改为真正的单游戏兼容性配置入口：Box64/FEX 的均衡、性能优先、兼容优先；WineD3D/Vulkan、Zink、WoW64；已安装 Proton 选择，跟随全局与暂停游戏覆盖。修改后显式确认应用，下次启动游戏生效；不重启或终止正在运行的游戏。
- “日志”页集中原游戏诊断及求助日志包，可以先查看工具映射、Armada 合并设置、前缀、运行库线索、诊断备注与 installscript，再生成带诊断的 ZIP。诊断与启动器使用一致的 enabled/env 合并语义。
- 与 Armada Control 共享 /etc/armada/game-tweaks.json：只合并选中 AppID 中实际改动的字段，保留全局、其他游戏及自定义项目。写入前校验游戏 revision，原子替换前再次检查原文，保留配置文件权限与属主。不共享锁的外部编辑器仍存在极短的检查/替换竞争窗口，不能声称跨程序完全事务化。
- Armada 和 Steam 均按字段登记原值，仅回退当前值仍等于本插件所写值的项目。外部后续修改会保留并列出；重复应用不把未修改的 Steam 字段重新纳入恢复范围。配置保存失败保留之前可用的备份；Steam 原生写入失败不删除恢复记录，恢复可重试，最后用 token 清除备份。
- Steam 启动包装幂等，保留原启动参数与显式工具选择；保存后通过原生接口回读校验。非 Steam 快捷方式使用专用启动选项接口。兼容性草稿、操作结果与诊断缓存保存在当前插件会话，原生菜单和确认弹窗卸载侧栏后仍可恢复选择、焦点与滚动位置。
- 测试：104 项 Python + 26 项 Node 全过；TypeScript 检查、Rollup 构建、开发打包通过。新增配置合并、恢复、外部修改保护、并发冲突、重复保存失败、过期 revision、恢复 token、Steam setter 失败/回读、快捷方式 setter 和草稿跨卸载回归。
- 真实 Steam CDP：Stardew Valley 六项下拉选择、确认取消后草稿与焦点保留、实际应用、Proton 映射原生回读、日志页诊断、实际日志 ZIP 导出、恢复原配置均通过。游戏页无横向溢出。最终源码、ZIP 和安装目录的 14 个文件逐一字节一致。
- 启动链路：实际执行已安装的 armada-game-launch 到探针子进程，分别选择 Box64/FEX；图形/Wine 环境变量和继承的 WINENTSYNC 全部匹配。生成的 Box64 RC 全局项及 FEX_APP_CONFIG 与兼容优先 profile 契约一致，文件名携带正确 AppID；探针生成文件已清理。
- 最终测试设置已通过界面恢复：/etc/armada/game-tweaks.json 的 JSON 内容与测试前完全一致，所选游戏 local={}，恢复记录清除，Steam 工具恢复为跟随默认且原启动参数不变。轻量界面与自动内存策略未改，自动策略回读仍为开启。只重载本插件前后端，未重启 Steam、会话或其他插件。
- 实际游戏日志 ZIP 包含 14 个条目（含 manifest），13 个清单条目的大小和 SHA256 逐一核验通过，包含应用时的诊断预设；只保存到本机，未上传。
- 验证边界：启动探针只证明设置进入实际启动包装器与子进程，不证明具体游戏的兼容性或性能改善；未做完整游戏运行回归、真实非 Steam 快捷方式启动、Steam 重启或实体手柄测试。

本轮证据：test-compatibility.log、typecheck-compatibility.log、build-compatibility.log、package-dev-compatibility.log、deployed-compatibility.json、compatibility-ui.mjs/.json、compatibility-launch.py/.json、compatibility-config-before.json、compatibility-final-rpc.json、compatibility-final-report.json、compatibility-final.png。
当前开发包：artifacts/armada-compat-dev.zip，54080 字节，14 个文件，SHA256 61a1990a867b8a47cb5e0693ce2f704a7bf967918bec06a81e2dc503957bca62。

## 下拉选择与弹窗状态修复（2026-11-30）
- 已在真实 Steam 中复现：原生下拉菜单和确认弹窗打开时，QuickAccess 中的插件组件树被卸载；返回后局部 React 状态重置，版本请求还会覆盖为列表第一项。
- 新增会话级 UI store 与订阅 hook。页面、已选游戏/手动 AppID、上游、每个上游的版本、每个版本的测速结果及优先下载地址、日志附带游戏选项和路径展开状态均跨侧栏卸载保留。旧组件发出的菜单/确认回调仍能更新新挂载的界面；进行中操作、错误与任务状态也保留。
- 自动选择运行中游戏仅执行一次，后续环境扫描不会覆盖手选或主动清空。版本列表重新获取时保留有效选择；仅在原版本已不在列表时安全回退。
- 原生菜单选择/取消、确认弹窗关闭后恢复原页面、操作焦点和滚动位置；等待内容加载完成再恢复，并在 Steam 自身的焦点滚动后校正位置。菜单观察器在结束或插件卸载时断开。
- 真实 Steam CDP 回归全部通过：游戏选择两项、清空、取消、日志模式与游戏保持、上游切换后版本保持、非默认 DroidDeck 上游的安装确认取消、原滚动位置与焦点恢复。实际测速后选择 gh.monlor.com，确认弹窗文案及取消返回均保留该优先地址。主动关闭侧栏确认组件卸载，再打开，来源、版本和地址全部一致。测试后已恢复自动选择下载地址，界面停在游戏页 Stardew Valley。
- 额外回归：LB/RB 正反各四次、重复事件不连跳、非肩键不拦截与焦点跟随全部通过；为 Steam 页面事件测试，尚非实体手柄测试。最终游戏页无横向溢出。
- 测试：83 项 Python + 12 项 Node 全过（本轮新增 7 项状态回归）；TypeScript 检查、Rollup 构建、开发打包通过；源码、归档及安装目录的 13 个文件逐一字节匹配。仅热重载本插件前端，未重启 Steam 或其他服务，也未为测试确认新的工具安装。
- 状态保留范围：当前插件/Steam 会话。完整重载插件或重启 Steam 会开始新的 UI 会话；本修复没有把临时选择写入系统配置。
证据：selection-focus-before-fix.json、game-dropdown-before-fix.json；ui-selection-regression.mjs/.json/.log；route-modal-after-fix.json、panel-reopen-after-fix.json、navigation-after-selection-fix.json、selection-fix-final-ui.json、selection-fix-final.png；test-selection-fix.log、typecheck-selection-fix.log、build-selection-fix.log、package-selection-fix.log、deployed-selection-fix.json、selection-fix-final-report.json。
该轮开发包：artifacts/armada-compat-dev.zip，45680 字节，13 个文件，SHA256 3db9a1a7ffc317f2392acdeccc92e229398202beb36ca748e84b01e3604c78f4。

## 导航与启动减负（2026-11-30）

- 顶部工具、游戏、日志、内存导航留在固定区，下方内容独立滚动。真实 Steam QuickAccess 中四页滚动和末端控件焦点测试全部通过，导航位置保持不变，无横向溢出。游戏页当前内容不足一屏，无需滚动。
- LB/RB 双向循环切页，长按重复事件不连跳，其他按键继续传递，切页后焦点落在对应导航。真实 Steam 页面中派发 vgp_onbuttondown，验证正反向各四次、长按去重和非肩键；另从四页内容控件派发 RB 均通过。以上为界面事件测试，尚非实体手柄按键测试。
- Steam 轻量界面启用低性能、低带宽、隐藏社区内容和减少动画。真实界面点击启用后四键均为 true；点击恢复后四键均还原为原始 false；最终再次启用，保留原值备份，支持一键恢复。设置由 Steam 自身保存。
- 自动开机整理与压力回收已在本机开启，memory-settings.json 持久化为 true，新建 Memory 实例读回 true；每 15 秒后台采样。Steam 启动后先冷却 60 秒，启动后 5 分钟内满足空闲/规模条件时整理冷匿名页，最多 64 MiB/次、间隔 60 秒、启动期总预算 256 MiB。忙碌、缺页、CPU/I/O 压力及交换空间等闸门会暂停回收。
- 实机识别到网页渲染进程 1148，有 64 MiB 合适的冷匿名地址范围。通过插件界面实际执行一次手动回收，内核接受建议范围 64 MiB、无错误；约 10 秒后 Steam PSS 1180 → 1170 MiB，观测下降 10.5 MiB。接受范围不等于释放量，PSS 变化包含 Steam 自身分配与释放，不能作为开机性能收益结论。手动试验开关已关闭；轻量界面和自动回收保持开启。
- 测试：83 项 Python + 5 项 Node 全部通过，TypeScript 检查、Rollup 构建和开发打包通过。已安装目录、源码、开发 ZIP 的 13 个文件逐一匹配；插件已在 Steam 中加载，未重启 Steam 或其他会话服务。

本轮证据：

- test-navigation-memory.log、typecheck-navigation-memory.log、build-navigation-memory.log、package-dev-navigation-memory.log；test-memory-before.log 为地址游标问题修复前失败复现。
- deployed-navigation-memory.json：13 个文件逐一核验。
- ui-navigation-scroll.json、ui-navigation-focus-scroll.json：四页滚动及焦点路径。
- ui-shoulder-events.json：LB/RB、重复事件、非肩键与焦点。
- lightweight-enabled-first.json、lightweight-restored.json、lightweight-final.json：四个 Steam 设置启用、恢复、最终启用与备份。
- ui-memory-auto-enabled.json、memory-persistence-cold-candidates.json：真实开关、磁盘持久化、新实例恢复与冷页候选。
- ui-real-reclaim-submitted.json、ui-memory-navigation-final.json、ui-memory-navigation-final.png：实际内核提交、PSS 后测、最终开关状态与界面截图。

本轮未验证：实体手柄 LB/RB 输入链路；Steam 重启后的启动整理实际触发、启动 CPU/PSS 收益及长期表现。未为验证而重启 Steam；当前已超过启动窗口，自动策略在内存充足时仅观测。

该轮开发包：artifacts/armada-compat-dev.zip，43947 字节，13 个文件，SHA256 1e680d08368eeb56ac9b68c41247e4df24c9484623d2c23a96593aedb693de3a。

## 上一轮完成（上游与工具管理）

- 上游与版本改为明确按钮选择，实测切换 CachyOS、DroidDeck、GE-Proton ARM64、Proton ARMv8.0 后仓库和归档同步变化。
- 工具检查、权限修复、安装与日志导出均在对应操作旁显示结果，移除页面顶部/底部的全局任务结果。
- 新增需确认的权限修复：只移除普通文件和目录的 others-write，跳过符号链接和特殊文件，不改文件内容、属主及 Steam 配置。
- 提供 GitHub 直连、gh.monlor.com、gh-proxy.com、ghfast.top 四路 HTTPS 测速，手动优先地址与失败回退。每路由最多读取 1 MiB，读取循环限时 8 秒，缓存 5 分钟；小流量测速不保证完整请求速度。归档摘要仍来自 GitHub 上游。
- 新增 GE-Proton ARM64 与 Proton ARMv8.0，支持系统 zstd 流式解包 .tar.zst。
- 实包验证发现并修复 VDF 注册名与左括号间有行内注释时隔离失败的问题；保留注释并隔离新工具注册名。

## 上一轮验证与证据

- tests-dev.log：60 项测试全部通过，包括路由排序/缓存/优先选择/下载和摘要失败回退、测速限量与限时、修复边界、zstd 真实解包和 VDF 注释回归。tests-registration-before.log 记录修复前的失败复现。
- typecheck-dev.log、build-dev.log、package-dev.log：TypeScript 检查、前端构建和开发包打包通过。
- ui-sources-dev.json：Steam 面板内点击切换三个其他来源，返回 CachyOS 也成功；非仅检查 props。
- ui-mirrors-dev.json、mirror-throughput-dev.json：显示测速结果与手动优先地址，monlor 和 gh-proxy 可用，ghfast 当次超时。
- dev-repair-job.json、repair-diff-dev.json、ui-repair-dev.json：实际修复 DroidDeck 的 15 个文件、880 个目录；895 个变更仅移除 others-write，属主未变，启动器及 VDF 摘要未变。修复后检查为 0 个其他用户可写项。
- dev-real-install-job.json、real-install-proof-dev.json、real-install-upstream-dev.json：经 monlor 完整下载 364210836 字节 CachyOS ARM64 归档，通过 GitHub SHA256、解包、独立注册和台账登记；原有工具保留。
- dev-real-verify-job.json、ui-real-verify-done-dev.json：重新检查新安装的 7070 个文件摘要，integrity=verified、findings=[]、world_writable_files=0。工具总数 5，插件登记 1。
- ui-real-install-done-dev.json、ui-verify-inline-dev.json、ui-logs-inline-dev.json：结果紧邻触发按钮，300 px Steam 侧栏无横向溢出。
- dev-export-final-job.json、export-manifest-final-dev.json：实际生成本机日志 ZIP，0644，12 个清单条目摘要全部匹配（连同 manifest 共 13 个 ZIP 条目）。
- ui-games-final-dev.json：AppID 570 的实际输入与诊断成功；无日志时不声称运行库齐全。
- deployed-files-dev.json、dev-final-rpc.json：源码、开发归档与已安装目录的 12 个文件一致；四个上游可读，游戏库为 0，内存回收仍默认关闭。

## 安装结果

- 工具路径：/usr/share/steam/compatibilitytools.d/armada-cachyos-cachyos-11.0-20261125-nightly-805780853
- 独立注册名：armada-cachyos-805780853
- 上游归档 SHA256：16fa968c21806195e1697a066d3a00607428639f02a8a71e16c5aeb3d55674bc
- 上一轮开发包 SHA256：586f3da425cfd2dfe31aabb777ffe20b5d6d7cf4cf2502f31e20736756dddc26

## 未验证边界

- 没有重启 Steam；重启后的新工具识别与游戏属性中的选择仍需验证。
- 本机没有已安装游戏，未做真实游戏启动、兼容性或性能回归。
- GE-Proton 与 ARMv8.0 已验证上游列表；未逐个完整安装全部上游。第三方镜像当次可用不代表持续可用。
- 尚未正式发布。
