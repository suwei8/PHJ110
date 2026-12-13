# 13 · IMS/VoLTE 机制取证（ColorOS 运行时）与 GSI 修复路线

> 2026-12-13 晚。目标：回答“为什么 ColorOS 能打电话/收发短信，而
> LineageOS 20 GSI 不能”，并给出一条可执行的修复路线。
> 本轮把设备从 GSI 刷回 ColorOS，抓到了完整的 IMS 运行时链路。
>
> 证据原始文件：`raw\diag\coloros_fx1.txt` ~ `coloros_fx4.txt`、
> `coloros_apns.xml`（本地留档，未入库）、`scripts\ims_probe.sh`。

---

## 0. 给下一位接手的人（TL;DR）

> 零上下文接手先读 `docs\14-交接说明.md`（环境准备、刷机命令、第一条指令），
> 本文只讲 IMS 这一块的技术细节。

1. **原厂 IMS 不在 AP 侧**：ColorOS 上没有任何 `imsa`/`rcs`/`clientapi`
   IMS HAL 服务（`lshal` 可证），SIP 栈跑在**基带（modem）**里。
   AP 侧只负责“用 AT 命令把 modem 的 IMS 打开 + 建 IMS PDN + 把 P-CSCF 交给 modem”。
2. 之前“缺 `vendor.mediatek.hardware.imsa@1.0::IImsa` 所以无解”的结论**不成立**：
   原厂能打电话的机器上也没有这个 HAL。
3. ColorOS 的完整链路（AT 级）已经抓全，见第 2 节。**打电话就是普通 `ATD`**，
   modem 自己走 VoLTE —— 这对 GSI 是个好消息：只要让 modem 注册上 IMS，
   AOSP 的普通拨号路径就有机会直接可用。
4. GSI 上缺的环节大概率在“框架能力评估 → `ImsConfigImpl.setFeatureValue`
   → `AT+EIMSCFG`”这一段（详见第 3 节），需要回家后按第 4 节验证。
5. 设备当前已刷回 ColorOS 且通话正常，**没有 root**。下一轮先决定
   “回 GSI 做实验”还是“先 root ColorOS 当保底”（见第 5 节路线对比）。

---

## 1. 当前设备与仓库状态（2026-12-13 22:15）

| 项 | 状态 |
|---|---|
| 系统 | ColorOS 12 / `OPPO/PHJ110H1/OP526D:12/SP1A.210812.016/S.202306141917` |
| 版本 | `PHJ110_11_A.20`（2023-06-14） |
| Bootloader | 已解锁（`ro.boot.flash.locked=0`，橙字警告仍在） |
| dm-verity | 关闭（GSI 阶段刷过 `--disable-verity --disable-verification` 的 vbmeta，未恢复） |
| Root | **无**（`su` 不存在；boot_b 未重新打 Magisk） |
| super 逻辑分区 | 已重建 11 个原厂分区 + 刷回 stock `system_b`（见 `scripts\restore_coloros.ps1`） |
| 通话/短信 | 正常（用户实测） |
| `/data` | 未格式化，直接沿用 GSI 时的数据仍能启动；若下次恢复遇到解密/恢复模式，按 `docs\10` 第 5 节格式化 |
| 仓库 | 本轮新增 `docs\13`、`scripts\restore_coloros.ps1`、`scripts\ims_probe.sh`、`scripts\ozip_extract.py` 等 |

> 本地大文件（不入库）：`raw\ota\*.img`（约 12GB，OTA payload 提取物）、
> `D:\ColorOSData\...A.20...ozip`（5.7GB）、GSI 镜像与 Magisk 修补 boot。
> 换机器后按第 6 节重新下载/提取。

---

## 2. 原厂 IMS 到底跑在哪（ColorOS 运行时证据，已确认）

### 2.1 进程与 binder 服务

```
com.android.phone   pid 5502  uid 1001  （带 MTK/OPPO 扩展：ImsManagerIM、MtkImsManagerIM、
                                         oplus_telephony_ext、phoneEx）
com.mediatek.ims    pid 7023  uid 1001  （ImsService，/system/priv-app/ImsService/ImsService.apk，
                                         versionCode=31 targetSdk=31 versionName=12，
                                         被 com.android.phone 以 MtkDynamicImsService 绑定）
mtkfusionrild       pid 1632  （vendor RIL；IMS 的 AT 收发、EIMS PDN/URC 处理都在这里）
```

