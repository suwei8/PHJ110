# 09 · PHJ110 解锁与 Root 实录（可复现配方）

> 本文是 2026-12-13 成功解锁 + Magisk root 的**完整可复现流程**，
> 每个命令都有实测输出。细节日志见 `docs\03-操作日志.md`，
> 环境重建见 `docs\08` 第 5 节。
>
> 适用：OPPO PHJ110（A58 5G / MT6833 / UFS / A/B + 动态分区），
> 已降级到 `PHJ110_11_A.20`（Android 12）且 DA 可读写。
> 结果：`ro.boot.flash.locked=0`、`verifiedbootstate=orange`、
> fastbootd `unlocked: yes`、Magisk `31.1:MAGISK:R`、`su` → uid=0。

---

## 0. 前置条件（缺一不可）

| 条件 | 说明 |
|---|---|
| 固件 A.20 | `ro.build.display.id = PHJ110_11_A.20`（C.20 的 PL 只认 oplusD3 V4.1 签名 DA，链走不通） |
| 可用 DA | `tools\downloads\MT6833_geek_2025_sig0.bin`（Geek 2025 MT6833 DA1/DA2 → oplusD3 模板） |
| mtkclient | 基线 `f1a236d` + `docs\patches\mtkclient_local.patch`（另含 `mtk_da_handler.py` 的 `wait_for_device` 重试补丁） |
| 驱动 | `22D9:0006` 用 Zadig 绑 WinUSB；`18D1:4EE0` 用 Google `android_winusb.inf` |
| 数据 | 已备份，可清空 |
| 纪律 | 破坏性写操作前必须确认 `raw\` 备份齐全 |

**硬性规则：DA1 绝不能改**。任何对已签名 DA1 的字节修改都会在 Preloader
触发 `DAA_SIG_VERIFY_FAILED (0x7024)`。要么用未修改的 Geek DA1，要么整包换。

---

## 1. 原理（为什么必须同时改两处）

本机 LK（`raw\lk_b_20261212.bin`，PIC + Thumb-2，VA = `0x50000000 + (off-0x200)`）
在每次开机时：

1. `km_client_read_rpmb_boot_info`@`0x7ef04` 从 **RPMB region 0 block `0x1DC..0x1DF`**
   读取 1KB boot-info 镜像；
2. 校验镜像 `+0x3E0` 处的 `SHA-256(payload[0..0x3E0))`；不符则
   `memset(buf, 0, 0x400)` 当作"无镜像"，**不会变砖**；
3. `double_check_lock_state`@`0x7f8b8`：
   ```
   ldr r5, [sp, #4]      ; 镜像 +0xC
   cmp r5, #1
   beq 0x7f8e6          ; 只有 == 1 → sec_set_device_lock(1) 回锁并重启
   ; 其它值（0/2/3/4）→ 正常开机
   ```
4. `sec_set_device_lock(1)` 在 seccfg=3 时会把 `lock_state` 写回 **4**。

所以单写 seccfg=3 会被开机改写回 4 —— 这就是之前的死循环。
**把镜像 `+0xC` 改成 3**（与 `sec_set_device_lock(0)` 写的 `seccfg=3` 语义一致），
`double_check_lock_state` 就不再回锁。

镜像布局（1KB）：

| 偏移 | 值示例 | 含义 |
|---|---|---|
| `+0x00` | `00 00 00 00` | - |
| `+0x04` | `01 00 00 00` | `dev_info = 1` |
| `+0x08` | `00 00 00 00` | `bootmode = 0` |
| `+0x0C` | `01`→**`03`** | `locked`（回锁开关） |
| `+0x10` | `PHJ110H1\0…` | 产品名 |
| `+0x3E0` | 32B | `SHA-256(payload[0..0x3E0))` |

---

## 2. 备份清单（写之前必须都有）

| 文件 | 大小 | 获取方式 |
|---|---|---|
| `raw\boot1_backup.bin` | 4 MiB | EDL `r preloader --parttype boot1` |
| `raw\seccfg_backup.bin` | 8 MiB | EDL 读 `seccfg` |
| `raw\seccfg_before_unlock_20261213_113832.bin` | 8 MiB | `--bootinfo-unlock` 自动备份 |
| `raw\rpmb_r0_01c0_01ff.bin` | 16 KiB | `rpmb_ops.py --bootinfo`（只读 dump） |
| `raw\rpmb_bootinfo_backup_20261213_113832.bin` | 1 KiB | 写镜像前自动备份 |
| `raw\boot_b_stock_20261213_120921.bin` | 64 MiB | `--dump-partitions boot_b` |
| `raw\vbmeta_b_stock_20261213_120921.bin` | 8 MiB | `--dump-partitions vbmeta_b` |
| `raw\super_stock_a20_20261213.bin` | 11.7 GB | `scripts\dump_super.cmd`（root `dd`，ColorOS 回滚） |

---

## 3. 解锁（一次 EDL 会话，顺序不可拆）

> 关键：镜像写入与 seccfg 写入必须在**同一个 DA 会话**内完成，中途不重启。

```powershell
# 手机在桌面、USB 调试已开
powershell -ExecutionPolicy Bypass -File scripts\rpmb_run.ps1 --bootinfo-unlock --yes
```

内部流程（`scripts\rpmb_ops.py`）：

1. `custom_set_storage(ufs=True)` → `sej_rpmbkey` 派生（SEJ 硬件密钥）；
2. `custom_rpmb_init(mode=0)` → 初始化 RPMB；
3. 读 region 0 `0x1C0..0x1FF`，取 `0x1DC` 镜像；打印 `current mirror`
   （若 `locked` 已是 3 会跳过写入）；
4. 备份镜像 → 把 `+0xC` 改为 **3** → 重算 `SHA-256(payload[0..0x3E0))`；
5. `custom_rpmb_write` → 回读校验（`sha_ok=True`）；
6. 读出 seccfg 8MB 备份 → `ext.seccfg()` 解析出 `SecCfgV4` →
   改 `lock_state=3`（`dm_verity` 保持原值）→ 设备 SEJ 重算摘要 → 写回；
7. 回读 seccfg 再解析：`lock_state=3 dm_verity=1 hwtype=V4 digest_ok=True`。

实测输出：

```
== current mirror: sboot=0 dev_info=1 bootmode=0 locked=1 id=b'PHJ110H1' sha_ok=True
== backup raw/rpmb_bootinfo_backup_20261213_113832.bin sha256=a2ce9c48…
== new mirror: +0xC 1 -> 3, sha256=c345942c…
== custom_rpmb_write -> True
== readback: locked=3 sha_ok=True
BOOTINFO_UNLOCK_WRITE_OK
XFlashExt - Detected V4 Lockstate
SecCfgV4 - hwtype found: V4
== seccfg -> True Successfully wrote seccfg.
== seccfg readback: lock_state=3 dm_verity=1 sboot_runtime=0 hwtype=V4 digest_ok=True
UNLOCK_RPMB_DONE
```

### 主机侧必须注意的两个 bug

1. `rpmb_ops.py` 手工构造 `MtkConfig` 时必须补
   `config.gpt_settings = GptSettings(0, 0, 0)`，否则 `ext.seccfg()`
   报 `'NoneType' object has no attribute 'gpt_num_part_entries'`。
2. seccfg 摘要是 **设备 SEJ 硬件 keyed（V4）**，离线 SW AES 解不开/算不出，
   必须由设备上的 `ext.seccfg()` 计算。

---

## 4. 首次开机（会出现一次"数据损坏"）

1. 长按 `电源 + 音量上` 约 10 秒断电重启（EDL 会话结束后设备停在 `22D9:0006`）；
2. 可能直接进 ColorOS **恢复模式**，日志显示 `Boot reason : init_user0_failed`；
   这是解锁后 user0 密钥绑定变化导致的，属正常现象；
3. 在恢复模式选「格式化数据分区」（会清空 `/data`，已确认可清）；
4. 正常开机后验证：

```
ro.boot.flash.locked      = 0
ro.boot.verifiedbootstate = orange
ro.boot.vbmeta.device_state = unlocked
```

fastbootd（`adb reboot fastboot`）：

```
fastboot getvar unlocked    -> unlocked: yes
fastboot getvar current-slot -> b
fastboot getvar is-userspace -> yes
```

---

## 5. Magisk Root

```powershell
# 1) EDL 读当前槽 boot_b + vbmeta_b（fastboot fetch 在本机不可用）
powershell -ExecutionPolicy Bypass -File scripts\rpmb_run.ps1 `
  --dump-partitions boot_b,vbmeta_b --max-seconds 300

# 2) 装 Magisk、推 boot_b、手机上「安装 → 选择并修补一个文件」
adb install -r tools\downloads\Magisk-v31.1.apk
adb push raw\boot_b_stock_20261213_120921.bin /sdcard/Download/boot_b.img

# 3) 拉回修补产物
adb pull /sdcard/Download/magisk_patched-*.img raw\magisk_patched_boot_b_20261213.img

# 4) EDL 写入并全量回读校验
powershell -ExecutionPolicy Bypass -File scripts\rpmb_run.ps1 `
  --flash-partition boot_b=raw\magisk_patched_boot_b_20261213.img --max-seconds 400
```

实测：

```
== partition boot_b: sector=360448 size=0x4000000
== write -> True
== readback sha256=14095b69…3782 match=True
FLASH_PARTITION_OK
```

重启（橙字警告 5 秒倒数，轻点电源）后：

```
which magisk  -> /product/bin/magisk
magisk -v     -> 31.1:MAGISK:R
magisk --path -> /debug_ramdisk
```

Magisk v31 **没有弹窗授权**：手机上打开 Magisk →「超级用户」→ 给 `Shell`
（UID 2000）打开开关。之后：

```
su -c id -> uid=0(root) gid=0(root) context=u:r:magisk:s0
```

> 本机 `boot_b` 是 Android boot header **v2**（page 2048），
> `vbmeta_b` 为 `AVB0` / RSA2048 / flags=0。刷改过的 boot 时如果 dm-verity
> 报错，再补 `fastboot --disable-verity --disable-verification flash vbmeta_b …`。

---

## 6. 踩坑清单（都是实际踩过的）

| 坑 | 现象 | 解法 |
|---|---|---|
| `exec-out` 混入 dd 统计 | 导出文件尾部多出 91 字节文本，长度对不上 | `dd … 2>/dev/null` 或 `SetLength` 截断到设备实际大小 |
| 改 DA1 | Preloader `0x7024` | 用未修改的 DA1，只 patch DA2 |
| DA2 补丁 hash 覆盖失败 | `DA hash mismatch (0xC0070004)`，addr `0x23b439` | 忽略；`0x40000000` 照常启动，扩展加载到 `0x4FFF0000` |
| 只写 seccfg | 重启后被改回 4 | 必须同时改 RPMB 镜像 `+0xC` |
| 镜像 `+0xC` 写 0 | 语义不一致，可能被其它路径改回 | 用 **3**（与 `sec_set_device_lock(0)` 一致） |
| 分两次会话 | 第二次读到的镜像被开机改回 1 | 镜像 + seccfg 同一会话完成 |
| `MtkConfig` 缺 `gpt_settings` | `NoneType has no attribute gpt_num_part_entries` | 补 `GptSettings(0,0,0)` |
| 扩展命令冲突 | 一个会话只能挂一种 DEVICE_CTRL 扩展 | mtkclient 扩展与 penumbra/geekcore 二选一 |
| `fastboot fetch` | `Device does not support fetch command` | 用 EDL `--dump-partitions` |
| USB 枚举时序 | `libusb enumeration error` | 先起 Python 等 `Waiting for PreLoader`，再 `adb reboot edl` |
| 会话后僵死 | 设备停 `22D9:0006` | 物理断电重启（电源+音量上） |
| `su` 无权限 | `Permission denied` | Magisk App 里给 `Shell` 预授权（v31 无弹窗） |

---

## 7. 回滚

| 目标 | 操作 |
|---|---|
| 恢复原厂 boot | EDL `--flash-partition boot_b=raw\boot_b_stock_20261213_120921.bin` |
| 重新上锁 | 不建议：会触发数据加密与回锁流程，且 RPMB 写计数不可逆 |
| 回到 ColorOS | 用 `raw\super_stock_a20_20261213.bin` 经 EDL 写回 `super`（GPT 分区，11.7GB，写后全量校验） |
| seccfg 回原值 | `raw\seccfg_before_unlock_20261213_113832.bin`（摘要为设备 keyed，可直接整块写回） |

> RPMB 每次写只增加写计数器（不可逆），但内容可以反复覆盖；
> 真正不可逆的只有 `PROG_KEY`（本流程不涉及）。

---

## 8. 时间线（2026-12-13）

| 时间 | 事件 |
|---|---|
| 11:24 | 只读会话，dump region 0 `0x1C0..0x1FF`，确认镜像 `locked=1` |
| 11:34 | 第一次写：镜像 1→3 成功；seccfg 因主机 bug 失败 |
| 11:38 | 第二次写：镜像重写 3 + seccfg `lock_state=3` 成功（`digest_ok=True`） |
| 11:43 | 重启进恢复模式 `init_user0_failed` → 格式化 data |
| 11:48 | 解锁验证通过（`flash.locked=0` / `orange` / `unlocked: yes`） |
| 12:09 | EDL 导出 `boot_b` / `vbmeta_b` |
| 12:15 | Magisk 修补 `boot_b` |
| 12:17 | EDL 刷入 + 全量回读一致 |
| 12:22 | `su` 验证 root 成功 |
| 12:30 | super 布局分析 + 11.7GB 整盘备份 |
| 12:45 | GSI 选型与刷写方案确定（进入下一阶段） |
