# Magpie LAN Kit

在一台电脑上运行 [Magpie](https://github.com/yetone/magpie) 网关，让局域网里的其他电脑使用同一套聊天和视频模型。Windows 用户可以双击启动，也可以将远程网关注册到自己的 Magpie。

这是独立的社区工具。请先在服务器配置好模型和网关共享。仓库只提供接入工具，不包含模型权重、推理服务或设备密钥。

## 选一种接入方式

| 你有什么 | 第一次使用 | 以后使用 |
| --- | --- | --- |
| 管理员提供的加入密码 | 打开 [HTTPS 加入页](server/JOIN.md) 领取 30 天密钥，或运行 `Setup-Magpie.cmd` 选 3 自动导入 | 到期后在网页重新领取并更新密钥 |
| Windows 和设备密钥 | 解压后双击 `Start.cmd`，输入网关根地址和密钥 | 双击同一文件，输入相同地址 |
| Magpie CLI、Python 3.8+ 和设备密钥 | 双击 `Setup-Magpie.cmd`，输入地址，选 2 | 在 Magpie 中选择 Magpie LAN |
| Magpie CLI、Python 3.8+ 和管理员 SSH 权限 | 先安装下方签发脚本，再运行配置程序并选择 SSH | 在 Magpie 中选择 Magpie LAN |

网关地址形如 `https://gateway.example.org` 或 `http://server.example.org:3425`，不要加 `/v1`。请使用自己的地址。HTTP 会明文传输密钥和内容，只适合可信网络。SSH 仅用于签发，推理请求直接连接网关。

### Windows 聊天与视频

直连模式通过 Windows DPAPI 为当前账户按网关地址加密保存密钥。删除 `%LOCALAPPDATA%\MagpieLAN` 内对应的 `.dpapi` 文件可在下次连接时重新输入。服务器上的密钥需另行撤销。

已配置本机 Magpie 的用户也可以双击 `Start-Magpie.cmd`，它使用 `127.0.0.1:3425` 和本机默认认证方式。菜单中按 1 聊天，按 2 提交短片，按 3 使用原网关返回的任务 ID 继续下载。视频保存到用户“视频”目录下的 MagpieLAN 文件夹。

### 命令行接入

在 Windows、macOS 或 Linux 上运行 Python 脚本即可配置 Magpie。使用已有的设备密钥时，程序会隐藏输入。

```sh
python3 setup_magpie.py --gateway https://gateway.example.org --key
```

管理员也可通过已有的 SSH 别名签发新密钥。

```sh
python3 setup_magpie.py --gateway https://gateway.example.org --ssh gpu-server
```

Windows 可将 `python3` 换成 `py -3`。找不到 Magpie CLI 时，将环境变量 `MAGPIE_CLI` 设为其完整路径。已有的 `lan-kit` 供应商指向同一地址时会复用密钥并刷新目录，换密钥请在 Magpie 里更新。脚本不会切换 Agent 的默认模型。

## 管理员可选配置

在 Linux 服务器的 Magpie 管理账户下，从仓库根目录安装。Python 脚本只依赖标准库。

```sh
mkdir -p ~/.local/bin
install -m 700 server/magpie-lan-issue ~/.local/bin/magpie-lan-issue
```

仅在自己管理的设备上使用管理员 SSH 登录。普通使用者可由管理员运行 `~/.local/bin/magpie-lan-issue laptop` 后私下分发输出的密钥。该命令会打印完整密钥，请避免记录终端输出。

SSH 默认签发长期密钥。[自助加入服务](server/JOIN.md) 签发 30 天密钥，普通用户无需 SSH。两种方式都限制为下表两个模型，每枚密钥并发上限为 2。管理员用 `magpie gateway-key list` 查看设备名和 ID，用 `magpie gateway-key remove <ID>` 撤销。签发分多步执行，若进程被中断，请检查有无尚未应用模型限制的 LAN 密钥并撤销。

## 模型与接口

| 用途 | 远端模型 ID | 本机 Magpie 模型 ID |
| --- | --- | --- |
| 聊天 | `ollama/qwen4:35b-a3b` | `lan-kit/ollama/qwen4:35b-a3b` |
| 视频 | `h3/minimax-h3` | `lan-kit/h3/minimax-h3` |

聊天使用 Chat Completions。视频要求网关支持 JSON 格式的异步 `POST /v1/videos`、状态查询及 MP4 下载，并能转发 H3 的扩展参数。默认短片为 448×256、29 帧、2 步预览。直接提供 multipart 接口的推理服务需要另配适配层。

如使用其他模型，请同步修改 `server/magpie-lan-issue` 的 MODELS、`MagpieLAN.ps1` 的模型名与请求参数，以及 `setup_magpie.py` 的目录检查与提示。

## 许可

本工具采用 [MIT](LICENSE) 许可。Magpie 和各模型遵循各自的许可。