`service list` 关键项：

```
mtkIms              com.mediatek.ims.internal.IMtkImsService
phoneEx             com.mediatek.internal.telephony.IMtkTelephonyEx
oplus_telephony_ext com.android.internal.telephony.IOplusTelephonyExt
telephony.mtkregistry com.mediatek.internal.telephony.IMtkTelephonyRegistryEx
telephony_ims       android.telephony.ims.aidl.IImsRcsController
ISubsysRadio        com.oplus.telephony.ISubsysRadio
```

`lshal`：**没有任何 IMS HAL**。只有 radio 系列：

```
android.hardware.radio@1.x::IRadio/imsAospSlot1, imsAospSlot2
vendor.mediatek.hardware.mtkradioex@3.0::IMtkRadioEx/imsSlot1, imsSlot2,
    mtkRcs1, mtkRcs2, mtkCap1/2, mtkSe1/2, mtkSlot1/2 ...
```

> 结论：IMS 的“控制面”就在 `mtkfusionrild` + modem 里；
> `com.mediatek.ims`（Java）只做配置与呼叫 API 适配。

### 2.2 开机 IMS 时序（AT 通道实录，2026-12-13 00:04:50）

> 时间戳是 RTC 未同步前的 `01-01 00:04`；`AT>` 由 mtkfusionrild 记录。

```text
ImsManagerIM(5502): changeMmTelCapability ... enable voice/video ...
ImsConfigImpl(7023): setFeatureValue(3,18,0)  / (0,13,1) / (6,20,1) ...
AT> AT+EIMSRCS=0,0
AT> AT+EIMSCFG=1,0,0,0,1,1
AT> AT+EIMSCFG=3,0,0,0,1,1
AT> AT+EIMSCFG=3,1,0,0,1,1
AT> AT+EIMSCFG=3,3,0,0,1,1

AT< +EIMSPDN: "notify", 1, 1, "ims",100,0,1,36.8.135.108.0.0.0.0.0.0.0.0.0.0.136.136
RmcDcImsDc2ReqHandler(1632): activate pdn type is ims, slotid 0, interfaceID 100
RmcDcImsDc2ReqHandler(1632): updated vendor.ims.eims.pdn.info= ims_0_100,
AT> AT+EIMSPDN= "confirm", 1, 0

AT< +EIMSPDIS:2,1,5,"ccmni0"
AT> AT+EIMSPDIS= 2, 5, 0
AT< +EIMSPDIS:3,1,2,"ccmni0"
AT> AT+EIMSPDIS= 3, 2, 0

AT< +EIMSREGURI=***
AT< +ESIPREGINFO=***
AT< +CIREG: 2,1,d
AT< +ESIPCPI: 1,0,0,1,0,""        （SIP 保活/状态）
```

紧接着框架把 IMS PDN 建起来（**走普通数据通道，不是 IMS HAL**）：

```text
AT> AT+EAPNACT=1,"ims","ims",0,,"dnn=ims",,0
```

拨号（21:58 实测）：

```text
AT> ATD=<number>          （RIL_CMD_READER_2，普通语音通道）
AT> AT+CHLD=11            （挂断）
```

呼叫过程中的 SIP 状态由 `+ESIPCPI` 上报（例如 `1,1,1,1,183` 振铃、
`1,0,0,4,0,"User ends call"`）；**没有** `AT+EIMSDIAL` 之类专用拨号命令。

### 2.3 IMS PDN / P-CSCF（`dumpsys telephony.registry`）

```
[ApnSettingV7] IMS, 3469, 46009, ims, ... protocol=IPV4V6,
  type=ims
state: CONNECTED, transport: WWAN, id: 100, network type: NR
InterfaceName: ccmni0
PcscfAddresses: [ /2408:8143:2001:100::26, /2408:8143:2001:101::46 ]
```

关键属性：

```
vendor.ims.eims.pdn.info = ims_0_100,
gsm.ims.type0            = volte
persist.vendor.mtk.volte.enable       = 1
persist.vendor.mtk.vonr.enable        = 1
persist.vendor.mtk_dynamic_ims_switch = 1
persist.vendor.volte_support          = 1
persist.vendor.ims_support            = 1
persist.vendor.mims_support           = 2
persist.vendor.mtk_ct_volte_support   = 3
persist.vendor.radio.volte_state      = 1
ro.vendor.md_auto_setup_ims           = 1
ro.vendor.md_mims_support             = 2
ro.build.display.id_ims               = PHJ110_11_A.20_230614
```

