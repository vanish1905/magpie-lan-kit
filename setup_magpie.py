"""Register the Magpie LAN LAN gateway in the current user's Magpie."""
import argparse
import getpass
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys

from urllib.parse import urlsplit


def gateway(value):
    u = urlsplit(value)
    if (u.scheme not in ("http", "https") or not u.hostname or u.username is not None
            or u.path not in ("", "/") or u.query or u.fragment
            or any(c.isspace() or c == chr(92) for c in value)):
        raise RuntimeError("请输入网关根地址，如 https://gateway.example.org")
    return u, value.rstrip("/")


def find_cli():
    names = [os.getenv("MAGPIE_CLI"), shutil.which("magpie"),
             Path.home()/".local/bin/magpie", Path.home()/".local/bin/magpie.exe",
             Path("/Applications/Magpie.app/Contents/MacOS/magpie")]
    for var in ("LOCALAPPDATA", "ProgramFiles"):
        if os.getenv(var):
            root = Path(os.environ[var])
            names.extend([root/"Programs/Magpie/bin/magpie.exe", root/"Magpie/bin/magpie.exe"])
    for path in names:
        if path and Path(path).is_file():
            return str(path)
    raise RuntimeError("找不到 Magpie CLI，请将 magpie 加入 PATH 或设置 MAGPIE_CLI 为可执行文件路径。")


def issue(target):
    if not shutil.which("ssh"):
        raise RuntimeError("找不到 ssh，请安装 OpenSSH 客户端。")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", target):
        raise RuntimeError("请使用 SSH 别名或 用户名@主机。")
    label = re.sub(r"[^A-Za-z0-9_-]", "-", socket.gethostname())[:30] or "PC"
    print("正在通过 SSH 登录", target, "并为", label, "签发长期密钥。", flush=True)
    result = subprocess.run(["ssh", "-T", "-o", "ConnectTimeout=12", target,
                             "~/.local/bin/magpie-lan-issue", label],
                            stdout=subprocess.PIPE, timeout=180)
    keys = re.findall(rb"(?m)^sk-magpie-\S+", result.stdout)
    if result.returncode or len(keys) != 1:
        raise RuntimeError("SSH 登录或签发失败。普通用户可重新运行并选 2，使用管理员分配的设备密钥。")
    return keys[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh", help="SSH host alias or user@host")
    parser.add_argument("--key", action="store_true", help="Prompt for an existing device key")
    parser.add_argument("--gateway", help="Remote Magpie root URL without /v1")
    args = parser.parse_args()
    parsed, url = gateway((args.gateway or input("远端 Magpie 根地址（含 http 或 https，不带 /v1）> ")).strip())
    cli = find_cli()

    def provider(*parts, secret=None):
        return subprocess.run([cli, "provider", *parts], capture_output=True,
                              input=secret, timeout=90, env=dict(os.environ, NO_COLOR="1"))

    current = provider("show", "lan-kit")
    report = (current.stdout + current.stderr).decode(errors="replace")
    with socket.create_connection((parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)), timeout=6):
        pass
    if current.returncode == 0:
        if not re.search(re.escape(url) + r"(?:/v1)?/?(?:\s|$)", report):
            raise RuntimeError("本机 lan-kit 已指向其他地址，已保留原配置。")
        print("已接入 Magpie LAN，复用原密钥并刷新模型。")
    else:
        if "no provider" not in report.lower():
            raise RuntimeError("无法确认本机配置，请检查 magpie provider show lan-kit。")
        manual = args.key or (not args.ssh and input("回车通过 SSH 自动配置，已有设备密钥请输入 2 再回车 > ").strip() == "2")
        key = getpass.getpass("粘贴设备密钥并按回车 > ").strip().encode() if manual else issue(args.ssh or input("SSH 别名或 user@host > ").strip())
        if not re.fullmatch(rb"sk-magpie-\S+", key):
            raise RuntimeError("密钥格式不正确。")
        result = provider("add", "remote-magpie", "-", "url="+url, "id=lan-kit",
                          "name=Magpie LAN", "fallback-for-others=no", secret=key+b"\n")
        if result.returncode:
            raise RuntimeError("Magpie 导入失败。若刚签发了密钥，请管理员在网关中撤销该设备未用的密钥。")
    refreshed = provider("refresh", "lan-kit")
    if refreshed.returncode or b"ollama/qwen4:35b-a3b" not in refreshed.stdout:
        raise RuntimeError("供应商已保存，但未确认 Qwen 目录。请在 Magpie 检查 Magpie LAN 的密钥和网络。")
    print("已接入 Magpie LAN。聊天选 lan-kit/ollama/qwen4:35b-a3b，视频选 lan-kit/h3/minimax-h3。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired, EOFError) as exc:
        print("配置未完成，", exc, file=sys.stderr)
        sys.exit(1)
