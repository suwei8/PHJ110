# 12 · Termux 扩展实录（Devin / OpenCode / Tailscale / v2rayNG）

> 2026-12-13 实测：在 `docs\11` 的 Termux（openssh）基础上，装齐
> **Devin CLI、OpenCode、Tailscale、v2rayNG**，重启后全部自启可用。
> 节点链接、Tailscale 授权链接、SOCKS5 密码等凭据**不在本仓库记录**。
>
> **2026-12-14 更新**：重刷 GSI 后 **Tailscale 已弃用**（Android App 占
> VPN 槽位与 v2rayNG 冲突 + OAuth 登录不便），外网 SSH 改走
> **Cloudflare Tunnel**（`cloudflared` userspace，见本文末节与 `docs\03` 末节）。
> Termux uid 变为 `u0_a185`；**Devin / OpenCode 已于 12-14 重装**并恢复
> `su` 环境可用（持久化方式改了，见末节）。

---

## 1. 总览

| 组件 | 版本 | 来源 | 结果 |
|---|---|---|---|
| Devin CLI | `3000.17.16 (fd34b432f577)` | npm `devin` 的 linux-arm64 静态二进制 | ✅ `devin --version` / `version` / `--help` |
| OpenCode | `1.17.9` | `guysoft/opencode-termux` 的 `.deb`（native bionic） | ✅ `opencode --version` |
| Tailscale | `1.106.5-dev20261124` | `bropines/tailscale-termux-cli` 的 `.deb`（patched，userspace） | ❌ **已弃用（12-14）**，改用 Cloudflare Tunnel（见末节） |
| v2rayNG | `2.3.15` | `2dust/v2rayNG` GitHub arm64 APK | ✅ 已装，KR 节点已导入（待手点连接） |
| 基础工具 | Node `v26.14.0`、npm `12.2.3`、ripgrep `16.0.0`、git `2.56.1` | Termux 清华镜像 | ✅ |

---

## 2. 前置修复：换镜像 + 全量升级

默认自动选的 `grimler.se` 只有 ~9KB/s。改清华源后 7.7MB/s：

```sh
printf 'deb https://mirrors.tuna.tsinghua.edu.cn/termux/apt/termux-main stable main\n' \
  > $PREFIX/etc/apt/sources.list
pkg update -y && pkg upgrade -y
pkg install -y nodejs ripgrep git
```

坑（bootstrap 太旧，不全量升级会连环报符号缺失）：

```
node: cannot locate symbol _ZNSt6__ndk113__hash_memoryEPKvm   -> 需升级 libc++
node: cannot locate symbol OSSL_PROVIDER_add_conf_parameter   -> 需升级 openssl
```

`pkg upgrade -y` 时 openssl 的 conffile 提示在非交互下会中断配置，
事后用 `printf 'N\n' | dpkg --configure openssl` 收尾即可
（`dpkg -l openssl` 显示 `ii`）。

---

## 3. Devin CLI

官方 `npm i -g devin` 在 Termux 上走不通：Node 的 `process.platform`
报 `android-arm64`，启动器直接拒绝：

```
devin: unsupported platform android-arm64.
```

且 `#!/usr/bin/env node` 的 shebang 在 Termux 下找不到解释器。

**实测可行路**：npm 包 `devin-linux-arm64`（92MB tarball）里的
`package/bin/devin`（236MB）是**静态二进制**（无 glibc 依赖字符串），
在 Android 内核上直接跑。流程：电脑上从 npm registry 下载该 tarball，
只抽 `package/bin/devin` 推到手机，装到 `$PREFIX/libexec/devin-real`，
再用 shell wrapper 顶替 npm 的符号链接并补 CA 路径：

```sh
#!/data/data/com.termux/files/usr/bin/sh
export SSL_CERT_FILE=/data/data/com.termux/files/usr/etc/tls/cert.pem
exec /data/data/com.termux/files/usr/libexec/devin-real "$@"
```

没有 `SSL_CERT_FILE` 时 `devin version` 子命令会报
`configuring platform TLS: No CA certificates were loaded`。

