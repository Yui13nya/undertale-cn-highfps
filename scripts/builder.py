# Undertale CN High-FPS Builder
# Copyright (C) 2026 Contributors
# Free software under the GNU GPL version 3 or later: see LICENSE.
"""One-click builder, installer, and uninstaller for high-FPS Steam UNDERTALE v1.08
(compatible with both vanilla English and Chinese-patched data.win).

Builds a separate data_framerate.win next to data.win (never modifies original data.win).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

if sys.version_info < (3, 8):
    raise SystemExit(
        f"需要 Python 3.8 或更高版本（当前为 {sys.version_info.major}.{sys.version_info.minor}）。"
    )

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPTS_DIR)
TOOLS_DIR = os.path.join(ROOT_DIR, "tools")
WORK_DIR = os.path.join(ROOT_DIR, "work")

sys.path.insert(0, SCRIPTS_DIR)
from normalize_cn import inspect_and_normalize  # noqa: E402

UE_VERSION = "0.3.1-test"
UE_ZIP_NAME = f"UndertaleEssentials-{UE_VERSION}-src.zip"
UE_URL = f"https://github.com/PixeoGames/UndertaleEssentials/archive/refs/tags/v{UE_VERSION}.zip"

UTMT_VERSION = "0.9.2.0"
UTMT_ZIP_NAME = f"UTMT_CLI_v{UTMT_VERSION}-Windows.zip"
UTMT_URL = f"https://github.com/UnderminersTeam/UndertaleModTool/releases/download/{UTMT_VERSION}/{UTMT_ZIP_NAME}"

MOD_FILE = "data_framerate.win"
MANIFEST_FILE = "framerate_mod_installed.txt"
OPTIONS_BACKUP = "options.ini.framerate_mod_backup"
SHORTCUT_NAME = "Undertale 60FPS.lnk"


def banner(text: str):
    print("\n" + "=" * 62)
    print(f"  {text}")
    print("=" * 62)


def find_undertale_dirs() -> list:
    """Discover Steam UNDERTALE installation directories via Windows Registry & libraryfolders.vdf."""
    found = []
    if os.name != "nt":
        return found
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam_path, _ = winreg.QueryValueEx(k, "SteamPath")
        steam_path = steam_path.replace("/", "\\")
        libs = [steam_path]
        vdf = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            txt = open(vdf, encoding="utf-8", errors="ignore").read()
            for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
                p = m.group(1).replace("\\\\", "\\")
                if p not in libs:
                    libs.append(p)
        for lib in libs:
            cand = os.path.join(lib, "steamapps", "common", "Undertale")
            if os.path.isfile(os.path.join(cand, "UNDERTALE.exe")):
                found.append(cand)
    except Exception:
        pass
    return found


def is_undertale_running() -> bool:
    if os.name != "nt":
        return False
    p = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq UNDERTALE.exe", "/NH"],
        capture_output=True,
        text=True,
    )
    return "UNDERTALE.exe" in p.stdout


def get_windows_system_proxy() -> str:
    """Read Windows WinINET proxy (e.g. Clash/v2rayN 127.0.0.1:7890) so curl.exe can use it."""
    if os.name != "nt":
        return ""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        ) as k:
            enabled, _ = winreg.QueryValueEx(k, "ProxyEnable")
            if int(enabled) != 1:
                return ""
            server, _ = winreg.QueryValueEx(k, "ProxyServer")
            server = str(server).strip()
            if not server:
                return ""
            # Handle per-protocol strings like "http=127.0.0.1:7890;https=127.0.0.1:7890"
            if "=" in server:
                parts = dict(
                    kv.split("=", 1) for kv in server.split(";") if "=" in kv
                )
                server = parts.get("https") or parts.get("http") or ""
            if server and "://" not in server:
                server = "http://" + server
            return server
    except Exception:
        return ""


def download_file(url: str, dest: str, mirror: str = ""):
    final_url = f"{mirror.rstrip('/')}/{url}" if mirror else url
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    print(f"正在下载: {final_url}")
    # Try direct connection first (works cleanly with TUN mode / direct internet),
    # then fall back to Windows WinINET system proxy (e.g. Clash 127.0.0.1:7890) if needed.
    attempts = [dict(os.environ)]
    if not os.environ.get("HTTPS_PROXY") and not os.environ.get("https_proxy"):
        sys_proxy = get_windows_system_proxy()
        if sys_proxy:
            env_px = dict(os.environ)
            env_px["HTTPS_PROXY"] = sys_proxy
            env_px["HTTP_PROXY"] = sys_proxy
            attempts.append(env_px)

    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl:
        for idx, env in enumerate(attempts):
            if idx == 1:
                print(f"直连失败，尝试使用系统代理：{env.get('HTTPS_PROXY')}")
            p = subprocess.run(
                [curl, "-fL", "-4", "--http1.1", "--connect-timeout", "15", "--retry", "3", "-o", tmp, final_url],
                env=env,
            )
            if p.returncode == 0 and os.path.isfile(tmp):
                os.replace(tmp, dest)
                return
            if os.path.exists(tmp):
                os.remove(tmp)
    try:
        req = urllib.request.Request(final_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
            shutil.copyfileobj(resp, out)
        os.replace(tmp, dest)
    except Exception as exc:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise SystemExit(
            f"\n下载失败: {exc}\n"
            f"请检查网络（或使用 --mirror 参数指定 GitHub 加速前缀），也可以手动下载后放到 tools/ 目录：\n"
            f"  1) {UE_URL}\n     保存为: {os.path.join(TOOLS_DIR, UE_ZIP_NAME)}\n"
            f"  2) {UTMT_URL}\n     保存为: {os.path.join(TOOLS_DIR, UTMT_ZIP_NAME)}\n"
        )


def ensure_tools(mirror: str = "") -> tuple:
    """Ensure UndertaleEssentials source and UndertaleModCli.exe are present under tools/."""
    os.makedirs(TOOLS_DIR, exist_ok=True)

    # 1. UndertaleEssentials source
    ue_dir = os.path.join(TOOLS_DIR, f"UndertaleEssentials-{UE_VERSION}")
    if not os.path.isfile(os.path.join(ue_dir, "mod", "tools", "build.py")):
        ue_zip = os.path.join(TOOLS_DIR, UE_ZIP_NAME)
        if not os.path.isfile(ue_zip):
            download_file(UE_URL, ue_zip, mirror)
        print("正在解压 UndertaleEssentials 源码...")
        with zipfile.ZipFile(ue_zip, "r") as zf:
            zf.extractall(TOOLS_DIR)
    if not os.path.isfile(os.path.join(ue_dir, "mod", "tools", "build.py")):
        raise SystemExit(f"未能在 {ue_dir} 中找到 UndertaleEssentials/mod/tools/build.py")

    # 2. UndertaleModTool CLI 0.9.2.0
    cli_dir = os.path.join(ue_dir, "tools", "utmt_cli")
    cli_exe = os.path.join(cli_dir, "UndertaleModCli.exe")
    if not os.path.isfile(cli_exe):
        utmt_zip = os.path.join(TOOLS_DIR, UTMT_ZIP_NAME)
        if not os.path.isfile(utmt_zip):
            download_file(UTMT_URL, utmt_zip, mirror)
        print("正在解压 UndertaleModTool CLI...")
        os.makedirs(cli_dir, exist_ok=True)
        with zipfile.ZipFile(utmt_zip, "r") as zf:
            zf.extractall(cli_dir)
        # Flatten if nested in a subfolder
        if not os.path.isfile(cli_exe):
            for root, _, files in os.walk(cli_dir):
                if "UndertaleModCli.exe" in files and root != cli_dir:
                    for item in os.listdir(root):
                        shutil.move(os.path.join(root, item), os.path.join(cli_dir, item))
                    break
    if not os.path.isfile(cli_exe):
        raise SystemExit(f"未能找到 {cli_exe}")

    # 3. Patch upstream build.py copy inside tools/ to accept --allow-modded
    bp = os.path.join(ue_dir, "mod", "tools", "build.py")
    src = open(bp, encoding="utf-8").read()
    if "--allow-modded" not in src:
        old_fn = (
            "def check_setup(data_win):\n"
            "    # The usual setup mistakes, explained before the slow part starts.\n"
        )
        old_check = (
            "    digest = file_hash(data_win)\n"
            "    if digest != V108_SHA1:\n"
            "        raise SystemExit(\n"
            '            f"{data_win} isn\'t Undertale v1.08 from Steam (its SHA-1 is {digest}, expected {V108_SHA1}).\\n"\n'
            '            "If it was modded, Steam\'s \'Verify integrity of game files\' puts the original back.")\n'
        )
        new_check = (
            "    digest = file_hash(data_win)\n"
            "    if digest != V108_SHA1:\n"
            "        if allow_modded:\n"
            '            print(f"NOTE: building on modified v1.08 data.win (SHA-1 {digest})")\n'
            "        else:\n"
            "            raise SystemExit(\n"
            '                f"{data_win} isn\'t Undertale v1.08 from Steam (its SHA-1 is {digest}, expected {V108_SHA1}).\\n"\n'
            '                "If it was modded, Steam\'s \'Verify integrity of game files\' puts the original back.")\n'
        )
        if old_fn not in src or old_check not in src:
            raise SystemExit("上游 build.py 格式与预期不符，无法自动适配 --allow-modded。")
        src = src.replace(
            "def check_setup(data_win):",
            "def check_setup(data_win, allow_modded=False):",
            1,
        )
        src = src.replace(old_check, new_check, 1)
        src = src.replace(
            "ap.add_argument('--room-speed', default='60')",
            "ap.add_argument('--room-speed', default='60')\n"
            "    ap.add_argument('--allow-modded', action='store_true')",
            1,
        )
        src = src.replace(
            "check_setup(data_win)",
            "check_setup(data_win, allow_modded=a.allow_modded)",
            1,
        )
        with open(bp, "w", encoding="utf-8", newline="\n") as f:
            f.write(src)

    return ue_dir, cli_exe


def run_utmt(cli_exe: str, args: list, env_extra: dict = None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    p = subprocess.run(
        [cli_exe] + args,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env=env,
    )
    lines = [
        l for l in (p.stdout + "\n" + p.stderr).splitlines() if "[MESSAGE]" not in l and l.strip()
    ]
    for l in lines:
        print("  " + l)
    if p.returncode != 0:
        raise SystemExit(f"UndertaleModCli 执行失败（退出码 {p.returncode}）。")


def build_data_framerate(
    game_dir: str,
    out_path: str,
    battle_heal: bool = False,
    heal_vk: int = 82,
    mirror: str = "",
):
    data_win = os.path.join(game_dir, "data.win")
    if not os.path.isfile(data_win):
        raise SystemExit(f"在目录中找不到 data.win：{game_dir}")

    ue_dir, cli_exe = ensure_tools(mirror)

    stage_work = os.path.join(WORK_DIR, "stage")
    os.makedirs(stage_work, exist_ok=True)

    # Step 1: Detect & normalize legacy Chinese data.win if needed
    banner("步骤 1/4：分析 data.win 格式（自动兼容英文原版与老汉化版）")
    info = inspect_and_normalize(data_win, stage_work)
    if info["mode"] == "legacy_cn":
        st = info["stats"]
        print(
            f"检测到非标准汉化包结构：越界字库 {st['relocated_fonts']} 套"
            f"（共 {st['total_glyphs']} 字形）、追加中文文本 {st['cn_strings']} 条。"
        )
        print("正在重构为标准 GMS 1.4 结构并分离变量名冲突（如 hand/leg）...")
        cn_game_dir = os.path.join(stage_work, "cn_game")
        os.makedirs(cn_game_dir, exist_ok=True)
        clean_cn_win = os.path.join(cn_game_dir, "data.win")
        run_utmt(
            cli_exe,
            [
                "load",
                info["repacked_path"],
                "-s",
                os.path.join(SCRIPTS_DIR, "reapply_cn.csx"),
                "-o",
                clean_cn_win,
                "-f",
            ],
            env_extra={"CN_WORK_DIR": stage_work},
        )
        build_input_dir = cn_game_dir
    else:
        st = info["stats"]
        print(
            f"检测到标准格式 data.win（字库 {st['fonts']} 套 / 文本 {st['strings']} 条 / 贴图 {st['textures']} 张），直接编译。"
        )
        build_input_dir = game_dir

    # Step 2: Build UndertaleEssentials high-FPS engine onto build_input_dir/data.win
    banner("步骤 2/4：编译引擎级高帧率内核（首次约需 2 分钟）")
    raw_fps_win = os.path.join(stage_work, "data_framerate_raw.win")
    env = dict(os.environ, PYTHONUTF8="1")
    p = subprocess.run(
        [
            sys.executable,
            os.path.join(ue_dir, "mod", "tools", "build.py"),
            "--game",
            build_input_dir,
            "--out",
            raw_fps_win,
            "--allow-modded",
        ],
        cwd=ue_dir,
        env=env,
    )
    if p.returncode != 0 or not os.path.isfile(raw_fps_win):
        raise SystemExit("高帧率内核编译失败，请查看上方报错信息。")

    # Step 3: Fix Chinese terminator crashes (obj_shop3 + True Pacifist Lost Souls) + obj_shop3 guards
    banner("步骤 3/4：修复汉化版双对话框闪退与终局软锁 Bug")
    fixed_win = os.path.join(stage_work, "data_framerate_fixed.win")
    run_utmt(
        cli_exe,
        [
            "load",
            raw_fps_win,
            "-s",
            os.path.join(SCRIPTS_DIR, "fix_cn_bugs.csx"),
            "-o",
            fixed_win,
            "-f",
        ],
    )
    final_src = fixed_win

    # Step 4: Optional battle full-heal hotkey
    if battle_heal:
        banner(f"步骤 4/4：注入战斗一键回血快捷键（VK={heal_vk}，默认 R 键）")
        heal_win = os.path.join(stage_work, "data_framerate_heal.win")
        run_utmt(
            cli_exe,
            [
                "load",
                fixed_win,
                "-s",
                os.path.join(SCRIPTS_DIR, "add_battle_heal.csx"),
                "-o",
                heal_win,
                "-f",
            ],
            env_extra={"HEAL_VK": str(heal_vk)},
        )
        final_src = heal_win
    else:
        banner("步骤 4/4：跳过战斗一键回血键（保持纯净难度）")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp_out = out_path + ".tmp"
    shutil.copy2(final_src, tmp_out)
    os.replace(tmp_out, out_path)
    print(f"\n构建完成：{out_path} ({os.path.getsize(out_path):,} 字节)")


def install_into_game(game_dir: str, built_win: str):
    if is_undertale_running():
        raise SystemExit("检测到 UNDERTALE.exe 正在运行，请先关闭游戏再安装。")

    # 1. Backup saves (once, never overwrite existing backup)
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        save_dir = os.path.join(local_app, "UNDERTALE")
        save_bak = os.path.join(local_app, "UNDERTALE_backup_before_60fps")
        if os.path.isdir(save_dir) and not os.path.exists(save_bak):
            shutil.copytree(save_dir, save_bak)
            print(f"已备份你的存档到：{save_bak}")

    # 2. Place data_framerate.win next to untouched data.win
    target_win = os.path.join(game_dir, MOD_FILE)
    if os.path.abspath(built_win) != os.path.abspath(target_win):
        shutil.copy2(built_win, target_win)
    records = [MOD_FILE]

    # 3. Backup options.ini and set AlternateSyncMethod=0
    opt = os.path.join(game_dir, "options.ini")
    opt_bak = os.path.join(game_dir, OPTIONS_BACKUP)
    if os.path.isfile(opt):
        txt = open(opt, encoding="utf-8", errors="ignore").read()
        if re.search(r"(?m)^AlternateSyncMethod=1\s*$", txt):
            if not os.path.exists(opt_bak):
                shutil.copy2(opt, opt_bak)
            new_txt = re.sub(r"(?m)^AlternateSyncMethod=1", "AlternateSyncMethod=0", txt)
            with open(opt, "w", encoding="utf-8", newline="") as f:
                f.write(new_txt)
            print("已备份 options.ini 并设置 AlternateSyncMethod=0（解除刷新率锁帧）。")

    # 4. Ensure steam_appid.txt (391540) exists for direct shortcut launch
    appid = os.path.join(game_dir, "steam_appid.txt")
    if not os.path.exists(appid):
        with open(appid, "w", encoding="ascii") as f:
            f.write("391540")
        records.append("steam_appid.txt")

    # 5. Create Desktop shortcut via PowerShell
    ps_script = (
        "$desk=[Environment]::GetFolderPath('Desktop');"
        f"$lnk=Join-Path $desk '{SHORTCUT_NAME}';"
        f"$exe=Join-Path '{game_dir.replace(chr(39), chr(39)*2)}' 'UNDERTALE.exe';"
        "$sc=(New-Object -ComObject WScript.Shell).CreateShortcut($lnk);"
        "$sc.TargetPath=$exe;"
        f"$sc.Arguments='-game {MOD_FILE}';"
        f"$sc.WorkingDirectory='{game_dir.replace(chr(39), chr(39)*2)}';"
        "$sc.IconLocation=\"$exe,0\";"
        "$sc.Description='Undertale High-FPS (60/120/180+ FPS)';"
        "$sc.Save();"
        "Write-Output $lnk"
    )
    p = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
    )
    if p.returncode == 0 and p.stdout.strip():
        lnk_path = p.stdout.strip().splitlines()[-1]
        records.append(f"shortcut={lnk_path}")
        print(f"已创建桌面快捷方式：{lnk_path}")
    else:
        print("提示：未能自动创建桌面快捷方式，可在 Steam 启动选项中填入：-game data_framerate.win")

    # 6. Write uninstall manifest
    manifest = os.path.join(game_dir, MANIFEST_FILE)
    existing = []
    if os.path.isfile(manifest):
        existing = [l.strip() for l in open(manifest, encoding="utf-8") if l.strip()]
    merged = list(dict.fromkeys(existing + records))
    with open(manifest, "w", encoding="utf-8") as f:
        f.write("\n".join(merged) + "\n")


def uninstall_from_game(game_dir: str):
    if is_undertale_running():
        raise SystemExit("检测到 UNDERTALE.exe 正在运行，请先关闭游戏再卸载。")
    manifest = os.path.join(game_dir, MANIFEST_FILE)
    if not os.path.isfile(manifest):
        print(f"目录 {game_dir} 中未找到安装记录（{MANIFEST_FILE}），无需卸载。")
        return
    for line in [l.strip() for l in open(manifest, encoding="utf-8") if l.strip()]:
        if line.startswith("shortcut="):
            p = line[len("shortcut=") :]
            if os.path.isfile(p):
                os.remove(p)
                print(f"已删除桌面快捷方式：{p}")
        elif "/" not in line and "\\" not in line:
            p = os.path.join(game_dir, line)
            if os.path.isfile(p):
                os.remove(p)
                print(f"已删除：{p}")
    opt_bak = os.path.join(game_dir, OPTIONS_BACKUP)
    if os.path.isfile(opt_bak):
        shutil.move(opt_bak, os.path.join(game_dir, "options.ini"))
        print("已恢复原始 options.ini。")
    os.remove(manifest)
    print("\n卸载完成！游戏已恢复安装前状态，你的原版 data.win 和存档均完好无损。")


def prompt_game_dir() -> str:
    found = find_undertale_dirs()
    if found:
        print(f"\n自动检测到 Steam 版 Undertale 目录：\n  {found[0]}")
        ans = input("直接按回车使用该目录，或输入其他路径：").strip().strip('"')
        return found[0] if not ans else ans
    return input(
        "\n未自动找到 Undertale，请粘贴游戏根目录路径（包含 UNDERTALE.exe 和 data.win）："
    ).strip().strip('"')


def main():
    ap = argparse.ArgumentParser(
        description="UNDERTALE 简体中文兼容版 60/120/180+ FPS 引擎级高帧率一键构建工具"
    )
    ap.add_argument("--game", default="", help="Steam UNDERTALE 游戏根目录路径")
    ap.add_argument("--out", default="", help="自定义输出文件路径（默认 <game>/data_framerate.win）")
    ap.add_argument("--battle-heal", action="store_true", help="启用战斗中按 R 键一键回满血")
    ap.add_argument("--no-battle-heal", action="store_true", help="禁用战斗一键回血（跳过询问）")
    ap.add_argument("--heal-vk", type=int, default=82, help="回血键虚拟键码（默认 82 = R 键）")
    ap.add_argument("--mirror", default="", help="可选：GitHub 下载加速前缀（仅首次下载工具时使用）")
    ap.add_argument("--no-install", action="store_true", help="仅编译输出文件，不改动游戏目录或快捷方式")
    ap.add_argument("--keep-work", action="store_true", help="保留 work/ 中间缓存目录")
    ap.add_argument("--uninstall", action="store_true", help="卸载高帧率补丁并还原 options.ini")
    args = ap.parse_args()

    banner("UNDERTALE 引擎级原速高帧率构建器（兼容汉化 + 闪退修复）")
    game_dir = args.game.strip().strip('"') if args.game else prompt_game_dir()
    if not game_dir or not os.path.isfile(os.path.join(game_dir, "UNDERTALE.exe")):
        raise SystemExit(f"路径无效（未找到 UNDERTALE.exe）：{game_dir}")

    if args.uninstall:
        uninstall_from_game(game_dir)
        return

    if args.battle_heal:
        battle_heal = True
    elif args.no_battle_heal:
        battle_heal = False
    else:
        ans = input("\n是否顺便开启【战斗中按 R 键一键回满血】辅助功能？(y/N，默认不开)：").strip().lower()
        battle_heal = ans in ("y", "yes", "1")

    out_path = args.out or os.path.join(game_dir, MOD_FILE)
    build_data_framerate(
        game_dir=game_dir,
        out_path=out_path,
        battle_heal=battle_heal,
        heal_vk=args.heal_vk,
        mirror=args.mirror,
    )

    if not args.no_install:
        banner("安装到游戏目录（绝不修改原版 data.win）")
        install_into_game(game_dir, out_path)
        print("\n全部完成！请确保 Steam 正在运行，然后双击桌面上的 [Undertale 60FPS] 启动。")
        print("游戏内快捷键：F1 调整帧率(30~360/不限)与键位 | F9 开关帧率显示 | F4 切全屏")
        if battle_heal:
            print("附加功能：战斗中按 R 键一键回满血（支持常规战斗/Sans 清毒/最终战小花）")

    if not args.keep_work and os.path.isdir(WORK_DIR):
        shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
