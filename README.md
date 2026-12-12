# PHJ110 Root / 刷机项目

> 目标：解锁 bootloader → 备份 → 刷 Treble GSI 原生系统（Android 13，arm64-ab）
> 当前阶段：**阶段 1 已完成 —— 结论：纯软件路线全部堵死，只剩「拆机进 BROM」**
> 最后更新：2026-12-12 11:50（手机已回到 Android，系统完好）
>
> **先读这个：** [`docs\05-解锁可行性结论.md`](docs/05-解锁可行性结论.md)

## 已确认决策（2026-12-12 机主确认）

| 项 | 决定 |
|---|---|
| 最终目标 | 刷 **GSI 原生系统**（不是保留 ColorOS） |
| 数据 | 可以全部清空（已备份） |
| 风险 | 接受，且有备用机 |
| 因此路线 | 官方解锁（若可行）→ 否则 **MTK BROM / mtkclient** → 全盘备份 → 解锁 → GSI |

---

## 1. 设备速览

| 项目 | 值 |
|---|---|
| 品牌 / 型号 | OPPO **PHJ110**（市场名 **OPPO A58 5G**；内部名 PHJ110H1 / 硬件 OP526D） |
| 序列号 | `XWX4F6CUJJVCZX4X` |
| 系统 | ColorOS **13.0**（V13.0.0）/ Android **13**（SDK 33） |
| 构建号 | `PHJ110_11_C.20`（`PHJ110A1_11.C.20_1200_202604142212`） |
| 构建日期 | 2026-04-14，安全补丁 2026-01-01 |
| SoC | MediaTek **MT6833G**（Dimensity 700 系） |
| 内核 | 4.19.191+ aarch64 |
| 存储 | 256 GB（userdata 226 GB） |
| 分区方案 | A/B + 动态分区（super）+ AVB 1.2 |
| 区域 | CN（国行，`ro.vendor.oplus.regionmark=CN`） |
| 引导安全 | verified boot `green`、bootloader `locked`、dm-verity `enforcing` |
| OEM 解锁 | `sys.oem_unlock_allowed=0`（开关未开 / 可能被隐藏） |

## 2. 已确认的关键结论

> 完整证据见 `docs\05-解锁可行性结论.md`。

1. **bootloader 是锁死的**，且 AVB / dm-verity 全开 —— 任何刷写前必须先解锁。
2. **`adb reboot bootloader` 进的是 OPPO 私有模式**：只枚举出 `22D9:2046` 且**只有一个 Audio 接口**，
   不是 fastboot 协议，`fastboot devices` 永远为空，约 30 秒自动回系统。
3. **`adb reboot edl` 能进 Preloader（`22D9:0006`）**，窗口 15–20 秒。
   已用 **Zadig 绑 WinUSB**，mtkclient 可以握手成功：
   `MT6833 / Target config 0x5 / SBC=True / SLA=False / DAA=True`。
4. **但 Preloader 拒绝未签名 DA**：mtkclient 的 4 种 crash-to-BROM 手法全部返回
   `upload_data failed: 0x1d18`，从未出现 BROM 设备（`0E8D:0003`）。
   这是 modern OPPO A 系列通病（mtkclient issue #319 / #256 / #368）。
5. **`adb reboot fastboot` 能进 fastbootd**（`18D1:4EE0`），装 Google `usb_driver_r13` 后
   `fastboot devices` 正常。但 `unlocked: no`，且 fastbootd 不实现 `flashing unlock`，
   所有 `oem *` 命令都 `Unable to open fastboot HAL`。
6. **官方 OEM 解锁通道不存在**：`ro.oem_unlock_supported` 为空，
   `sys.oem_unlock_allowed=0`，开发者选项无 OEM 解锁开关。
7. **唯一出路 = 物理进 BROM**：拆机 → 断开电池 / 短接 BROM 测试点 → `0E8D:0003`。
   即使进了 BROM，`SBC=True` 也意味着 kamakiri 类漏洞可能已被修补，**成功率未知**。
8. 这台机器**没有第三方 ROM**，只能走 Treble GSI，且相机 / VoLTE / 指纹 / 人脸 /
   银行 App（银联 TSM）/ Widevine L1 大概率有损。

## 3. 阻塞项（阶段 1 已全部回答）

| # | 问题 | 状态 |
|---|---|---|
| 1 | 数据可清空？ | ✅ 已确认：可以 |
| 2 | 目标？ | ✅ 已确认：GSI 原生系统 |
| 3 | 风险接受度？ | ✅ 已确认：接受，有备用机 |
| 4 | 有没有「OEM 解锁」开关 / 官方深度测试？ | ✅ **已确认没有**：`ro.oem_unlock_supported` 为空、`sys.oem_unlock_allowed=0`、fastbootd 无解锁命令 |
| 5 | 纯软件能否进 BROM？ | ✅ **已确认不能**：4 种 crash 手法全 `0x1d18` |
| 6 | fastbootd 能否刷写？ | ✅ 能连、不能写：`unlocked: no`，`flashing unlock` 不支持 |
| 7 | 是否愿意拆机？ | ⏳ **当前唯一阻塞项**，需机主决定（见 `docs\05`） |

## 4. 目录结构

