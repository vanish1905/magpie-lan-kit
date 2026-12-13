# 用加入密码领取设备密钥

管理员私下提供加入地址、推理网关根地址和加入密码。自签证书还需要通过可信渠道提供完整 SHA256 证书指纹。加入服务和推理网关各有自己的端口。

## 新设备

- **自动导入**。安装 Python 和 Magpie，在 Windows 双击 `Setup-Magpie.cmd`，输入推理网关根地址，选 3，按提示输入加入地址、指纹和密码。命令行也可运行下方命令，使用受信任的证书时省略 `--fingerprint`。
- **网页领取**。访问管理员给出的 HTTPS 加入地址。自签证书须先核对指纹。输入设备名和加入密码后，立即将密钥保存到密码管理器。用 `Start.cmd` 直连或在 `Setup-Magpie.cmd` 选 2 粘贴密钥。不要重复提交表单。

```sh
python3 setup_magpie.py --gateway https://gateway.example.org --join https://join.example.org:8443 --fingerprint "$CERT_SHA256"
```

已有同地址的 `lan-kit` 会复用原密钥。30 天到期后，在网页重新领取，打开 Magpie 的供应商设置更新 Magpie LAN 密钥，再运行 `magpie provider refresh lan-kit`。直连用户按 README 清除对应的 DPAPI 记录后重新输入。加入页的 TLS 仅保护签发过程，HTTP 推理地址仅适合可信网络。

## Linux 管理员安装

在运行共享 Magpie 的用户账户下，从仓库根目录执行。需要 uv、Python 3.12、OpenSSL 和支持 `gateway-key issue`、`kinds`、`mcp`、`concurrency` 的 Magpie。确认 Magpie CLI 在 `~/.local/bin/magpie`，或在 join.env 中设置 MAGPIE_CLI 绝对路径。已有自定义签发脚本时先备份。

```sh
set -e
umask 077
app="$HOME/.local/share/magpie-join"
conf="$HOME/.config/magpie-join"
mkdir -p "$app" "$conf" ~/.local/bin ~/.config/systemd/user
uv venv --python 3.12 "$app/venv"
uv pip install --python "$app/venv/bin/python" 'flask>=3.1,<4' 'gunicorn>=23,<30'
cp -r server/templates server/join.py server/password.py "$app/"
install -m 700 server/magpie-lan-issue ~/.local/bin/
install -m 600 server/magpie-join.service ~/.config/systemd/user/
"$app/venv/bin/python" "$app/password.py"
```

输入 16 至 128 个字符的随机密码。以下示例将服务绑定到指定内网 IP，请替换为本机地址并限制防火墙来源。JOIN_ORIGIN 应与浏览器地址的协议、主机和端口一致。JOIN_GATEWAY 填实际网关根地址，不含 /v1。已有可用证书时将证书链和私钥放到对应路径，跳过生成步骤。

```sh
ip=192.168.1.20
cat > "$conf/join.env" <<EOF
JOIN_BIND=$ip:8443
JOIN_ORIGIN=https://$ip:8443
JOIN_GATEWAY=http://$ip:3425
EOF
openssl req -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -x509 -days 365 \
  -subj /CN=magpie-join -addext "subjectAltName=IP:$ip" \
  -keyout "$conf/server.key" -out "$conf/server.crt"
openssl x509 -in "$conf/server.crt" -noout -fingerprint -sha256
systemctl --user daemon-reload
systemctl --user enable --now magpie-join.service
journalctl --user -u magpie-join.service -n 15
```

## 运维

- 每次成功提交都会发一枚新密钥，设备名仅用于识别。每枚只允许 Qwen4 和 H3，禁用 MCP，并发为 2。持有加入密码的人可多次领取。单进程内每 10 分钟每个来源 IP 最多提交 6 次，全局最多 60 次，重启后计数清空。
- 轮换密码时重新执行 `"$app/venv/bin/python" "$app/password.py"`，然后执行 `systemctl --user restart magpie-join.service`。更换证书后也要重启并重新分发指纹。
- 停止新加入可运行 `systemctl --user disable --now magpie-join.service`。停用或换密码不影响已签发密钥。用 `magpie gateway-key list` 核对 LAN 设备，按 ID 用 `magpie gateway-key remove <ID>` 撤销。导入失败或连接中断时检查是否有未使用的密钥。
