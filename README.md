# PHJ110 解锁 / Root / 刷机项目

> **目标**：免拆机解锁 bootloader → Magisk root → 刷 Treble GSI，最终作为 **24h 挂机的 APK 调试机 / 小型 Linux 服务器**使用。
>
> **当前阶段**：**解锁 ✅ + Magisk root ✅ 已完成**，进入 **GSI / 服务器化** 阶段。
> 最后更新：2026-12-14

| 关键文档 | 说明 |
|---|---|
| [`docs\09-解锁与Root实录.md`](docs/09-解锁与Root实录.md) | ★ **可复现的完整配方**（备份 → RPMB 镜像 → seccfg → 解锁 → Magisk），接手先读 |
| [`docs\10-GSI刷入实录.md`](docs/10-GSI刷入实录.md) | ★ GSI 刷写实录（LineageOS 20 / fastbootd / `-w` 坑 / 首启验证 / 回滚） |
| [`docs\11-Termux服务器化实录.md`](docs/11-Termux服务器化实录.md) | ★ Termux 服务器化（openssh 8022 / 密钥登录 / 开机自启 / 重启实测） |
| [`docs\12-Termux扩展实录.md`](docs/12-Termux扩展实录.md) | ★ Devin / OpenCode / cloudflared / v2rayNG 在 Termux 的装法与坑（Tailscale 已弃用；凭据不入仓库） |
| [`docs\03-操作日志.md`](docs/03-操作日志.md) | 全部实测命令与结果（断点续做依据） |
| [`docs\08-移交文档-2026-12-12.md`](docs/08-移交文档-2026-12-12.md) | 环境重建、脚本清单、踩坑记录 |
| [`docs\05-解锁可行性结论.md`](docs/05-解锁可行性结论.md) | 历史：为什么一开始所有免费路线都被判死（已被 12-13 的实证推翻） |

---

## 1. 设备现状（2026-12-14）

| 项 | 值 |
|---|---|
| 品牌 / 型号 | OPPO **PHJ110**（市场名 A58 5G；内部 PHJ110H1 / OP526D） |
| 序列号 | `XWX4F6CUJJVCZX4X` |
| SoC / 内核 | MediaTek **MT6833**（天玑 700）/ Linux 4.19 aarch64 |
| 系统 | **LineageOS 20 GSI（Android 13 / `tdgsi_arm64_ab`）**，槽位 **b**；原厂 vendor/odm/system_ext 保留 |
| Bootloader | **已解锁**：`ro.boot.flash.locked=0`、`verifiedbootstate=orange`、`fastbootd unlocked: yes` |
| Root | Magisk v31.1 已恢复：App 重装，`policies` 里 Shell=`policy=2`，`su -c id` → `uid=0(root)`（2026-12-13 13:06） |
| Termux | uid `u0_a185`（12-14 重刷后重装，旧文档的 `u0_a183`/`u0_a244` 作废）；sshd `:8022` 密码登录 |
| 远程 SSH | **Cloudflare Tunnel**（12-14 起，**弃用 Tailscale**）：手机 Termux 跑 `cloudflared`，电脑侧 `ssh u0_a185@phj110-ssh.hhwpxh.com`（ProxyCommand `cloudflared access ssh`）；局域网直连 `ssh -p 8022 u0_a185@<LAN IP>` |
| preloader | 补丁版（硬锁标志清零），原版在 `raw\boot1_backup.bin` |
| seccfg | `lock_state=3`、`dm_verity=1`，SEJ V4 硬件 keyed 摘要有效 |
| RPMB boot-info | region 0 block `0x1DC..0x1DF`，镜像 `+0xC=3`（非 1 → LK 不回锁） |
| 分区 | A/B + 动态分区；`super` 11.7GB（已用 7.4GB / 空闲 3.8GB） |
| 存储 | 256GB，`/data` 约 226GB（已格式化，空） |

## 2. 解锁实证（一句话版）

本机 LK 在**每次开机**读取 RPMB region 0 block `0x1DC` 的 boot-info 镜像，
并据此决定是否回锁：