ColorOS 还默认打开了大量 IMS 日志开关（`persist.log.tag.ImsService=I` 等），
调试 GSI 时值得照抄。

### 2.4 一个反直觉点：carrier config 里 VoLTE 是 false

工作正常的 ColorOS 上，`dumpsys carrier_config` 仍是：

```
carrier_volte_available_bool   = false
carrier_volte_provisioned_bool = false
```

真正让 VoLTE 生效的是 MTK/OPPO 自己的判定（`MtkImsManagerIM` 日志）：

```
Volte, isVolteResourceSupport:true, isVonrResourceSupport:true,
isCarrierConfigSupport:true, isGbaValidSupport:true,
isFeatureEnableByPlatformExt:true, isPSsupport:true
```

> 所以“只把 carrier config 的两个 bool 改成 true”不是正确的开关；
> GSI 上之前那样改没用，是符合预期的。

### 2.5 APN

ColorOS 里 IMS PDN 使用的就是普通 APN 条目：

```
apn=ims, type=ims, protocol=IPV4V6, roaming_protocol=IPV4V6
（无用户名/密码）
```

对应 `AT+EAPNACT=1,"ims","ims",...`。

---

## 3. GSI 上到底缺什么（差距分析）

GSI 上已确认的现象（上一轮）：

- `com.mediatek.ims/.MtkDynamicImsService` 能被绑定，日志出现
  `MMTELFEATURE >> enableIms` → `turnOnIms phoneId=0`，随后**没有任何**
  `AT+EIMSCFG` / `+EIMSPDN` / `AT+EAPNACT`；
- 没有 IMS PDN（所有 `DataCallResponse` 的 `pcscf=[]`），
  `AT+CIREG: 2,0,0`、`AT+PSBEARER: 4096,3,0,0`；
- 拨号走 CS → CSFB 被网络拒绝（cause 18，联通已无 2G/3G）。

对照 ColorOS 的链路，断点只可能在下面几处之一：

| # | 环节 | ColorOS 提供者 | GSI 现状 |
|---|---|---|---|
| A | VoLTE 能力评估 + `changeMmTelCapability` | `com.android.phone`（MTK/OPPO 扩展 `ImsManagerIM`） | AOSP `ImsManager` 有标准路径，但无 MTK 扩展 |
| B | `setFeatureValue` → `AT+EIMSCFG` | `com.mediatek.ims` 的 `ImsConfigImpl`（通过 `mtkIms`/radio 下发） | IMS APK 能起，但未见下发 |
| C | `+EIMSPDN` → 建 IMS PDN | 框架 `DcTracker`（`AT+EAPNACT`） | 无 PDN |
| D | `+EIMSPDIS` → 把 P-CSCF 交给 modem | `mtkfusionrild`（vendor，两边相同） | 无 PDN 就无输入 |
| E | modem SIP 注册 → `+EIMSREGINFO` | modem | 未发生 |

最可能的根因：**B 断了**。`ims-mtk-s.apk` 是给 vendor Android 12（S）用的
MTK ImsService；GSI 是 Android 13（T）。如果 `ImsConfigImpl` 依赖的
AIDL/框架方法在 T 上签名变化，`setFeatureValue` 会静默失败（日志里
只看到 `turnOnIms`，没有 `AT+EIMSCFG`）。

> 注意：PHH 的 IMS APK 命名是按 **vendor** 版本（p/q/r/s），
> `treble.phh.me` 目前没有 `ims-mtk-t.apk`；`ims-mtk-u.apk` 是更新的。
> 这不是“换个 APK 就必然好”，但值得先验证 B 是否断在这里。

其他可能：

- GSI 的 IMS APK 是普通 data 应用（非 `/system/priv-app`），
  `android.uid.radio` 的签名/权限可能不完整（本次日志显示它确实以 uid 1001 运行，
  但 `priv-app` 专属权限仍可能缺失）；
- 缺 `mediatek-ims-*.jar` / `com.mediatek.ims.config.xml` 等 system 侧文件；
- APN 列表缺 `ims`（需回家确认 GSI 的 `/system/etc/apns-conf.xml`）。