```
D:\dev_root\PHJ110\
├─ README.md                    ← 本文件（项目总览 / 进度 / 决策）
├─ docs\
│  ├─ 01-设备分析.md             ← 完整硬件 / 系统 / 分区 / 安全状态
│  ├─ 02-方案与风险.md           ← 三条路线对比、决策树、风险评估
│  ├─ 03-操作日志.md             ← 已执行命令 + 结果 + 结论（断点续做依据）
│  ├─ 04-命令速查.md             ← 常用 adb / fastboot / mtkclient 命令
│  ├─ 05-解锁可行性结论.md       ← 为什么免费软件路线堵死，A/B/C 三条路
│  ├─ 06-免拆解锁路线.md         ← UnlockTool PRELOADER AUTH（付费对照）
│  ├─ 07-USBDL与BROM尝试记录.md  ← 寄存器探测、misc_lock 卡点全记录
│  ├─ 08-移交文档-2026-12-12.md  ← ★最新：降级+DA移植+解锁现状与卡点，接手先读
│  └─ patches\mtkclient_local.patch ← 对 mtkclient 的 2 处本地补丁
├─ raw\
│  ├─ device-properties.txt     ← adb shell getprop 全量转储
│  ├─ partitions-by-name.txt    ← /dev/block/by-name 全量
│  ├─ df.txt                    ← 挂载 / 容量
│  ├─ packages-all.txt          ← 全部包名
│  ├─ packages-user.txt         ← 第三方包名
│  ├─ misc.txt                  ← uptime / uname
│  ├─ bootloader-usb.txt        ← bootloader 模式 USB 描述符
│  ├─ fastboot-getvar-all.txt   ← fastbootd 全量变量（290 行）
│  ├─ mtk-printgpt.log          ← mtkclient 握手 + crash 失败日志
│  ├─ crash-mode-{1,2,3}.log    ← 三种 crash 手法日志
│  ├─ edl-loop.log              ← EDL 循环触发记录
│  └─ brom-monitor{,2}.log      ← USB 枚举监控记录
├─ tools\
│  ├─ mtkclient\                ← bkerler/mtkclient v2.1.4（含 MT6833 payload）
│  ├─ downloads\
│  │  ├─ zadig-2.9.exe          ← 已用于给 Preloader 绑 WinUSB ✅
│  │  ├─ usb_driver_r13.zip     ← Google 官方 USB 驱动
│  │  └─ google_usb\            ← 解压后（android_winusb.inf 含 18D1:4EE0）✅
│  └─ drivers\mtkpreloader.inf  ← 自签 INF（未签名，pnputil 拒绝，改用 Zadig）
└─ scripts\
   ├─ collect-info.ps1          ← 一键重新采集设备信息
   ├─ fastboot-probe.ps1        ← 带 USB 枚举监控的 bootloader 探针
   ├─ edl-loop.ps1              ← 循环 `adb reboot edl`（配合 Zadig 抢窗口）
   └─ try-crash-modes.ps1       ← 依次试 mtkclient crash 模式并检测 BROM
```

> 已装驱动：`oem137.inf`（Google Android USB，绑 `18D1:4EE0` fastbootd）、
> WinUSB（绑 `22D9:0006` Preloader）。
> Python 环境：`.venv\Scripts\python.exe`（mtkclient 依赖已装）。

## 5. 恢复现场（中断后从这里继续）

1. 手机用 USB 连电脑，确认 `adb devices` 能看到 `XWX4F6CUJJVCZX4X  device`。
   看不到就先在手机上重新允许「USB 调试」。
2. 读 `docs/03-操作日志.md` 最后一条，确认上次做到哪一步。
3. 读 `docs/08-移交文档-2026-12-12.md`（最新状态与卡点），细节看 `docs/07`。
4. 如果手机进了 bootloader / fastbootd 且卡住：**长按电源键 10–15 秒**强制重启。

## 6. 当前状态（2026-12-12 晚，详见 `docs\08`）

| 项 | 状态 |
|---|---|
| 固件 | **已降级 PHJ110_11_A.20（Android 12，补丁 2023-06-05）**，当前槽位 b |
| DA 读写 | ✅ 已通：GeekFlashTool 2025 MT6833 DA1/DA2 移植包（`tools\downloads\MT6833_geek_2025_sig0.bin`） |
| seccfg | ✅ 已写 critical 解锁（lock=3, dmv=1），LK 出现 dm-verity 警告 |
| preloader | 🔧 已刷补丁版（硬锁标志清零），原版在 `raw\boot1_backup.bin` |
| 解锁结果 | ❌ `unlocked: no` 仍未过——疑似还差 RPMB 锁或其他校验源，见 `docs\08` 第 4 节 |
| 开机注意 | 每次开机 dm-verity 警告页需**轻点电源键**继续；Preloader 僵死时电源+音量上回桌面 |

### 剩余路线（按优先级，详见 docs\08 第 4 节）

1. fastbootd 实测真锁/假锁（试刷 logo、`oem unlock`）。
2. 编译 GeekFlashCore CLI 或跑 GeekFlashTool GUI 做对照解锁（含 RPMB 步骤）。
3. 按 Penumbra2 扩展协议读写 RPMB 锁块（payload 在 `tools\downloads\penumbra_payloads\`）。
4. dump `lk_a` 逆向 LK 的锁状态校验点。
