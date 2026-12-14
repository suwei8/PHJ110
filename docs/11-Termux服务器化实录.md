# 11 · Termux 服务器化实录（SSH 24h 挂机）

> 2026-12-13 实测：在 LineageOS 20 GSI（已解锁 + Magisk root）上装 Termux，
> 配 openssh（8022 端口、密钥登录）+ Termux:Boot 开机自启 + wake-lock，
> **重启后不打开 Termux 也能直接 SSH 登录**。
>
> **2026-12-14 更新**：重刷 GSI 后 Termux 重装，uid 变为 **`u0_a185`**
> （本文中的 `u0_a183`/`192.168.1.48` 为当时快照）；外网 SSH 改走
> **Cloudflare Tunnel**（`phj110-ssh.hhwpxh.com`，Tailscale 已弃用），
> 最新部署与验证见 `docs\03` 末节与 `docs\12` 末节。

---

## 1. 安装的 APK（官方 GitHub 发布）

| 包 | 版本 | 大小 | SHA-256 |
|---|---|---|---|
| `termux-app_v0.118.3+github-debug_arm64-v8a.apk` | v0.118.3 | 35,106,607 B | `72FDB596045116BF5BA1B5BDF5B26FDDB9ACC0BD074AD9F2DA9EB0AE85E83A4E` |
| `termux-boot-app_v0.8.1+github.debug.apk` | v0.8.1 | 743,812 B | `97E6D336F05B59F7CB25E8EFA7173E0A6E665F3022B75C6D55A69B6399ECACC8` |

直链：`github.com/termux/termux-app/releases` 与 `termux-boot/releases`。
**不要用 Play 商店版**（版本停在旧版、与 GitHub 版签名机制/更新路径冲突）。

安装后首次打开 Termux 会解压 bootstrap（`files/usr/bin/pkg` 出现即完成），
必须先在解锁状态下打开一次（锁屏时启动不会跑完）。

---

## 2. 自动化执行（免手打）

Termux 是 debuggable 包，可用 `run-as com.termux` 以 app UID 执行脚本：

```powershell
adb push scripts\termux_setup.sh /data/local/tmp/termux_setup.sh
adb shell "run-as com.termux sh /data/local/tmp/termux_setup.sh"
```

脚本做的事：`pkg update && pkg install -y openssh termux-services`，
生成 host key（rsa3072/ecdsa/ed25519，openssh 包后处理自动生成），
`sshd_config` 追加 `Port 8022` + `PasswordAuthentication yes`，
写开机脚本并立即启动 sshd。

> 坑：脚本在设备端自己 `export HOME/PREFIX/TMPDIR`，否则 `run-as` 的
> 环境里这几个变量不对（`$HOME` 还是桌面端的东西，经典引号坑）。
> 传输脚本要推到 `/data/local/tmp`（`run-as` 能读），不要放 `/sdcard`
> （app 无存储权限时读不到）。

密钥登录：把电脑 `~/.ssh/id_ed25519.pub` 追加到
`files/home/.ssh/authorized_keys`（700/600），登录免密码。

实测登录：

```powershell
ssh -p 8022 -i $env:USERPROFILE\.ssh\id_ed25519 u0_a183@192.168.1.48
# -> SSH_OK, uid=10183(u0_a183), aarch64
```

当前 Wi-Fi：`Sw`，IP `192.168.1.48`（DHCP，重启不变的概率取决于路由器）。

---

## 3. 开机自启 + 防休眠

`~/.termux/boot/sshd`（Termux:Boot 开机执行 `~/.termux/boot/` 下所有可执行文件）：

```sh
#!/data/data/com.termux/files/usr/bin/sh
termux-wake-lock
sshd
```

电池优化白名单（防 Doze 把 Termux 冻掉）：

```powershell
adb shell dumpsys deviceidle whitelist +com.termux
adb shell dumpsys deviceidle whitelist +com.termux.boot
```

### 重启实测（2026-12-13）

`adb reboot` 后不打开 Termux，直接 SSH：

```
SSH_AFTER_REBOOT_OK
sshd  pid=3754 (开机早期进程)
PARTIAL_WAKE_LOCK 'termux:service-wakelock' ACQ=-29s (开机时刻自动重获)
```

> 一次重启测试中途 USB 线松脱、ADB 掉线了 6 分钟——手机本身已正常进系统，
> 重新插线即恢复。挂机部署时注意线材/接口别松动；或直连 Wi-Fi SSH 不依赖 USB。

---

## 4. 日常运维速查

```powershell
# 电脑上登录
ssh -p 8022 u0_a183@192.168.1.48

# 传文件
scp -P 8022 file.mp4 u0_a183@192.168.1.48:~/
```

```sh
# 手机 Termux 里
sshd                          # 手动启动
pkill sshd                    # 停止
termux-wake-lock              # 防休眠（查看: termux-info）
sv-enable sshd                # 用 runit 托管（可选，与 boot 脚本二选一）
```

**长期挂机建议**：

1. 路由器里给手机 MAC `12:d2:e9:ee:f2:6c` 绑固定 IP，避免 IP 变化找不到；
2. 充电时保持 80% 左右电量（电池健康设置），或边充边用（温度实测 26.5°C，低负载不烫）；
3. 不要设锁屏密码会导致开关键唤醒进不去——目前无锁屏密码，重启后_boot 脚本照样跑（实测）；
4. Termux 里要跑长期服务建议放进 `proot-distro` 的 Debian 里（apt 生态完整），
   或用 `termux-services` 的 runit 托管，崩了自动拉起。

---

## 5. 脚本

| 文件 | 作用 |
|---|---|
| `scripts\termux_setup.sh` | 装 openssh/termux-services、写 sshd 配置与 boot 脚本、启动 sshd |