### 已知死路（不要再走）

1. `vendor.mediatek.hardware.imsa@1.0::IImsa`：原厂工作机也没有，**伪需求**。
2. `volte_clientapi_ua`：缺 64 位 `libvolte_core_shr.so`，全盘/OTA 都没有。
3. `volte_rcs_ua` / `rcs_volte_stack`：无 init rc、无 socket，手动跑即退出/ASSERT。
4. `my_heytap` / `my_preload`：已提取挂载确认，无 IMS/RCS 内容。
5. 只改 `carrier_volte_available_bool` / `carrier_volte_provisioned_bool`：
   原厂 false 也能打，不是开关。
6. 找 AP 侧 IMS HAL 二进制：不存在。

---

## 4. 回家后的验证清单（回 GSI 后按顺序做）

### 4.1 回到 GSI

前提：GSI 镜像（本地 `tools\downloads\lineage-20.0-20251021-arm64_bvN.img`，
2,242,465,792 B，SHA-256 `ed058127…baf4`；来源 AndyYan
`andyyan-gsi/lineage-20-td`）。换机器没有镜像时先重新下载并核对 SHA-256。

```powershell
adb reboot fastboot
powershell -ExecutionPolicy Bypass -File scripts\flash_gsi.ps1 `
  -Image tools\downloads\lineage-20.0-20251021-arm64_bvN.img `
  -Vbmeta raw\vbmeta_b_stock_20261213_120921.bin -Wipe
# 进恢复模式格式化 /data（fastbootd 的 -w 在本机无效，见 docs\10 第 5 节）
# 首启后重装 Magisk / 恢复 su（docs\09、docs\03 的 13:06 节）
```

### 4.2 抓 IMS 链路（关键）

设备 root 后：

```powershell
adb push scripts\ims_probe.sh /data/local/tmp/ims_probe.sh
adb shell "su -c 'sh /data/local/tmp/ims_probe.sh > /data/local/tmp/ims_probe1.txt 2>&1'"
adb pull /data/local/tmp/ims_probe1.txt raw\diag\gsi_ims_probe_before.txt
```

然后拨一次 `10010`，立刻再抓一次：

```powershell
adb shell "su -c 'sh /data/local/tmp/ims_probe.sh > /data/local/tmp/ims_probe2.txt 2>&1'"
adb pull /data/local/tmp/ims_probe2.txt raw\diag\gsi_ims_probe_after_call.txt
```

重点看：

```text
AT+EIMSRCS / AT+EIMSCFG        → 有没有下发（判断 B 是否断）
+EIMSPDN: "notify"             → modem 有没有要求建 IMS PDN
AT+EAPNACT ... "ims"           → 框架有没有建 IMS PDN
+EIMSPDIS / AT+EIMSPDIS        → P-CSCF 有没有交给 modem
+EIMSREGINFO / +ESIPREGINFO    → SIP 有没有注册
vendor.ims.eims.pdn.info       → 应为 ims_0_100, 之类
getprop gsm.ims.type0          → 原厂为 volte
```

### 4.3 判定分支

| 观察 | 结论 | 下一步 |
|---|---|---|
| 有 `AT+EIMSCFG`，无 `+EIMSPDN` | 配置下发成功但 modem 没建 PDN | 查 APN/`AT+EAPNACT`，试手动 `AT+EAPNACT` |
| 有 `+EIMSPDN`，无 `AT+EAPNACT` | 框架没建 IMS PDN | 补 `ims` APN / 让 AOSP 发起 IMS PDN；或走 ATCI |
| 两者都没有 | B 断了（APK/JAR/AIDL/权限） | 试 A13 捐赠 ROM 的 ImsService（路线 2），或 ATCI 手动下发（路线 3） |
| 全部有、已注册、仍不能打 | 呼叫路由/音频问题 | 抓 `ATD` 与 `+ESIPCPI`，再评估 |

### 4.4 ATCI 低层通道（本轮新发现，重点线索）

ColorOS（以及 GSI，vendor 相同）上存在：

```
/dev/socket/rild-atci        （mtkfusionrild 的 ATCI 通道）
vendor.mediatek.hardware.atci@1.0.so
vendor.mtk.atci.boot_completed = 1
```

