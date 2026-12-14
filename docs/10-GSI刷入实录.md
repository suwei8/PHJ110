# 10 · GSI 刷入实录（LineageOS 20 TD arm64_bvN）

> 2026-12-13 实测：从 ColorOS A.20（已解锁 + Magisk）刷到
> **LineageOS 20 GSI（Android 13）**，一次成功，已进桌面。
> 前置的解锁/Root 见 `docs\09-解锁与Root实录.md`。

---

## 1. 选型与理由

| 项 | 值 |
|---|---|
| 镜像 | `lineage-20.0-20251021-UNOFFICIAL-arm64_bvN.img` |
| 来源 | AndyYan LineageOS 20 TrebleDroid（SourceForge `andyyan-gsi/lineage-20-td`） |
| Android | 13（`TQ3A.230901.001`） |
| 变体 | `bvN`：**vanilla**（无 GApps）+ **N**（无内置 root / 无 su） |
| 压缩包 | 996,480,399 B（`.img.gz`） |
| 解压后 | 2,242,465,792 B，SHA-256 `ed05812760984af2a36514ceb487fde58705de636a2f849a6722e59d5016baf4` |
| 文件系统 | ext4，label `/` |

本机 vendor 是 Android 12（`ro.vndk.version=31`），LineageOS 20 GSI 向下兼容
vendor 30/31；`ro.treble.enabled=true`、`ro.build.ab_update=true`、
`ro.boot.dynamic_partitions=true` 全部满足。

---

## 2. 刷前准备（都必须已存在）

| 备份 | 用途 |
|---|---|
| `raw\super_stock_a20_20261213.bin`（11.7GB，SHA-256 `61A3075D…E89C85A`） | 回滚 ColorOS 的整盘 super |
| `raw\boot_b_stock_20261213_120921.bin`（64MiB） | 回滚 stock boot |
| `raw\vbmeta_b_stock_20261213_120921.bin`（8MiB） | 回滚 AVB 描述符 |
| `raw\magisk_patched_boot_b_20261213.img`（64MiB） | 回滚到 Magisk root 状态 |

GSI 解压/校验：`python scripts\unpack_gsi.py`（同时算 SHA-256 与 gzip CRC）。

---

## 3. 空间规划（super 11184 MiB）

删除 ColorOS 专属逻辑分区腾出约 4.7GB：

```
my_engineering_b my_product_b my_stock_b my_heytap_b my_company_b
my_carrier_b my_region_b my_preload_b my_bigball_b my_manifest_b
product_b
```

保留（GSI 依赖原厂 HAL / VNDK）：

```
vendor_b  odm_b  system_ext_b
```

`system_b` 706MiB → resize 到 2,242,465,792 B（GSI 大小），余量充足。

---

## 4. 刷写命令（fastbootd）

```powershell
adb reboot fastboot          # 进 fastbootd（18D1:4EE0，is-userspace: yes）

powershell -ExecutionPolicy Bypass -File scripts\flash_gsi.ps1 `
  -Image tools\downloads\lineage-20.0-20251021-arm64_bvN.img `
  -Vbmeta raw\vbmeta_b_stock_20261213_120921.bin -Wipe
```

脚本内部顺序：

1. `fastboot delete-logical-partition <name>` × 11（已不存在则跳过/告警）；
2. `fastboot resize-logical-partition system_b 2242465792`；
3. `fastboot --disable-verity --disable-verification flash vbmeta_b <stock vbmeta>`；
4. `fastboot flash system_b <gsi.img>`（自动转 sparse，9 块，约 114s）；
5. `fastboot -w`（**本机无效**，见下）。

实测输出关键行：

```
Resizing 'system_b'                    OKAY
partition-size:system_b: 0x2C227000 -> 0x85A95000
Rewriting vbmeta struct at offset: 0
Sending sparse 'system_b' 9/9 (59268 KB)  OKAY
Finished. Total time: 113.847s
wipe task partition not found: userdata   <-- 本机 fastbootd 不实现 wipe
```

---

## 5. OPPO fastbootd 的坑：`-w` 无效

`fastboot -w` 依次报：

```
wipe task partition not found: userdata
wipe task partition not found: cache
wipe task partition not found: metadata
```

即 OPPO 的 fastbootd **没有导出 wipe 任务**（不是权限/参数问题）。
后果：`/data` 仍是 ColorOS 的旧加密数据，LineageOS 首次启动解不开，
直接落到 **ColorOS 恢复模式**。

**解法**：在恢复模式里手动「格式化数据分区」，然后重启：

1. 恢复模式 → 格式化数据分区（必要时输入屏幕验证码）；
2. 完成后重启；
3. 首启 1–3 分钟，进 LineageOS 向导。

> 恢复模式来自 boot_b 的 ColorOS ramdisk（Magisk 修补版），
> 格式化 /data 不影响已刷入的 system_b。

备选（本次未用）：`fastboot erase userdata` 可能同样不支持；
也可用稀疏全零镜像 `fastboot flash userdata`，但要写满 226GB，耗时很长。

---

## 6. 首启验证（2026-12-13 12:56）

```
sys.boot_completed          = 1
ro.build.display.id         = lineage_arm64_bvN-userdebug 13 TQ3A.230901.001
ro.build.fingerprint        = google/lineage_arm64_bvN/tdgsi_arm64_ab:13/...
ro.build.version.release    = 13
ro.product.device           = tdgsi_arm64_ab
ro.vndk.version             = 31
ro.treble.enabled           = true
ro.boot.verifiedbootstate   = orange
ro.boot.flash.locked        = 0
SELinux                     = Enforcing
/data                       = 226G，已用 2.5G，可用 223G
OPPO/heytap/coloros 包      = 0
Wi-Fi                       = enabled
电池                        = 100%，26.5°C
Magisk                      = /sbin/magisk，31.1:MAGISK:R
```

USB 设备为 `22D9:2769`（PHJ110），**新系统默认开启 adb**（userdebug），
无需在开发者选项里手动打开。

---

## 7. 刷后待办

1. 走完 LineageOS 向导（日期/时间 → 完成），连接 Wi-Fi；
2. ✅ **Magisk App 已重装 (31.1) 并恢复授权**（2026-12-13 13:06）：
   userdebug 可 `adb root`，直写 `policies (2000,2,0,1,0)` + 手机上手动勾选确认，
   `su -c id` = `uid=0(root)`；
3. Termux（F-Droid）+ openssh + Termux:Boot + wake-lock；
4. Debian arm64 chroot（proot-distro）或直接 Termux 跑服务；
5. Tailscale（远程 SSH）—— 后改为 Cloudflare Tunnel（cloudflared，见 `docs\03` 12-14 条）；
6. 验证相机/蓝牙/传感器等 —— GSI 下相机大概率不可用（原厂 camera HAL 绑定）。

---

## 8. 回滚

| 目标 | 操作 |
|---|---|
| 回 ColorOS | EDL 整盘写回 `raw\super_stock_a20_20261213.bin`（11.7GB，写后全量校验），再刷回 stock `boot_b`/`vbmeta_b` |
| 只换 GSI | 重新 `adb reboot fastboot` → resize → `flash system_b` → 格式化 data |
| 回到 root 的 ColorOS | super 回滚 + `--flash-partition boot_b=raw\magisk_patched_boot_b_20261213.img` |

> super 整盘写回会覆盖 `system_b` 的 GSI 和所有逻辑分区元数据，
> 必须用 EDL（fastbootd 只能写逻辑分区，不能整体重写 super 元数据）。
