# 与 Armada 上游的功能分工

本轮对照 `armada-os/armada` 提交 `2e415a6`。这里只记录该源码版本提供的能力；发行版可能使用更旧版本或本地补丁，不能据此认定运行中的上游插件已经更新。

| 能力 | 管理入口 | Compat 的处理 |
| --- | --- | --- |
| 单游戏 FEX / 容器 Box64 预设、覆盖开关、环境变量和图形选项 | Armada Control 的“兼容性”页 | 移除新配置编辑器及写入 RPC；日志页继续只读展示配置 |
| 单游戏 Proton 选择、Steam 启动包装器与默认策略 | Armada Control；Steam 游戏属性 | 移除工具选择与包装器生成，仅保留旧备份恢复所需的 Steam 接口 |
| Armada Proton、DroidDeck、GE-Proton 安装与更新 | Armada Store 的 Proton 分类 | DroidDeck / GE-Proton 移出下载白名单；不重复引入 Armada Proton 安装 |
| CachyOS、Proton ARMv8.0 | Compat 的“工具”页 | 上述 Store 目录未提供，保留版本筛选、测速、摘要校验与独立安装 |
| 本机工具结构、权限与历史台账 | Compat 的“工具”页 | 检查所有发现的工具，包含 Store 安装和旧版 Compat 安装的工具 |
| 9 类可撤销运行库与字体 | Compat 的“组件”页 | 保留；诊断线索仍可定位到对应游戏组件 |
| 游戏依赖线索、精简/完整本机诊断包 | Compat 的“日志”页 | 保留；上游睡眠日志的范围不同 |
| Steam PSS/CPU、轻量界面、实验性回收 | Compat 的“内存”页 | 保留；上游低功耗下载与系统电源管理的范围不同 |

## 对照依据

- [Armada Control 游戏设置](https://github.com/armada-os/armada/blob/2e415a6/decky/armada-control/src/tabs/Compatibility.tsx)：单游戏/默认配置、FEX 预设、自定义环境变量和 Proton 选择。
- [Steam 策略与启动包装器](https://github.com/armada-os/armada/blob/2e415a6/decky/armada-control/src/lib/steamCompat.ts)、[游戏设置事务](https://github.com/armada-os/armada/blob/2e415a6/decky/armada-control/src/lib/gameSettings.ts)：默认工具、按游戏覆盖、Steam 原生接口及包装器接入。
- [Armada Store 目录](https://github.com/armada-os/armada/blob/2e415a6/decky/armada-store/catalog-v1.json)：`armada-proton`、`droiddeck-proton`、`ge-proton` 三个 Proton 条目。
- 容器发行版的 `scripts/armada/port-fex-to-box64.py` 已将 Control 的转译契约适配为 Box64；Compat 无需再维护一套容器编辑器。原生 FEX 与容器 Box64 的设置继续由各自系统的 Control 管理。

## 从 v0.0.1 升级

不会自动改写或删除游戏配置、启动参数、已装工具及台账。现有游戏设置继续生效，后续编辑移交 Armada Control。如果当前游戏在 `game-compatibility.json` 中有旧版备份，“组件”页会显示折叠的旧版恢复入口；没有备份则不显示。

恢复沿用逐字段比较：仅恢复当前值仍等于旧版插件写入值的字段，保留其他程序改过的值；FEX、Box64 与旧版 Steam 备份格式均可读取。Steam 写入失败时保留恢复记录，可重试；成功回读后才清除对应备份。插件没有新的游戏设置写入入口，也不接管 Control 的新配置。

DroidDeck / GE-Proton 的旧目录和 receipt 继续参与本机扫描与摘要核对。移出下载白名单后，旧来源的版本查询、安装和测速请求会被拒绝；新的安装与更新请使用 Store。

## 分支与发布

`main` 保持原生 Steam 用户发现与 `/var/lib/armada-compat-tools` 注册流程；`ds` 保持容器 Steam 路径与系统工具目录。收敛的前端、恢复逻辑和来源白名单在两个分支一致。

v0.0.2 在两个分支同步交付正式包：原生 `armada-compat-v0.0.2.zip`，容器 `armada-compat-ds-v0.0.2.zip`；清单包含版本、目标与摘要。镜像构建器应固定 `ds` 的正式提交及容器 ZIP 摘要，不能混装原生包。软件门禁、运行验证及未覆盖范围见 `validation/STATUS.md`，旧截图只作为历史记录。
