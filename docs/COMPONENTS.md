# 可选组件与 Proton 兼容矩阵

组件按需安装，任何线索都不自动启动安装。优先让 Steam 完成游戏自带运行库。联机、反作弊、比赛环境或完整性校验保护的游戏请不要注入 DLL；插件不能判断所有反作弊机制，也不承诺不触发校验。

## 固定清单

| 组件 | 内容与限制 |
| --- | --- |
| VC++ 2010 / 2012 / 2013 | 各代核心 msvcp/msvcr；精简包不含 ATL/MFC/OpenMP 的完整集合 |
| VC++ 2015–2022 | 固定 VC14 CRT + MFC 清单，含 64 位 vcruntime140_1；UCRT 使用 Proton 自带版本，不伪造 MSI 标记 |
| D3DX9 | d3dx9_24–43；不替换 d3d9、DXVK 或 VKD3D |
| D3DCompiler 43 / 47 | 仅所选前缀内的同名辅助 DLL；不证明当前版本一定适合游戏 |
| 旧版 XInput | 1.1/1.2/1.3/9.1.0，可能影响映射；优先 Steam Input |
| 中日韩字体 | Source Han Sans，下载约 91 MiB；不强制修改全局字体映射 |

不提供 .NET、PhysX 安装器或完整 VC++ 官方安装器。未知年份 VC++、UCRT、未包含的 ATL/MFC 等线索仅建议人工核实。DLL 核对 PE32/PE32+ 与 system32/syswow64 对应架构。

## Proton 组合

| Proton | 归档/流程证据 | 游戏兼容结论 |
| --- | --- | --- |
| DroidDeck-Proton-11-14.1 | 9 类真实组件在隔离 win64 前缀完成安装→校验→撤销；UI 的 XInput 生命周期通过 | 尚无真实游戏兼容保证 |
| CachyOS ARM64 | 工具完整安装/摘要/隔离注册通过；组件格式有通用边界测试 | 组件与此 Proton 的游戏组合未验证 |
| GE-Proton ARM64 | 上游版本列表/归档筛选通过 | 组件/游戏组合未验证 |
| Proton ARMv8.0 | 上游版本列表/归档筛选通过；无 LSE CPU 适用性需自行核实 | 组件/游戏组合未验证 |
| 其他版本、非标准前缀 | 未验证 | 不自动推断兼容 |

## 安装与撤销条件

必须先用所选 Proton 正常启动并退出 Windows 游戏，让前缀完成初始化。空前缀、多个库内同 AppID、属主不明、游戏/Wine 正在运行或无法检查运行状态、系统目录为链接时均拒绝写入。插件不会初始化前缀或停止进程。

root 门面启动独立 worker 降权到前缀属主。台账和原件位于前缀 `.armada-compat-components/`，缓存位于属主 `~/.cache/armada-compat-components/`。固定资产大小和 SHA-256 必须匹配；不执行安装器、远程命令或远端 components.json 步骤。

撤销先核对全部受管文件、注册表值与备份。外部后续修改时拒绝覆盖并保留备份；不要删除台账强行恢复。不改游戏存档、默认 Proton 模板或全局 DXVK/VKD3D。切换 Proton 后应重新诊断，未解决的安装/恢复记录应先处理。

DroidDeck / GE-Proton 的记录属于历史版本与组件适配证据；当前安装与更新入口已移交 Armada Store，组件功能继续适用于符合前缀检查的已装工具。