- `double_check_lock_state`@`0x7f8b8`：**只有镜像 `+0xC == 1`** 才
  `sec_set_device_lock(1)`（把 seccfg 改回 4 并重启）；其它值一律正常开机；
- 镜像 SHA-256 不符时，LK 清零镜像并当"无镜像"处理（不会变砖）；
- **配方**：一次 EDL 会话内 → 把镜像 `+0xC` 从 1 改成 3（重算 SHA-256）→
  把 seccfg 写成 `lock_state=3`（dm_verity 保持原值，摘要由设备 SEJ 重算）→
  重启 → 格式化 userdata（`init_user0_failed` 属解锁正常现象）。

完整步骤、命令、校验点见 `docs\09-解锁与Root实录.md`。

## 3. 关键工具与脚本

| 脚本 | 用途 |
|---|---|
| `scripts\rpmb_run.ps1` | EDL 会话封装：先起 Python 再 `adb reboot edl`，超时清理子进程 |
| `scripts\rpmb_ops.py` | 实机会话入口：`--bootinfo`（只读镜像）、`--bootinfo-unlock`（写镜像+seccfg）、`--dump-partitions`、`--flash-partition`（写后全量校验） |
| `scripts\flash_gsi.ps1` | GSI 刷写：删 ColorOS 专属逻辑分区 → resize → 刷 vbmeta（关 verity）→ 刷 system → 可选 `-w` |
| `scripts\dump_super.cmd` | 经 root `dd` 导出整个 super（11.7GB 回滚备份） |
| `scripts\mtk_run.ps1` | 通用 mtkclient 一次性运行器 |
| `scripts\da_build.py` / `da_patch.py` / `da_inspect.py` | DA 移植/改码/解析 |
| `scripts\lk_pic_xref.py` / `lk_const.py` / `lk_xref.py` | LK（PIC/Thumb-2）字符串与常量交叉引用分析 |
| `scripts\seccfg_analyze.py` / `bindiff.py` | seccfg 结构分析 / 二进制 diff |

DA 基线：`tools\downloads\MT6833_geek_2025_sig0.bin`（GeekFlashTool 2025
MT6833 DA1/DA2 移植进 oplusD3 模板，mtkclient 打 `docs\patches\mtkclient_local.patch`）。

## 4. 目录结构（摘要）

```
D:\dev_root\PHJ110\
├─ README.md                       ← 本文件
├─ AGENT_KICKOFF_PROMPT.md         ← 旧接手提示词（任务已完成，仅存档）
├─ docs\
│  ├─ 01-设备分析.md               ← 硬件/系统/分区/安全状态
│  ├─ 02-方案与风险.md             ← 三条路线对比与风险评估
│  ├─ 03-操作日志.md               ← 全部实测命令 + 结果（★ 断点续做）
│  ├─ 04-命令速查.md               ← adb / fastboot / mtkclient 命令
│  ├─ 05-解锁可行性结论.md         ← 历史：早期"全堵死"结论（已被推翻）
│  ├─ 06-免拆解锁路线.md           ← 商业工具路线对照（未采用）
│  ├─ 07-USBDL与BROM尝试记录.md    ← 寄存器探测 / misc_lock 记录
│  ├─ 08-移交文档-2026-12-12.md    ← 环境重建 / 脚本清单 / 坑
│  ├─ 09-解锁与Root实录.md         ← ★ 可复现配方与经验
│  └─ patches\mtkclient_local.patch
├─ raw\                            ← 备份与日志（大镜像不入库，见 .gitignore）
│  ├─ boot1_backup.bin / boot1_patched.bin（preloader）
│  ├─ seccfg_backup.bin / seccfg_before_unlock_20261213_113832.bin
│  ├─ rpmb_bootinfo_backup_20261213_113453.bin / _113832.bin
│  ├─ boot_b_stock_20261213_120921.bin / vbmeta_b_stock_20261213_120921.bin
│  ├─ magisk_patched_boot_b_20261213.img
│  ├─ super_stock_a20_20261213.bin（11.7GB，ColorOS 回滚用）
│  └─ lk_b_20261212.bin / rpmb_r0_01c0_01ff.bin / *.log
├─ tools\
│  ├─ mtkclient\（不入库）         ← bkerler/mtkclient + 本地补丁
│  ├─ downloads\                   ← DA、Magisk APK、GSI（不入库）
│  └─ drivers\
└─ scripts\                        ← 见第 3 节
```