注意 `/data/local/tmp` 下的二进制不能直接 exec（SELinux / noexec），
要先 `cp` 进 `$PREFIX/libexec/`（app 数据域可执行）。

登录：`devin` 首次交互登录（浏览器 OAuth）。更新：`devin update`。

---

## 4. OpenCode

官方 glibc 二进制在 Termux 不可用（npm 启动器误判平台）。
用社区 native bionic 构建 `guysoft/opencode-termux` v0.2.1 的 deb：

```
opencode_1.17.9_aarch64.deb  49,876,660 B
SHA-256(SHA256SUMS) = 8d5dec3eca5e087df6fddc30d86dda58be4029b866d55e71bb10eb209d5eb6f5（已核对）
```

```powershell
adb push tools\downloads\opencode_1.17.9_aarch64.deb /data/local/tmp/
# Termux 内（run-as 执行）:
dpkg -i opencode_1.17.9_aarch64.deb   # 依赖 ripgrep 已装
opencode --version                     # -> 1.17.9
```

登录：`opencode auth`（选 provider 填 API key / OAuth）。
注意 Android 12+ 的 phantom process killer 可能在长会话时
SIGKILL 掉进程，Termux 侧靠 wake-lock + 前台会话缓解。

---

## 5. Tailscale（Termux userspace）—— 已弃用（2026-12-14）

> **弃用**：Android 上系统 VPN 只有一个槽位，Tailscale 与 v2rayNG 冲突；
> 外网 SSH 已改走 Cloudflare Tunnel（见末节）。以下内容仅作存档。

官方静态构建在 Termux 上有崩溃报告（`exit 2 / fault 0x0`），
用 `bropines/tailscale-termux-cli` 的 patched 构建（其上游 1.104+
的官方构建其实已能在 Android 跑，这个包的价值在接口枚举补丁、
SOCKS5 鉴权与打包）：

```
tailscale-termux_1.106.5_aarch64.deb  10,667,704 B
SHA-256 = 2f6b840e77959daea599e176d2d9e399a3c2bf905403f3254b67b23a4a380c52（SHA256SUMS 已核对）
```

```sh
dpkg -i tailscale-termux_1.106.5_aarch64.deb   # 缺 wget 等依赖时 apt --fix-broken install -y
tailscaled-start --service=on                  # runit 服务（Termux 会话打开时自启）
tailscaled-start                               # 立即手动启动（run-as 环境下 sv 没在跑时用这个）
tailscale up --hostname=phj110                 # 打印 login.tailscale.com 链接，浏览器里授权
tailscale status                               # 100.115.241.11 phj110 <tailnet> android
tailscale ip -4                                # 100.115.241.11
tailscale ip -6                                # fd7a:115c:a1e0::8801:f1db
```

要点：

- **userspace-networking 模式**，不占 Android VpnService，
  与 v2rayNG 可共存（系统 VPN 只能一个，但这不用）；
- SOCKS5 代理 `127.0.0.1:1055` 默认**带随机密码**（`~/.tailscale/socks5.env`，
  `tailscale-socks5` 查看），不要关鉴权；
- 状态文件 `~/.tailscale/` 相当于节点私钥，不要外传；
- 守护进程 socket: `~/.tailscale/tailscaled.sock`。

### 开机自启

`~/.termux/boot/sshd` 已加 `tailscaled-start`（含 HOME/PREFIX 导出）。
**重启实测**（2026-12-13 13:55）：`adb reboot` → 不开 Termux →
SSH 登录后 `tailscale status` 仍为 `100.115.241.11 phj110`，自启成立。

从别的 tailnet 设备可试：`ssh -p 8022 u0_a183@100.115.241.11`。

---

## 6. v2rayNG

```
v2rayNG_2.3.15_arm64-v8a.apk  32,462,468 B
SHA-256 = EC53590F042EBB3998169506164CA72EEB84DE938D6ED8E888D3B10031F548E3
```

```powershell
adb install -r tools\downloads\v2rayNG_2.3.15_arm64-v8a.apk
```

节点导入用官方深链（无需剪贴板）：

```
v2rayng://install-config?url=<URL 编码后的分享链接>
adb shell am start -a android.intent.action.VIEW -d '<深链>' com.v2ray.ang
```

