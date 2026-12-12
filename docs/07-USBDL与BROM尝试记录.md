# 07 · USBDL 进 BROM 的尝试记录（2026-12-12）

> 目标：不花钱、不拆机地进 BROM（`0E8D:0003`），用 kamakiri（`mt6833_payload.bin`）
> 绕过后再走通用 DA。Poco M4 Pro（同 MT6833）在 BROM 下 kamakiri 成功过（mtkclient #197）。

## 背景结论（先行）

| 路线 | 结果 |
|---|---|
| 物理按键（音量± / 电源+音量上）插线 | 始终进 **Preloader**（`22D9:0006`），不进 BROM |
| `adb reboot edl` | Preloader（已知） |
| mtkclient crash 模式 0–3（软件 crash） | 全部 `0x1d18`，且 **mode 3 根本没执行**：`reset_to_brom` 里 `misc_lock=None`（MT6833 chipconfig 没填）→ `None+8` 异常被吞 |
| 各种 OPPO 签名 DA | 见下表 |

## OPPO 签名 DA 实测（Preloader 模式 `send_da`）

| DA 文件 | hw_code | 结果 |
|---|---|---|
| `MT6833_WO.bin`（diablosat 仓库，MT6833 专用） | 0x6833 | `DAA_SIG_VERIFY_FAILED (0x7024)` |
| `DA_BR_MT6853.bin` 改码 0x6853→0x6833 | 0x6833 | `0x7024` |
| `MT6853_DA_V4.1_oplusD3_*.bin` 改码 | 0x6833 | **未测**（文件已备好：`tools\downloads\MT6853_DA_V4.1_oplusD3_as6833.bin`） |
| 未改码的 MT6853 DA | 0x6853 | mtkclient 拒绝（`No da_loader config set up`） |

改码脚本：`scripts\da_patch.py`（只改文件头 0x6E 的 hw_code，芯片看不到文件头，
所以失败就是纯证书不匹配，不是改码破坏签名）。
DA 结构解析：`scripts\da_inspect.py`。

## Preloader 寄存器读写实测（`scripts\pl_probe.py` / `pl_brom.py`）

Preloader 的 READ32/WRITE32 有地址白名单，SRAM/DRAM 全部 `CRYPTO_INIT_FAIL (0x1000)`，
只有外设寄存器可访问。一次会话扫完三个候选块（`pl_brom.py --map`）：

- **RGU 整块 `0x10007000–0x100070FC` 全部可读写**。关键值：
  `+0x00(WDT_MODE)=0x64`、`+0x04(WDT_LENGTH)=0xe000`、`+0x08(WDT_RST)=0`、
  `+0x10=0xfff`、`+0x24=0x2c002000`、`+0x30=0x3f00f2`、`+0x34=0x3b00f0`、
  `+0x44=0x21e71`、`+0x78=0x31000`、`+0x80=0x8000a357`、`+0x84=0x800067d2`、`+0xa4=0x1`
- **`0x1001A000` 块里只有 `0x1001A080` 一个寄存器可访问**（可写可读），
  值 `0x444c0015` —— 连续多次启动后保留，是 RTC 保留区的 BOOT_MISC0 标志寄存器无疑
- `0x10002000` 块全灭

写 USBDL 标志 `0x444cfffd` 到 `0x1001A080`：成功，回读一致 ✅

## `misc_lock` 定位失败（关键卡点）

按 mtkclient 通用模式 `reset_to_brom` 需要三步：写解锁钥匙 `0xAD98` 到 `misc_lock`、
写 `1` 到 `misc_lock+8`（rst_con，让标志跨看门狗复位保留）、写魔数标志，再写
看门狗重启键 `0x1971` 到 `0x10007008`。

候选地址全部被 Preloader 拒绝（`CRYPTO_DEINIT_FAIL 0x1001`）：

| 候选 misc_lock | 推导 | 结果 |
|---|---|---|
| `0x1001A100` | MT6853/6873/6885 同值；标志 = misc-0x80 | 写拒 |
| `0x1001A0A0` | 标志 = misc-0x20（reset_to_brom 通用式） | 写拒 |

只写标志 + 看门狗复位（`0x1971` 有效，设备确实会复位）后，设备仍回 Preloader，
且标志低 16 位被 BROM 改写为 `0x0015`。即：**BROM 没认这个标志**——
推测它要求解锁序列先行（没做完就像没写过），或 MT6833 的 misc_lock 在 RGU 块内
（白名单内但没找到是哪个），或标志语义不同。

## 会话与窗口规律（血泪）

- 只有「python 已在握手循环等待 → `adb reboot edl` 触发」能在 Preloader
  15–20 秒窗口内握上；按钮进的 Preloader 因对话延迟基本错过窗口
- 一次会话断开后，Preloader **拒绝二次握手**（无限 `Handshake failed`），
  必须长按电源 20 秒断电重启；USB disable/enable 救不回来
- 定义文件：`scripts\pl_brom.py`（`--go --force --reenable --misc <addr>`，
  写完标志复位后同进程立刻重新握手当场确认 BROM/Preloader）、
  `scripts\pl_brom_run.ps1`（触发器）
- 近期多次出现 libusb `USB enumeration error: [Errno None] Other error` 循环
  （`cdc.connect()` 的 find 阶段），把窗口耗掉；裸 `usb.core.find` 正常，
  属 mtkclient 等待路径与设备模式切换的竞态，建议多重试几次

## 下一步候选

1. 用 `0x1001A080` 已知可写的前提，继续找 MT6833 真 misc_lock
   （可能在 RGU 块内，值得对 RGU 里读 0 的寄存器逐个试 `0xAD98`+`+8 写1` 组合，
   但要挑候选；或查 LK 源码的 mt6833 `mt_reg_base.h` / `BOOT_MISC` 定义）
2. 测 `MT6853_DA_V4.1_oplusD3_as6833.bin`（`scripts\mtk_run.ps1 printgpt --loader ...`）
3. 找 BROM 物理进入的其它组合（单音量下 / 单音量上已部分试过 vol±、电源+音量上）

## 相关文件

- `scripts\pl_brom.py` / `scripts\pl_brom_run.ps1` — USBDL 标志写入 + 复位 + 重握手确认
- `scripts\pl_probe.py` / `scripts\pl_run.ps1` — Preloader 寄存器读写探针
- `scripts\da_patch.py` / `scripts\da_inspect.py` — DA 头部改码 / 结构解析
- `scripts\mtk_run.ps1` — mtk.py 触发式运行（DA 实测用）
- `tools\downloads\` — MT6833_WO.bin、DA_BR_MT6853*、MT6853_DA_V4.1_oplusD3*