## 5. 中断后如何恢复现场

1. 手机连 USB，确认 `adb devices` 出现 `XWX4F6CUJJVCZX4X  device`；
   看不到就先在手机上允许 USB 调试。
2. **Preloader 黑屏 / 会话僵死**：`电源 + 音量上` 强制重启回桌面
   （DM 模式停住时轻点电源）。
3. 读 `docs\03-操作日志.md` 最后一条，确认上次做到哪一步；
   GSI 阶段读 `docs\09` 与 `scripts\flash_gsi.ps1` 的注释。
4. 进入 EDL：`adb reboot edl`；进入 fastbootd：`adb reboot fastboot`。

## 6. 下一步（进行中）

| # | 任务 | 状态 |
|---|---|---|
| 1 | super 整盘备份（11.7GB） | ✅ 完成（SHA-256 `61A3075D…E89C85A`） |
| 2 | 下载 LineageOS 20 TD `arm64_bvN`（A13 vanilla） | ✅ 已下载解压（2.24GB，SHA-256 `ed058127…6baf4`） |
| 3 | fastbootd：删 `my_*` 逻辑分区 + resize + 刷 GSI + 关 verity | ✅ 完成（`-w` 不被 OPPO fastbootd 支持，改用恢复模式格式化 /data） |
| 4 | 首次开机验证（wifi / 存储 / 温度 / adb） | ✅ **已进桌面**：`boot_completed=1`、223G 可用、26.5°C、无 OPPO 包 |
| 5 | Magisk 重新安装并授权 | ✅ 完成（App 31.1 重装，Shell policy=2，`su` 实测 uid=0） |
| 6 | Termux + openssh + Termux:Boot（ssh 服务器化） | ✅ 完成：8022 登录 + 开机自启 + wake-lock 已重启实测（`docs\11`；12-14 重刷后 uid 变 `u0_a185`） |
| 7 | cloudflared / v2rayNG / Devin / OpenCode（Termux 内） | ✅ 完成：**外网 SSH 改用 Cloudflare Tunnel**（`phj110-ssh.hhwpxh.com`，开机自启已验证；Tailscale 弃用）、v2rayNG 2.3.15 运行中；Devin 3000.17.16 / OpenCode 1.17.9 已重装，**`su`(`#`) 环境可用**（`/product/bin` 经 scratch overlay 持久化，重启实测，`docs\12` 末节） |
| 8 | （可选）AI 工具登录授权 / 路由器固定 IP | 待手动：`devin` OAuth、`opencode auth`、路由器绑固定 IP（当前 CMCC-DDD 下 `192.168.1.4`，DHCP 会变） |
| 7 | （可选）自建 GSI 构建流水线（self-hosted runner） | 讨论中 |

## 7. 历史结论（阶段 1，保留备查）

以下结论均被 2026-12-13 的实证**部分推翻**，仅作为研究记录：

1. 官方 OEM 解锁通道不存在（`sys.oem_unlock_allowed=0`、无深度测试开关）；
2. C.20 的 Preloader 只认 oplusD3 V4.1 签名 DA → 必须先降级到 A.20；
3. 未签名 DA 一律 `0x1d18`/`0x7024`，4 种 crash-to-BROM 手法全部失败；
4. 早期判断"纯软件路线全部堵死、只剩拆机"——**错**。真正缺的是：
   ① 一份能在 A.20 上过签名+防回滚的 DA（Geek 2025 版）；
   ② LK 的 RPMB 回锁机制没被理解（见第 2 节）。
   两者都靠公开资料 + 本机反汇编解决，零付费、零拆机。

## 8. 安全备注

- 仓库 origin 内嵌的 GitHub PAT 曾在聊天中出现，**请吊销并轮换**；仓库内不保存凭据。
- 大体积镜像（super / boot_b / GSI / APK）按 `.gitignore` 只留本地，文档记录大小与 SHA-256。
- 任何写分区操作前，先确认 `raw\` 对应备份存在且大小正确。