验证：App 配置库 `files/mmkv/PROFILE_FULL_CONFIG` 含目标服务器域名。
连接要手点（App 里点连接 + 允许 VPN 权限）。**节点凭据不入仓库**。

---

## 7. 验收输出（2026-12-13 13:55 重启后）

```
$ ssh -p 8022 u0_a183@192.168.1.48
SSH_AFTER_REBOOT2_OK
100.115.241.11  phj110  ... android
devin 3000.17.16 (fd34b432f577)
1.17.9
```

手机 `/data` 已用 3.5G / 226G。

## 9. 修复：Magisk `su` 环境下启动不了 Devin（2026-12-13）

现象：Termux App 里已给 `Shell`/`Termux` 开超级用户，`su` 进去后敲
`devin` 报找不到（或全路径也写错地方）。复现定位：

| | Termux 普通 shell | Termux 里 `su -c` |
|---|---|---|
| `HOME` | `/data/data/com.termux/files/home` | **`/`** |
| `PATH` | 含 `$PREFIX/bin` | **只剩** `/debug_ramdisk:/sbin:/sbin/su:/su/bin:/su/xbin:/system/bin:/system/xbin` |
| `PREFIX` | 有 | 有（保留） |
| `LD_LIBRARY_PATH` | 有 | 空 |

根因就是 Magisk `su` 重置了 `PATH`（踢掉 Termux bin）并把 `HOME` 设 `/`。
二进制本身没问题：root 下直接跑
`/data/data/com.termux/files/usr/libexec/devin-real --version` 输出正常。

修复（两层）：

1. **自带环境校正的 wrapper**（`scripts\devin_su_wrapper.sh`），
   `$HOME` 为空/`/`/`/root` 时改回 Termux home，并补
   `PREFIX/TMPDIR/PATH/SSL_CERT_FILE`；装两处：
   Termux 的 `$PREFIX/bin/devin`（run-as 写入，保持属主/上下文）和
   su 的 `PATH` 首选位 `/sbin/devin`（root 写入）；
2. **Magisk 模块持久化** `/data/adb/modules/termux_devin_path/`：
   `module.prop` + `devin`（wrapper 副本）+ `post-fs-data.sh`
   （开机把 wrapper 拷回 `/sbin/devin`），因为 `/sbin` 是 tmpfs、重启重建。

验收（Termux→su 链路 + 重启后）：

```
$ su -c 'command -v devin'        -> /sbin/devin
$ su -c 'devin --version'         -> devin 3000.17.16 (fd34b432f577)  rc=0
$ su -c 'devin list'              -> No previous sessions found.
重启后 /sbin/devin 仍在（14:16，模块自动安装），同上三条全过
```

注意：root 下跑 Devin 的 session/配置写在 Termux home（app 属主目录，
root 可写）；别再用 `su -` 登录式或手动把 `HOME` 改回 `/`。
同类问题也适用于其它 Termux 命令在 su 里找不到——通用解法是
`su -m`（保留环境）或把 wrapper 放进 `/sbin`。

## 10. OpenCode 同类问题一并修复（2026-12-13）

现象比 Devin 多一层：su 里 `opencode` 不在 PATH（rc=127）之外，
给全路径、`HOME=/` 时直接报错：

```
EROFS: read-only file system, mkdir '/.local'   （Bun 1.2.13, rc=1）
```

修复（同一套路，但多一层保留）：

1. 原 guysoft wrapper 先备份为 `$PREFIX/bin/opencode-guysoft`
   （它负责 `LD_PRELOAD libtagfix.so` 关 Bionic 指针标签，**不能绕过直调 `opencode.bin`**）；
2. 环境校正 wrapper（`scripts\opencode_su_wrapper.sh`）装到
   `$PREFIX/bin/opencode` 和 `/sbin/opencode`，补 `HOME/PREFIX/TMPDIR`
   （含 `OPENCODE_TMPDIR`，guysoft wrapper 据此设 `TMPDIR`）后转调
   `opencode-guysoft`；以 root 运行时预建
   `~/.local/share/opencode`、`~/.config/opencode`、`~/.cache/opencode`
   并 `chown 10183`，防止目录变 root 属主卡住普通模式；
