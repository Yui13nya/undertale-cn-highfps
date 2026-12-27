# 技术实现与兼容原理说明

本文档记录本工具如何让只支持英文原版的 [PixeoGames/UndertaleEssentials](https://github.com/PixeoGames/UndertaleEssentials) 无损运行在 2019 贴吧版等非标准中文 `data.win` 之上，以及如何排查并修复老汉化补丁隐藏的闪退 Bug。

---

## 一、为什么不直接用小黄鸭（Lossless Scaling）或驱动补帧？

1. **驱动层补帧（如 NVIDIA Smooth Motion）不支持**：`UNDERTALE.exe` 是 32 位 DirectX 9 老程序，而 NVIDIA Smooth Motion 仅支持 64 位 DX11/DX12/Vulkan。
2. **光流画面补帧对像素画不友好**：外部捕获软件没有游戏内部坐标，只能靠像素光流猜中间帧，容易在细小弹幕、文字框和像素边缘产生扭曲和鬼影，同时带来较高的捕获与插帧延迟。
3. **引擎级坐标插帧（UndertaleEssentials）**：
   - 将 GameMaker 房间帧率提升到 60/120/180/360+ FPS，但给所有逻辑事件（`Step` / `Alarm` / `Collision` / `Keyboard`）加上门控，确保逻辑仍严格按 **30 ticks/s** 原速推进；
   - 在相邻两个逻辑刻之间的“插帧（throwaway frame）”上，直接按真实时间比例插值所有实例（角色、红心、弹幕）和镜头坐标；
   - 通过 AST 静态分析在所有 `Draw` 事件写入前插入状态屏障，插帧绘制结束后自动回滚所有绘制期副作用。

---

## 二、2019 老汉化包 `data.win` 的 4 个二进制兼容坑与无损解法

早期民间汉化补丁在打包时没有重算整个 IFF `FORM` 的全局指针，而是采用了“文件尾部硬追加”策略，导致 `UndertaleModTool` 加载直接报错：

1. **字库指针越界 (`FONT`)**
   - 6 套中文字库（`fnt_main`、`fnt_maintext`、`fnt_plain`、`fnt_plainbig`、`fnt_comicsans`、`fnt_papyrus`，共 13,884 字形）及其 `TPAG` 结构体被写在了 `STRG` 块末尾，使 `FONT` 指针表跳出 `FONT` 块区间。
   - **解法（`scripts/normalize_cn.py`）**：动态扫描 `FONT` 块内仍然完好保留的原始顺序字库偏移，先把 6 套中文字库与字形完整提取为 JSON，再恢复原块内指针供 UTMT 正常加载。
2. **纹理页索引偏差与对齐破坏 (`TXTR` / `TPAG`)**
   - 6 张新增 4096px 中文字库 PNG 未按 128 字节对齐，且追加 `TPAG` 里的 `TexturePageId` 相对 0-based `TXTR` 数组存在 +1 偏移（写成了 27..32 而实际纹理为 `TXTR[26..31]`）。
   - **解法**：利用 `TXTR` 与 `AUDO` 位于文件最末尾且无前置块持有其绝对偏移的特性，动态解析 PNG `IEND` 重排为 128 字节对齐，并按贴图尺寸自动匹配正确的 `TXTR` 索引。
3. **字符串尾部追加与前缀长度错误 (`STRG` / `AUDO`)**
   - 14,001 条中文文本被追加在 `AUDO` 末尾，且部分字符串前 4 字节写的是字符数而非 UTF-8 字节数。
   - **解法**：按 `\x00` 终止符无损提取全部 UTF-8 中文文本并截断 `AUDO` 尾部，恢复 `STRG` 原始顺序指针；在 UTMT 重写阶段自动修正为标准 UTF-8 字节长度。
4. **变量名与对话文本共享字符串槽冲突 (`VARI` vs `STRG`)**
   - GameMaker 会对 `STRG` 里的相同字符串去重。老汉化补丁直接覆盖字符串内容时，把恰好与变量名同名的 `"hand"` 和 `"leg"` 一起改成了 `"手 "` 和 `"腿 "`，导致反编译 GML 出现 `腿 = 0;` 语法错误。
   - **解法（`scripts/reapply_cn.csx`）**：回填中文前遍历所有 `Variables` / `Functions` / 资源对象名称，凡与待翻译字符串共享对象的标识符，先分离出独立的英文 `UndertaleString` 并更新 `NameStringID`，再写入中文对话。

---

## 三、全库扫描发现的 14 处汉化结束符闪退 / 软锁修复（`scripts/fix_cn_bugs.csx`）

《UNDERTALE》对话框对象 `OBJ_WRITER` 依赖文本末尾特殊控制符决定生命周期：
- `/*`：打完字后停留在 `halt != 0` 状态，保持对话框存活，等待外部控制脚本统一销毁；
- `/%%`：玩家按确认键后 `OBJ_WRITER` **立即自毁**。

利用游戏自带且未被汉化修改的官方日文文本库 `gml_Script_textdata_ja` 对全游戏 16,442 条文本做逐条结束符比对，发现 2019 汉化包把 **14 条独立文本的 `/*` 误写成了 `/%%`**：
- **布莱蒂 & 凯蒂商店（`obj_shop3`）共 13 条**（`obj_shop3_685`, `710`, `713`, `831`, `860`, `863`, `882`, `887`, `899`, `902`, `992`, `995`, `2196`）：双人同屏对话时 `OBJ_WRITER` 提前自毁，导致 `obj_shop3` 读取 `brattywriter.halt` / `cattywriter.halt` 直接抛出 `FATAL ERROR: Unable to find any instance` 闪退。
- **真和平线终局失落灵魂（`obj_ripoff_toriel_665`）1 条**：羊妈/羊爸双气泡同时出现时提前关闭对话框导致剧情卡死（软锁）。

`fix_cn_bugs.csx` 会自动跳过与其他场景共用的字符串（如 `obj_shop1_265`），精准修回这 14 条独立文本的 `/*`，并给 `obj_shop3_Draw_0` 中 7 处未判空的 writer 属性访问补上 `instance_exists(...)` 防护。
