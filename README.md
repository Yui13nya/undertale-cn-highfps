# UNDERTALE 引擎级原速 60/120/180+ FPS 构建器（汉化兼容 + 老汉化闪退修复）

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078d4.svg)](#运行环境)
[![Game: Steam v1.08](https://img.shields.io/badge/UNDERTALE-Steam%20v1.08-red.svg)](#运行环境)

> **本仓库不包含任何《UNDERTALE》版权文件**（无 `data.win`、贴图、音频或汉化文本）。你必须拥有 Steam 正版游戏，工具仅在本地读取你的 `data.win` 并生成独立的 `data_framerate.win`。

基于开源项目 **[PixeoGames/UndertaleEssentials](https://github.com/PixeoGames/UndertaleEssentials)**（GPL-3.0）打造的中文玩家友好型一键构建工具：

- **真·引擎级原速高帧率（60 / 120 / 180 / 最高 360+ FPS）**：逻辑严格保持原版 30 ticks/s（弹幕、移速、剧情完全 1.0x 原速不变），渲染层直接在 GameMaker 引擎内对角色、红心、弹幕、镜头做坐标插帧并回滚绘制副作用——**免费、无小黄鸭/光流补帧鬼影、低延迟**。
- **无损兼容国内老汉化补丁（如 2019 贴吧 v1.08 汉化版）**：原版 `UndertaleEssentials` 只认英文正版 `data.win`；本工具自动识别并修复老汉化补丁的非标准二进制结构，**100% 保留你已装好的中文字库与全部中文对话**（同时也完全支持纯英文正版和现代 UMT 汉化版）。
- **顺手修复老汉化包 14 处致命闪退 / 软锁 Bug**：自动比对官方原版文本结束符，修复 2019 汉化包在**布莱蒂 & 凯蒂商店（`room_shop3`）的 13 处 `Code Error` 必现闪退**以及**真和平线终局 Boss 失落灵魂的 1 处软锁 Bug**，并给 `obj_shop3` 补上空实例防护。
- **更多实用特性**：
  - 修复 Windows 10/11 下高音 BGM 断续的老 Bug（1ms 高精度定时器修复）；
  - 支持 **WASD + J/K/L** 键位（可在游戏内 `F1` 自定义，原方向键与 Z/X/C 照常可用）；
  - **可选辅助开关**：安装时可自由选择是否开启 **战斗中按 `R` 键一键回满血**（兼容全常规战斗、清 Sans 剧毒 KR 及最终战 Photoshop 小花，默认关闭，手残党按需开启）；
  - **零侵入、可随时卸载**：绝不改动你的原版 `data.win`，自动备份存档与 `options.ini`。

---

## 运行环境

- **Windows 10 / 11**
- **Steam 正版《UNDERTALE》v1.08**（英文原版或已打好 v1.08 汉化补丁均可）
- **Python 3.8+**（仅依赖标准库，无需 `pip install` 任何第三方包）

---

## 一键安装步骤

1. 点击本仓库右上角 **Code → Download ZIP** 下载并解压（路径尽量不要含奇怪特殊符号）。
2. 关闭正在运行的《UNDERTALE》。
3. 双击运行 **`一键安装.bat`**。
4. 按提示确认自动检测到的 Steam 游戏目录，并选择是否开启“战斗 `R` 键回满血”。
5. 等待约 **2 分钟**（首次运行会自动下载开源的 `UndertaleEssentials` 源码与 `UndertaleModTool CLI`，然后反编译并构建 `data_framerate.win`）。
6. 完成后确保 Steam 在后台运行，直接双击桌面上的 **`Undertale 60FPS`** 快捷方式开玩！

> **想直接从 Steam 点“开始游戏”启动高帧率版？**
> 在 Steam 库中右键 `Undertale` → 属性 → 通用 → 启动选项填入：`-game data_framerate.win`

### 网络下载慢 / 离线使用说明
如果直接从 GitHub 下载构建工具较慢，可以用命令行加代理前缀：
```bat
一键安装.bat --mirror https://你的GitHub加速前缀
```
或者手动下载以下两个官方压缩包放进本项目的 `tools/` 文件夹后，再双击 `一键安装.bat`（无需联网）：
- `https://github.com/PixeoGames/UndertaleEssentials/archive/refs/tags/v0.3.1-test.zip` → 重命名为 `UndertaleEssentials-0.3.1-test-src.zip`
- `https://github.com/UnderminersTeam/UndertaleModTool/releases/download/0.9.2.0/UTMT_CLI_v0.9.2.0-Windows.zip` → 保持原文件名

---

## 游戏内快捷键

| 按键 | 功能 |
|---|---|
| **`F1`** | 打开高帧率设置菜单（自动暂停）：调整帧率上限（30 ~ 360 / Unlimited）、开关垂直同步、开关插帧、自定义 WASD+JKL 键位 |
| **`F9`** | 显示 / 隐藏左上角实时 FPS 帧率计数器 |
| **`F4`** / **`Alt+Enter`** | 切换全屏 / 窗口模式（笔记本若触发功能键请配合 `Fn`） |
| **`WASD` + `J/K/L`** | 额外移动与确认/取消/菜单键（原方向键 + Z/X/C 照旧可用） |
| **`R`**（仅安装时勾选开启） | 战斗中一键回满血（清除 Sans 紫血剧毒 KR，并兼容 Photoshop 小花战） |

---

## 卸载与还原

双击 **`一键卸载.bat`** 即可自动删除 `data_framerate.win`、桌面快捷方式，并恢复原始 `options.ini`。
你的原版 `data.win` 从未被修改，游戏存档也会在首次安装时自动备份至 `%LOCALAPPDATA%\UNDERTALE_backup_before_60fps`。

---

## 已知限制与免责声明

- 上游高帧率内核 `UndertaleEssentials` 目前处于 **早期测试阶段（`v0.3.1-test`）**，虽然大部分流程表现稳定，但中后期极少数复杂演出仍可能偶发未知问题。**推进关键剧情前请留意备份 `%LOCALAPPDATA%\UNDERTALE` 存档！**
- 极少数自定义绘制特效或对话框移动仍按 30 帧步进；插帧机制会引入约 1 帧渲染延迟（180 FPS 下仅 ~5.5ms，远低于外部光流补帧）。
- 底层技术原理解析请参阅 [docs/TECHNICAL.md](docs/TECHNICAL.md)。

---

## 开源致谢与协议 (Credits & License)

- **[PixeoGames / UndertaleEssentials](https://github.com/PixeoGames/UndertaleEssentials)** (GPL-3.0) — 引擎级原速高帧率插帧核心、AST 代码转换器、设置菜单与 Windows 1ms 定时器音频修复。
- **[UnderminersTeam / UndertaleModTool](https://github.com/UnderminersTeam/UndertaleModTool)** (GPL-3.0) — GameMaker `data.win` 反编译与重封包 CLI 工具。
- **《UNDERTALE》中文民间汉化社区** — 经典汉化文本与字库。
- *UNDERTALE* 是 Toby Fox 的注册商标。本项目为非商业开源工具，依据 **GNU General Public License v3.0 (GPL-3.0)** 协议发布，详见 [LICENSE](LICENSE)。

---

## English Summary

A GPL-3.0 local builder & compatibility wrapper around **[PixeoGames/UndertaleEssentials](https://github.com/PixeoGames/UndertaleEssentials)** for Steam *UNDERTALE* v1.08 on Windows. In addition to supporting vanilla English `data.win`, it automatically normalizes legacy binary-appended Simplified Chinese `data.win` patches (relocated `FONT`/`TPAG`, appended `STRG`/`AUDO`, unaligned `TXTR`, and shared identifier collisions like `hand`/`leg`), automatically fixes 14 broken `/%%` -> `/*` dialogue terminators (preventing crashes in Bratty & Catty's shop `obj_shop3` and the True Pacifist Lost Souls softlock), and optionally adds an accessibility battle full-heal hotkey (`R`). No copyrighted game files are included.