理论上 root 后可以直接往 `rild-atci` 发 `AT+EIMSRCS/AT+EIMSCFG/AT+EAPNACT`，
绕开 Java 侧的断点。回家第一件事：

```sh
su -c 'ls -l /dev/socket/rild-atci'
su -c 'toybox nc -U /dev/socket/rild-atci'   # 如果 toybox nc 支持 -U
```

注意：协议（是否有长度前缀/回显/权限）未知，需要先只读探测；
发错 AT 最多影响 modem 状态，重启可恢复，但不要在通话中做。

---

## 5. 三条路线（按推荐顺序）

### 路线 1（首选，成本最低）：确认断点 + ATCI 小守护进程

1. 按第 4 节确认断点；
2. 若 modem 只差 `AT+EIMSCFG`/`AT+EAPNACT`，做一个 Magisk 模块：
   - `post-fs-data.sh` 开机等 `sys.boot_completed`；
   - 通过 `rild-atci` 发送 ColorOS 同款 AT 序列；
   - 监听/忽略 `+EIMSPDN`（mtkfusionrild 已自动 confirm）；
   - 建 IMS PDN（`AT+EAPNACT`）并让 `mtkfusionrild` 完成 P-CSCF 下发；
3. 用 `ATD` 验证 MO/MT 通话与短信；
4. 成功后再考虑持久化/开机顺序/异常恢复。

风险：ATCI 协议未验证；即使 modem 注册，AOSP 侧的呼叫状态/音频仍可能需要适配。
但这是唯一有机会“不改 system 就恢复原生 VoLTE”的路线。

### 路线 2：移植 Android 13 的 MTK IMS 栈

- 从一台 Android 13 + MT6833 的 ColorOS/realme UI 机型提取：
  `/system/priv-app/ImsService/ImsService.apk`、`mediatek-ims-*.jar`、
  `com.mediatek.ims.config.xml`、相关 `privapp-permissions`；
- 用 Magisk 模块挂到 `/system`（`/system/priv-app/...`、`/system/framework/...`）；
- 风险：ColorOS 13 的 **phone 侧**（`TeleServiceMtk`/`ImsManagerIM`）仍然无法搬到
  LineageOS 的 phone 进程；如果 B 的触发依赖 phone 侧，这条路线可能只解决一半。
- 只有在路线 1 证明“Java 侧完全没救”时才值得投入。

### 路线 3（保底）：ColorOS + Magisk root

- ColorOS 12 A.20 已能通话/短信/VoLTE；
- 用 Magisk 修补 `boot_b` 即可 root（`docs\09`），保留 OPPO 的 IMS；
- 调试体验不如 LineageOS，但稳定、可日常；
- 可与 GSI 双系统式使用：日常用 ColorOS，开发时刷 GSI（但要来回格式化/恢复，成本高）。

---

## 6. 本轮新增/更新的脚本

### 6.1 `scripts\restore_coloros.ps1`（新）

从 OTA payload 提取的原厂镜像，**在 fastbootd 里重建 11 个逻辑分区并刷回
stock `system_b`**，不需要 11.7GB 的 super 整盘镜像。

```powershell
adb reboot fastboot
powershell -ExecutionPolicy Bypass -File scripts\restore_coloros.ps1
# 可选：-DryRun / -SkipSystem / -Slot b
```

流程：

1. `fastboot create-logical-partition <name>_b <原厂 size>`；
2. `fastboot flash <name>_b raw\ota\<name>.img`；
3. `fastboot flash system_b raw\ota\system.img`；
4. `fastboot reboot`。

实测：11 个分区 + system 全部写入成功；`my_stock_b` 偶发首次
`resize/flash` 失败，脚本已加一次重试（见第 7 节注意事项）。

### 6.2 `scripts\ims_probe.sh`（新）

设备侧 IMS 取证脚本（root 可选）：dump 属性、进程、lshal、binder 服务、
APN、`dumpsys telephony.registry` 里的 IMS/PDN、AT 日志、ATCI socket 等。
用法见第 4.2 节。

### 6.3 `scripts\ozip_extract.py`（已有）

按分区名从 `payload.bin` 提取镜像：

```powershell
.venv\Scripts\python.exe scripts\ozip_extract.py list raw\ota\payload.bin
.venv\Scripts\python.exe scripts\ozip_extract.py extract raw\ota\payload.bin system raw\ota\system.img
```

