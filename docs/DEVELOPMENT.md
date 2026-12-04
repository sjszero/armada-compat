# 开发、门禁与交付

## 仓库结构

| 路径 | 用途 |
| --- | --- |
| `src/` | React / TypeScript 前端及 Steam 接口适配 |
| `main.py`、`py_modules/armada_compat/` | Decky 后端入口与 Python 标准库实现 |
| `tests/` | 可在软件门禁执行的 Python / Node 测试 |
| `scripts/` | 门禁、安装、打包和包内容校验 |
| `.github/workflows/ci.yml` | GitHub Actions 软件门禁入口 |
| `docs/`、`docs/images/` | 使用与维护说明、已整理的四页界面截图 |
| `validation/README.md`、`validation/STATUS.md` | 验证材料约定及人工摘要 |
| `node_modules/`、`dist/`、`artifacts/`、检查缓存 | 本机生成并由 Git 忽略 |

仓库包含 `package-lock.json`，使用 `npm ci --ignore-scripts` 安装固定依赖。干净检出后执行下述软件门禁即可生成前端与正式包，不需要复制维护机的 `validation/` 日志、报告、临时脚本或旧包。Git 不包含依赖目录、发布 ZIP 或设备原始材料。

`.gitattributes` 统一文本换行并将文档图片声明为二进制；`.gitignore` 为验证目录使用明确的两份 Markdown 允许列表，后端 `py_modules/armada_compat/validation.py` 仍属于源码。

## 软件门禁

使用 Node 22+、Python 3.11+：

```sh
npm ci --ignore-scripts
npm run check
```

`check` 顺序执行 typecheck、全部 Python/Node 测试、安装脚本 AST 审计与非 root 执行拒绝、`npm audit --audit-level=moderate`、Rollup 构建、打包和内容验证。后端仅使用 Python 标准库及包内模块；新增运行时依赖会被拒绝。记录位于 `.test-cache/release-checks.json`。

`.github/workflows/ci.yml` 使用 ubuntu-24.04、Node 22 和 Python 3.12，运行同一门禁。仓库已接入 Git 并提供该 workflow；尚无 GitHub hosted 成功运行记录，不能把本地通过称为云端 CI 通过。

构建依赖 override 将 `@rollup/plugin-commonjs` 固定为 29.0.3，移除旧 glob/minimatch 漏洞链。依赖升级后重新执行完整门禁。

## Decky API 版本

`plugin.json.api_version: 1` 选择 Decky 插件清单的后端加载协议。前端构建产物中的 `API_VERSION = 2` 来自固定依赖 `@decky/api@1.1.3`，选择前端 loader 连接协议；两者是独立的版本号，无需改成相同数字。SDK 先调用 `connect(2, name)`；若 loader 拒绝，会尝试 `connect(1, name)` 并在浏览器控制台输出回退/版本警告。回退不代表其他 loader 版本已经受支持。

容器分支 `ds` 的 Decky `v3.3.1-pre1` 已通过真实后端 RPC 与前端加载/重挂载回归；原生 `main` 尚未完成目标 loader 的部署回归。升级 Decky 或 SDK 时，重新检查实际连接版本、浏览器控制台警告及 RPC/UI 回归；仅查 `plugin_loader` 的系统日志不能排除前端版本警告。

## 包与安装

本分支正式包为 `artifacts/armada-compat-v0.0.2.zip`，同目录生成 `SHA256SUMS`。`build-manifest.json` 记录 schema 1、`build_state=release`、版本、目标平台及逐文件 SHA256。只包含允许列表内代码、更新记录、说明和文档截图；不包含 validation、测试缓存、node_modules 或设备原始日志。ZIP 使用固定时间戳与文件权限，相同内容可重复得到相同摘要。

```sh
npm run package:release
npm run verify:package
```

校验拒绝重复/损坏 ZIP、绝对或穿越路径、链接条目、超大成员、意外文件、清单不符和相对当前源码过期的包。改 README、安装器或 docs 后必须重打包。

原生运行系统通过 Decky 安装 ZIP；镜像构建用 `scripts/install.py` 需要 root，默认预置到 `/usr/share/decky-plugins`，拒绝覆盖已有插件。不要在运行中的 bootc 系统向只读 `/usr` 安装。原维护机保留的已有目标开发更新脚本为 `validation/deploy-compatibility.py`（本机材料，由 Git 忽略，新克隆不包含）：需显式 sudo，先验证源码/包清单，持目录 fd 无链接逐文件替换，最后写 main.py，校验每个部署成员。它只面向 `ds` 维护机的既有目标，不用于原生 `main` 部署；整批更新没有全目录事务或自动回滚，先保留旧包并在没有任务时执行。

只通过 Decky 重载 Armada Compat。不要自动重启 Steam、桌面、其他插件或音频服务。记录重载 RPC 超时与后端实际加载状态；不能仅凭包装器返回码判定成功。

## 真机回归

在目标设备执行真实 RPC/UI、精简/完整导出及权限/哈希检查、设置启用/恢复、PAGEOUT 有权与无权样本，以及导航/滚动/像素回归。既有真机测试脚本和原始报告保留在原维护机的 `validation/`，由 Git 忽略且不随包交付；新克隆不能直接运行这些本机脚本。权限失败的 UI 证据必须注明独立进程与快照回放，不能伪称生产后端实际失去权限。

硬件证据按设备/内核/Steam build 记录，软件门禁不能替代。v0.0.2 按正式版本交付；游戏、实体输入、冷启动及原生部署的未验证项继续列在[支持矩阵](SUPPORT.md)与 `validation/STATUS.md`，正式版本号不将这些项目标记为通过。