3. 同一个 Magisk 模块（id 不变，`module.prop` 更名为
   “Termux CLI PATH for su (Devin + OpenCode)”）的 `post-fs-data.sh`
   增加拷 `/sbin/opencode`。

Devin wrapper 同步升级：以 root 运行时同样预建并 chown
`~/.local/share/devin` 等目录（实测 root 跑 `devin list` 会在 Termux
home 建 root 属主的 `cli/logs`、`sessions.db`，已全部 chown 回 10183）。

验收（重启后，14:22）：

```
普通 Termux:  opencode 1.17.9 / devin 3000.17.16
Termux→su:    command -v opencode -> /sbin/opencode, --version rc=0
              全路径在 su 下同样 rc=0（修复前 EROFS）
adb su:       opencode 1.17.9 / devin 3000.17.16
/sbin/devin 与 /sbin/opencode 均由模块在开机时自动装回
```

注意：`run-as` 裸调（不带 Termux 终端环境变量）时 Bun 仍可能报
`mkdir '/tmp'` EROFS——那是自动化测试的人为环境，真实 Termux 终端
（`HOME/PREFIX/TMPDIR` 齐全）与 su 都不受影响。

## 11. 中文输入法（Fcitx5）与微信（2026-12-13）

干净 GSI 里只有 AOSP LatinIME（英文布局），无中文引擎。装
**Fcitx5（小企鹅）Android 0.1.3**（GitHub 官方 release arm64 主程序
45,935,104 B，SHA-256 `8E5DE103…106D`；拼音/双拼/五笔/仓颉内置，
无需插件）：

```powershell
adb install -r tools\downloads\fcitx5-android_0.1.3_arm64.apk
adb shell "ime enable org.fcitx.fcitx5.android/.input.FcitxInputMethodService"
adb shell "ime set org.fcitx.fcitx5.android/.input.FcitxInputMethodService"
```

配置在 `/sdcard/Android/data/org.fcitx.fcitx5.android/files/config/profile`：
组「默认」含 `keyboard-us` + `pinyin`，`DefaultIM=pinyin`，
键盘上点地球图标切换 English/拼音。实测 `ni hao` → 候选“你好👋”。

坑：`secure show_ime_with_hard_keyboard=0`（默认）时软键盘不弹
（状态栏显示硬件键盘 `En`）。已设为 `1`：
`settings put secure show_ime_with_hard_keyboard 1`。

微信：腾讯官网 CDN 直链 arm64 包
`weixin8081android3240_0x28005130_arm64.apk`（296,719,379 B，
SHA-256 `60D653E1…D83DB`），`adb install -r` 后
`com.tencent.mm 8.0.81 (3240)`，启动直达手机号登录页（登录由机主手点）。

Chrome：未装成。无 Play 商店时官方 CDN 私有桶 403、APKMirror/APKPure
挡自动化；Aurora Store 匿名登录被 Google 按 VPN/机房 IP 拒
（“你在使⽤VPN或Tor吗”），用户改走谷歌账号登录又删除了 Aurora，
此事先放着，回头另行处理（官方包或用户登录二选一）。

## 12. 远程 SSH：Cloudflare Tunnel（替代 Tailscale，2026-12-14）

**选型原因**：Tailscale App 占 Android 唯一 VPN 槽位（与 v2rayNG 冲突），
且登录要走 Google/OAuth。`cloudflared` 是 userspace 出向进程，不占 VPN
槽位，与 v2rayNG 共存。

### 部署（Termux，uid `u0_a185`）

| 项 | 值 |
|---|---|
| 隧道 | 复用既有隧道 `phj110`（`0e62430f-67f7-40a5-b216-e7f57884930c`），token 模式 |
| cloudflared | Termux 包 `2026.12.0`（`pkg install cloudflared`） |
| `~/start-tunnel.sh` | `cloudflared tunnel --no-autoupdate run --token <TOKEN>`（含凭据，700，**不入 git**） |
| `~/start-all.sh` | 幂等补起 `sshd` + `cloudflared` |
| `~/.termux/boot/10-sshd.sh` | 开机自启：`termux-wake-lock` + `start-all.sh` + `sshd -D` |
| 日志 | `~/cloudflared.log` |