本轮补提取：`my_engineering my_company my_carrier my_region product
vbmeta vbmeta_system vbmeta_vendor`（其余早前已提取）。

---

## 7. 注意事项 / 坑

1. **fastbootd 的 `fastboot -w` 无效**（OPPO 未导出 wipe 任务），清 data 必须进恢复模式。
2. `create-logical-partition` 后再 `flash`，OPPO fastbootd 会把分区 resize 到镜像大小；
   `my_stock_b`（1.8GB）偶发失败，重试一次即可。
3. 恢复 ColorOS 后 `/data` 可能仍是 GSI 数据：本次可直接启动；
   若遇到“恢复模式/无法解密”，格式化数据分区。
4. 橙字警告（dm-verity 关闭）会一直在；不影响使用。
5. 本机 `adb shell` 在 PowerShell 下多参数 + 引号会被吞，**复杂命令请写成
   `.sh` 推到 `/data/local/tmp` 再执行**（本轮所有取证脚本都是这么做的）。
6. GitHub remote URL 里内嵌了 PAT，**用户应尽快吊销轮换**（凭据不在仓库文件里）。

---

## 8. 证据文件索引（本地）

| 文件 | 内容 |
|---|---|
| `raw\diag\coloros_fx1.txt` | 进程/服务/lshal/props/telephony.registry/carrier config/AT 总览 |
| `raw\diag\coloros_fx2.txt` | `AT+EIMSRCS/EIMSCFG/EIMSPDN/EIMSPDIS`、APN、IMS APK 信息 |
| `raw\diag\coloros_fx3.txt` | AT 上行频率、`ATD`/`AT+CHLD`、binder 服务全表 |
| `raw\diag\coloros_fx4.txt` | 开机 00:04:40–00:05:10 的完整 IMS 时序（最关键） |
| `raw\diag\coloros_apns.xml` | ColorOS `apns-conf.xml`（1.2MB，未入库） |
| `raw\diag\atci_probe.sh` + 输出 | `/dev/socket/rild-atci` 探测 |
| `raw\diag\coloros_ims.sh` / `coloros_ims2.sh` | 第一轮 IMS 取证脚本 |
| `raw\diag\gsi_ims_probe_*.txt` | 回家后在 GSI 上抓的对比数据（待生成） |

---

## 9. 一句话交接

> 原厂是“基带侧 IMS + vendor RIL 做脏活”；GSI 的问题不是缺 HAL，
> 而是 AP 侧没能把 `AT+EIMSCFG` 和 IMS PDN 这一步走完。
> 先回 GSI 抓一次 `AT+EIMSCFG/+EIMSPDN/AT+EAPNACT`，再决定走
> ATCI 守护进程（首选）还是移植 A13 IMS 栈；ColorOS+Magisk 是保底。

---

## 10. 换机器接手（2026-12-13 22:4x 存档）

本轮所有结论已提交并推送到 `main`：**`951e647`**
（`docs/03` 追加日志、`docs/13` 本文、`scripts/restore_coloros.ps1`、
`scripts/ims_probe.sh`、`scripts/ozip_extract.py`、`.gitattributes` 强制 `*.sh` 为 LF）。

新机器上：

```powershell
git clone https://github.com/suwei8/PHJ110.git
cd PHJ110
# 大文件不在仓库里，需要时重新准备：
#   1) GSI 镜像 tools\downloads\lineage-20.0-20251021-arm64_bvN.img（SHA-256 见 docs\10）
#   2) 若要再刷回 ColorOS：ColorOS A.20 的 .ozip → scripts\ozip_extract.py 提取 raw\ota\*.img
#      （ozip 解密密钥/流程见 docs\04、docs\10；GitHub 上没有 ozip 本身）
```

设备侧首选脚本就是 `scripts\ims_probe.sh`（无 root 也能跑大部分）：

```powershell
adb devices
adb push scripts\ims_probe.sh /data/local/tmp/ims_probe.sh
adb shell "su -c 'sh /data/local/tmp/ims_probe.sh > /data/local/tmp/ims_probe1.txt 2>&1'"
adb pull /data/local/tmp/ims_probe1.txt raw\diag\gsi_ims_probe_before.txt
```

阅读顺序建议：本文第 2 节（原厂怎么工作）→ 第 3 节（GSI 缺哪一环）→
第 4.3 节判定分支；不要重走第 3 节“已知死路”。
