# AG 接手启动提示词（PHJ110 解锁任务）

> **2026-12-13 归档说明：本文的任务已经完成。**
> 免拆机解锁 ✅、Magisk root ✅，当前进入 GSI / 服务器化阶段。
> 新接手请先读 `docs\09-解锁与Root实录.md`（可复现配方）和 `README.md`；
> 本文保留作为"任务尚未完成时"的提示词模板与历史记录。

> 把下面「提示词正文」整段贴给新 AG 即可。环境已就绪细节在仓库 `docs/08-移交文档-2026-12-12.md`，接手顺序：先读本文 → 读 `docs/08` → 按第 5 节清单核验现场状态。

---

## 提示词正文（从这里开始复制）

```text
你接手一个 OPPO PHJ110（A58 5G，MT6833 天玑700）的免拆机解锁任务，工作目录就是本仓库根目录（先用 pwd/git log 确认，本文路径以此为准）。

【目标】最终拿到 root（Magisk）并刷 Treble GSI 原生安卓。约束：不拆机、不买付费工具/账号、不 OTA 升级（会回到 C.20 破坏现有条件，除非解锁已完成）。数据可清，已备份。

【必读文档，按序】
1. docs/08-移交文档-2026-12-12.md（最新状态、卡点、环境重建、命令模板——先读完再动手）
2. docs/07-USBDL与BROM尝试记录.md（Preloader 寄存器探测与 misc_lock 卡点细节）
3. README.md 第 6 节（当前状态速览）

【当前已确认状态，不要重走弯路】
- 固件已官方降级到 PHJ110_11_A.20（Android 12，补丁 2023-06-05），当前槽位 b。这一步不要重复做，也不要升级。
- DA 读写已通：tools\downloads\MT6833_geek_2025_sig0.bin（GeekFlashTool 2025 MT6833 DA1/DA2 移植进 oplusD3 模板，构建命令在 docs/08 第3节）。已验证可 printgpt、可读写分区。
- seccfg 已用 `da seccfg unlock --critical` 写入（lockstate=3, dm_verity=1，SEJ 签名已回读核对），每次开机出现 dm-verity corruption 警告（需轻点电源键继续）——这是生效证据，不是故障。
- preloader 已刷入补丁版（硬锁标志清零，文件 preloader_path\boot1_patched.bin）；原版在 raw\boot1_backup.bin，seccfg 原版在 raw\seccfg_backup.bin。
- 唯一未决：fastboot getvar unlocked 仍为 no。疑似还差 RPMB 锁状态（GeekFlashCore 有 rpmb-lock 流程，但其 CLI 要求 XML DA + Penumbra2 扩展）或其他校验源。老协议已全域扫描 RPMB 0–32MB 未找到 SECR 魔数锁块；ExtRpmb 新协议帧在 mtkclient 自带扩展下被拒（0xFFFE），需换 Penumbra2 扩展（payload 在 tools\downloads\penumbra_payloads\，帧格式参考 tools\downloads\geekcore 源码 MtkDaExtension.cs）。

【现场核验（动手前先做完，手机就在你手边，USB 已连本机）】
1. 跑 `adb devices`：若 unauthorized，在手机上点「允许 USB 调试」后复查；若无设备，检查 USB 线/接口，手机可能在 Preloader 黑屏（长按电源20秒或电源+音量上回桌面，dm-verity 界面轻点电源）。
2. `adb shell getprop ro.build.display.id` 确认是 PHJ110_11_A.20（不是则停下汇报，不要继续写分区）。
3. 环境检查：.venv 是否存在（不存在按 docs/08 第5节重建：建 venv、clone mtkclient 到 tools\mtkclient、git apply docs\patches\mtkclient_local.patch、Zadig 给 22D9:0006 绑 WinUSB、Google 驱动给 fastbootd）。
4. 用 DA 重读 seccfg 和 boot1 与 raw\ 备份/补丁文件比对（scripts\mtk_run.ps1 + scripts\bindiff.py），确认设备上当前就是「seccfg=3/1 + 补丁 preloader」组合仍在，排队写操作前先汇报核验结论。

【推进顺序（每步做完向我汇报结果再继续，不要一口气跑完）】
1. 状态核验（见上）。
2. fastbootd 真锁测试：`adb reboot fastboot` 后试 `fastboot oem unlock` 与 `flashing get_unlock_ability`，并谨慎试刷 logo 分区验证是否真锁（刷前备份该分区，能恢复）。
3. RPMB 锁：二选一推进——(a) 用仓库内 Penumbra payloads（da_x.bin/extloader_v5.bin）替换 mtkclient 扩展后，按 Geek 帧格式走 ExtRpmbInit(region=1,key=MEID派生)+ExtRpmbRead/Write 读写锁块（state 改 3，先备份原块）；(b) 装 .NET 8 SDK 编译 tools\downloads\geekcore 的 CLI 用其 rpmb/seccfg 流程（注意其 rpmb-lock 要求 XML DA，需确认本机 DA 类型）。scripts\rpmb_ops.py 里已有按 Geek 帧格式写的 --lockread/--lockwrite（当前在 mtkclient 扩展下会失败，换扩展后可用）。
4. 读 lk_a 分区（DA）做 strings 分析，定位 LK 锁状态校验到底查哪几处。
5. 对照组（可选）：GeekFlashTool GUI（资源在 tools\downloads\geek\Config.xml 有 PHJ110 条目；下载 GUI 前先用 Defender 扫描）。

【成功后收尾】getvar unlocked=yes 后：DA 读 boot_b（当前槽）→ 手机装 Magisk 修补 → fastbootd/fastboot 刷入 → 验证 root；再考虑 OTA 回 C.20 与刷 GSI（注意事项在 docs/08 第8节）。

【操作纪律】
- 每次开机遇到 dm-verity 警告必须轻点电源键（5秒倒计时，不按就关机循环）。
- Preloader 会话结束或脱同步后会僵死，必须断电重启（电源+音量上回桌面）；USB 重置救不回。
- 写任何分区前先确认备份文件在 raw\ 里且大小正确（boot1=4MB、seccfg=8MB）。
- libusb 枚举报错（USB enumeration error）是已知竞态：用 scripts\*run.ps1 的「先等 python 进入循环再触发 edl」时序，多重试几次。
- 命令输出长时用 Select-Object -Last/-First 截断；破坏性操作（写分区、格式化）前先向我确认。
- 所有工作留痕：新发现追加到 docs/03-操作日志.md（含日期和命令结果），阶段完成后更新 docs/08 或新建交接文档，并 git 提交推送（远程仓即本仓 origin）。

开始执行第【现场核验】，做完向我汇报。
```

---

## 给用户的操作说明（不用贴给 AG）

1. 在家里电脑这个已 clone 的仓库目录重开 AG 会话，把上面代码块整段粘贴发送即可。
2. 第一次核验大概率要你配合两下：手机上点「允许 USB 调试」；若手机在 Preloader 黑屏，按电源+音量上回桌面（dm-verity 界面轻点电源）。
3. 若报错缺 `.venv` 或驱动，按 `docs/08` 第 5 节让 AG 带你装（Zadig 绑驱动需要你在 GUI 里选设备点 Install）。