### 访问方式

- 外网：`ssh u0_a185@phj110-ssh.hhwpxh.com`（电脑侧 ssh config 里
  `ProxyCommand cloudflared access ssh --hostname %h` + Service Token）
- 局域网：`ssh -p 8022 u0_a185@<LAN IP>`（DHCP，IP 会变）
- sshd 只校验密码，用户名随意（密码同各节点 `sw`）

### 实测（2026-12-14）

- `Registered tunnel connection`（lax12 / quic）；Wi-Fi 切换期间 quic
  重拨几次后自动恢复，无需干预
- 电脑侧经隧道 SSH 返回 `TUNNEL_SSH_OK`，`uname -m` = aarch64 ✓

更完整的过程记录见 `docs\03` 「2026-12-14 04:20 外网 SSH」条。

---

## 13. 重刷后重装 Devin / OpenCode 与 su 持久化修正（2026-12-14）

12-14 重刷 GSI 后 Termux 全量重装（uid `u0_a185`），本节为当前有效配方，
§9/§10 中关于 `/sbin` + Magisk 模块的持久化结论已被本轮实测**部分推翻**。

### 安装（均复用旧配方，一次跑通）

- **Devin**：二进制来自 npm 包 `devin` 的平台版本
  `devin@3000.17.16-linux-arm64`（registry tarball `devin-3000.17.16-linux-arm64.tgz`
  92.7MB，抽 `package/bin/devin` 236MB 静态二进制）→ `$PREFIX/libexec/devin-real`
  + 环境校正 wrapper → `$PREFIX/bin/devin`。
- **OpenCode**：guysoft `opencode_1.17.9_aarch64.deb`（SHA-256 同 §4 核对值）；
  依赖 `ripgrep`（清华源 `pkg install`）；`dpkg -i` 后把 guysoft 原版 wrapper
  改名 `opencode-guysoft`（保留 libtagfix LD_PRELOAD），再叠我们的 wrapper。

### su 环境持久化：/sbin 不可靠，改走 /mnt/scratch overlay

- Magisk `su` 的 PATH：`/sbin:/product/bin:…:/system/bin:/system/xbin:…`
- **实测**：模块 `termux_devin_path` 的 `post-fs-data.sh` 部署后**重启未执行**
  （`/sbin` 为空；与 `docs\03` 早前"post-fs-data.d 不执行"观察一致），
  `/sbin` 是 magisk tmpfs，只能靠每次开机重放，不可靠。
- **可靠方案**：`/product` 是指向 `/system/product` 的符号链接，而 `/system`
  挂了 PHH persistent overlay（upperdir=`/mnt/scratch/overlay/system/upper`，
  独立分区 dm-12，重启保留）。把 wrapper 放进
  `upper/product/bin/{devin,opencode}`，重启后出现在 `/product/bin/`（su PATH
  第 2 位）。
- 注意两个坑：
  1. overlay 挂载时直接写 upper，**已缓存的目录不会看到新文件**
     （dcache 不失效）——写进去后要**重启一次**才生效；
  2. 放进去的文件要 `chmod 755` + `chcon u:object_r:system_file:s0`。
- wrapper 同步两处改进：chown 目标 uid 改为动态
  `stat -c %u /data/data/com.termux`（Termux 重装换 uid 不用再改脚本）；
  脚本须为 **LF 行尾**（CRLF 会让 `#!/system/bin/sh` 解释器找不到，报 126）。

### 验收（2026-12-14 15:0x，重启后）

```
Termux 普通 shell : devin 3000.17.16 / opencode 1.17.9
su -c / "#" 环境  : command -v → /product/bin/{devin,opencode}，版本同上
Termux:Boot       : sshd + cloudflared 重启后自动拉起
```

---

## 8. 待办（手动）

1. `devin` 首次登录授权（OAuth）；
2. `opencode auth` 配 provider；
3. v2rayNG 里选 KR 节点点连接、允许 VPN；
4. 路由器给手机 MAC `12:d2:e9:ee:f2:6c` 绑固定 LAN IP。
