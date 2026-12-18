# EuroScope 扇区制作完整参考

> **这是参考手册，不是 agent 入口。** 其他 AI 应优先读取 `../SKILL.md` 和 `spec-schema.md`，用 `scripts/build_sector.py` 生成、`scripts/validate_sector.py` 校验；本文件用于原理、数据来源、完整字段、边界案例和深度排错。
>
> **定位**：把“能加载的教程示例”推进到“能交付的扇区包”。这是一条可重复执行的流水线，不是格式摘抄。
>
> **基线**：EuroScope 3.2.x（本机 3.2.11.0 实测基础加载；官网当前 3.2.14.0）。不同小版本的对话框文案可能不同，核心 SCT2/ESE 语法一致。
>
> **交付物**：`XXX.sct2`（静态几何） + `XXX.ese`（运行逻辑），同名、同目录；可选 `XXX.asr`（显示布局）、`XXX.rwy`（上次活动跑道）。
>
> **配套文件**：`examples/KSFO_DEMO/KSFO_DEMO.sct2`、`examples/KSFO_DEMO/KSFO_DEMO.ese`、`scripts/validate_sector.py`。

**目录**：一、Skill 概述与适用场景 ｜ 二、核心步骤 ｜ 三、关键配置与格式规范 ｜ 四、常见错误与校验 ｜ 五、交付与维护

---

## 0. 先读这一段

- **第一次做扇区**：先花 10 分钟跑通 §2.0 和 §3.13 的两个文件，再按 §2 的 1–8 步扩展。
- **已有扇区但“能打开、没效果”**：直接看 §4.2 的症状表，再按 §4.5 的排查树定位。
- **只想知道格式**：跳到 §3；每一段的字段、分隔符和示例都在那里。
- **必须知道的 10 处校准**：教程中的简化说法与 3.2.x 的实际行为有出入，见 §1.6。照抄前先看这张表，能省掉大部分返工。

**完成标准（Definition of Done）**：

1. 两个文件同名同目录；`.sct2` 可打开，`.ese` 自动跟随加载。
2. `[INFO]` 恰好 9 行；所有坐标通过 14 字符格式检查；没有 `60.000` 秒。
3. 所有 `OWNER`、`BORDER`、`SID/STAR` 引用都能解析到已定义对象。
4. 在 EuroScope 中打开显示设置后能看到跑道、`GEO` 图层、VOR/FIX；连接模拟机后能看到扇区归属和频率。
5. 静态校验 0 error；完整包中声明的 SID/STAR 至少一条命中，COPX 至少一条提示；数据许可和来源写进 `README`。

---

## 一、Skill 概述与适用场景

### 1.1 这个 Skill 能做什么

给定一个机场/终端区/ACC 范围，本 Skill 把原始数据变成 EuroScope 可加载的扇区包，并完成可验证的交付：

- 采集 OSM 地面几何、OurAirports 跑道/频率、X-Plane 导航数据中的 FIX/VOR/NDB/空域/SID/STAR；
- 把 DMS、十进制经纬度、OpenAir 高度、CIFP 程序统一成 EuroScope 格式；
- 生成 `.sct2` 的 `[INFO]`、`[VOR]`、`[NDB]`、`[FIXES]`、`[AIRPORT]`、`[RUNWAY]`、`[GEO]`、可选 `[REGIONS]`/`[LABELS]`；
- 生成 `.ese` 的 `[POSITIONS]`、`[AIRSPACE]`、`[SIDSSTARS]`、`[FREETEXT]` 及可选 `[RADAR]`、`[GROUND]`；
- 设计扇区层级、边界、所有权、兜底和 `COPX`；
- 用静态校验、离线渲染、EuroScope 加载、模拟机四层验证，最后打包交付。

### 1.2 适用与不适用

| 场景 | 适用 | 说明 |
|---|---|---|
| 个人/社区 VATSIM 扇区制作 | 是 | 从单个机场到机场+终端区+ACC 均可 |
| 教学演示、私服、模拟机训练 | 是 | 不需要连接真实网络也能验证几何 |
| 只改现有扇区的频率/席位/边界 | 是 | 按 §4.2 定位后局部修改 |
| 从零搭建完整国家 FIR | 是，但需分阶段 | 先做机场，再做 TMA，最后做高层/相邻扇区 |
| 真实世界运行或飞行签派 | 否 | 本 Skill 面向模拟飞行/ATC 模拟 |
| 生成真实导航数据库 | 否 | 只做格式转换，不生产 AIRAC 数据 |
| 自动分发受版权保护的导航数据 | 否 | 遵守 Navigraph/Aerosoft/各 AIP 的许可 |

**触发词**：EuroScope 扇区、SCT2、ESE、SECTOR、OWNER、BORDER、SID/STAR、COPX、扇区包、雷达图、`.sct2`、`.ese`。

**执行原则**：

- 先静态后动态，先几何后逻辑；不要跳过最小示例直接改大扇区。
- 坐标/频率/程序/磁差以 AIP 为最终真值；CSV/OSM/导航数据只是输入。
- 不编造导航数据；不把不可验证的“看起来对”写进交付。
- 每次只改一层，改完立刻校验；保留可回滚版本。

### 1.3 前置环境

| 项目 | 要求 | 说明 |
|---|---|---|
| 操作系统 | Windows 10/11 | EuroScope 是 Windows 应用 |
| EuroScope | 3.2.x（建议 3.2.11+） | 3.2 起支持 `RADAR2`、`GROUND`、`ALTOWNER` 等；旧版不保证全部语法 |
| 文本编辑器 | VS Code/Notepad++ 等 | 必须能选 **ANSI/ASCII** 编码，不能自动加 UTF-8 BOM |
| Python | 3.10+ | 用于坐标转换、生成器和校验器；示例不依赖第三方库 |
| 可选 | `matplotlib`/Pillow | 用于把 SCT 渲染成 PNG 做离线目视检查 |
| 原始数据 | OSM/Overpass、OurAirports、X-Plane 导航数据、AIP 航图 | 见 §2.2；最终真值以 AIP 为准 |
| 输出空间 | 约 10–100 MB | 地面几何随建筑/滑行道数量增长；教程经验：KSFO 简化后约 1 MB 量级 |

**关于文件类型**：

- `.sct`：传统扇区文件；EuroScope 可直接打开。
- `.sct2`：SCT 的扩展格式，增加 `[REGIONS]`、`[LABELS]` 等；本 Skill 默认用它，和教程一致。
- `.ese`：运行逻辑文件，**必须与 `.sct`/`.sct2` 同名**；EuroScope 打开主文件时会自动加载。
- `.asr`：雷达屏幕布局/显示开关；不是扇区必需，但强烈建议交付。
- `.rwy`：上次会话的活动机场/跑道记录；可选，不是数据源。
- `.prf`：EuroScope 配置；可在启动命令行指定，适合做独立测试配置。

### 1.4 三个核心概念

1. **位置（Position）**：一个可登录的席位。定义在 `[POSITIONS]`，有 callsign、频率、identifier、前后缀。
2. **扇区（Sector）**：一块有上下限的空域。定义在 `[AIRSPACE]`，由 `BORDER` 和若干 `SECTORLINE` 围成，由 `OWNER` 决定归属。
3. **边界线（Sectorline）**：扇区的几何边。可以用 `COORD` 逐点画，也可以用 `CIRCLE_SECTORLINE` 画圆。

**归属判定**：EuroScope 按 `[AIRSPACE]` 中 `SECTOR` 的先后顺序，取第一个“水平范围 + 高度范围都匹配”的扇区；再按该扇区的 `OWNER` 列表，取第一个在线的位置。**小扇区必须在大扇区之前**。

> 概念校正：`[ARTCC]`/`[ARTCC HIGH]`/`[ARTCC LOW]` 只是地图上画 FIR/ARTCC 边界，不负责扇区归属；真正让飞机“归谁管”的是 `[AIRSPACE]` 的 `SECTOR` + `OWNER`。教程用 `SECTOR` 做 FIR 层是对的。

### 1.5 文件分工

| 文件 | 放什么 | 不负责什么 |
|---|---|---|
| `XXX.sct2` | `[INFO]`、`[VOR]`、`[NDB]`、`[FIXES]`、`[AIRPORT]`、`[RUNWAY]`、`[GEO]`、可选 `[REGIONS]`/`[LABELS]`/`[SID]`/`[STAR]` | 不负责席位、所有权、SID 匹配、COPX |
| `XXX.ese` | `[POSITIONS]`、`[AIRSPACE]`、`[SIDSSTARS]`、`[FREETEXT]`、可选 `[RADAR]`、`[GROUND]` | 不负责跑道几何、导航台/航路点定义 |
| `XXX.asr` | 显示开关、图层、雷达布局 | 不是扇区数据源 |
| 导航数据 | FIX/VOR/NDB/程序/空域的原始来源 | 不能直接替代已生成的 SCT/ESE |

> 注意区分：`SCT` 里的 `[SID]`/`[STAR]` 是**地图上的程序线**；`ESE` 里的 `[SIDSSTARS]` 是**飞行计划匹配/条子显示**。两者不是一回事。

### 1.6 对教程的 10 处校准（必读）

| # | 教程中的说法/写法 | 3.2.x 的实际行为 | 本文的正确做法 |
|---|---|---|---|
| 1 | “EuroScope 只加载 `.sct2`” | 官方 Quick Start 接受 `.sct` 或 `.sct2`；`.ese` 同名自动加载 | 用 `.sct2`；若改 `.sct`，不要依赖仅 SCT2 的扩展段 |
| 2 | “F7 打开 Display Settings” | F7 是**切换多个雷达布局**；显示设置入口是 `OTHER SETTINGS > Display Settings…` 或工具栏图标 | 不要在文档里让用户按 F7 找图层 |
| 3 | `[INFO]` 第 8 行 `7.500` 是“默认缩放” | 第 8 行是**磁差**（magnetic variation，度），第 9 行才是默认显示比例/scale | 本 Skill 示例用 `0.000`（真北）；生产环境按 AIP 磁差填，并验证符号 |
| 4 | `[POSITIONS]` 第 4 字段写 `TWR`，`OWNER` 写 `KSFO_TWR` | `OWNER` 引用第 4 字段 **identifier**，不是呼号或席位名 | 示例把 identifier 设为 `KSFO_TWR`；或把 `OWNER` 改成 `TWR` |
| 5 | “跑道名去掉前导零，`01L` 写 `1L`” | 实际文件普遍保留 `07C`/`01L`；匹配按字符串 | **不要单方面去零**；`[RUNWAY]` 与 `[SIDSSTARS]` 用完全相同的写法 |
| 6 | `[AIRPORT]` 第 2 字段是“频率/标高占位” | SCT 规范中它是塔台频率；`000.000` 可作为占位 | 写真实 TWR 频率，或明确写 `000.000` |
| 7 | `[GEO]` “多边形必须首尾同点” | `[GEO]` 每行是**一个线段**；填充多边形用 `[REGIONS]`（SCT2 扩展），标签用 `[LABELS]` | 轮廓可闭合；要填充用 `[REGIONS]`，不要指望 `[GEO]` 上色 |
| 8 | `SECTORLINE` 示例只有 3 个点 | 单条线单独构成 `BORDER` 时必须首尾同点；多条线拼接时各段端点必须首尾相接 | 3 点示例是开口的；补第 4 点回到起点，或拆成闭合的多段 ring |
| 9 | 把 `[MSAW]` 当独立段 | 官方 ESE 文档把 MSAW 作为 `[AIRSPACE]` 的子段处理，条目以 `MSAW:` 开头 | `MSAW` 写在 `[AIRSPACE]` 内；不要指望 `[MSAW]` 标题 |
| 10 | SID 路由“长路由放前面”但未解释匹配 | 匹配按文件从上到下取第一条满足条件的行；程序名、跑道、路由点都参与 | 同一机场+跑道+类型下程序名唯一、跑道一致、带过渡点的长路由在前；用真实航线做回归 |

> 还有两处“教程没明说但会踩”的点：`[GEO]` 组名与颜色不要用内置符号名（如 `ILS`）；`.sct2`/`.ese` 必须用 ANSI/ASCII，不要 UTF-8 BOM。

### 1.7 交付验收

- 几何正确：跑道方向/位置与 AIP 目视一致；滑行道/建筑没有把屏幕铺满；VOR/FIX 不重叠到无法辨认。
- 逻辑正确：连 TWR 时 5 NM/3000 ft 内归 TWR；连 APP 时 30 NM/10000 ft 归 APP；只在 TWR 在线时，兜底仍能把外层给 TWR。
- 程序正确：至少一条 SID/STAR 能在飞行计划中匹配；至少一条 COPX 能按预期提示。
- 运行正确：无非法坐标、无未定义引用、无 BOM、无不同名 `.ese`、无不同 runway 写法。

---

## 二、核心步骤（Step-by-Step）

> 每一步都给出“目标 / 操作 / 输出 / 验收”。如果你有现成扇区，先做 §2.6 的校验，再回头补做缺的步骤。

### 2.0 十分钟跑通最小示例

**目标**：先确认环境、加载路径、显示设置、连接流程都正确。

1. 把 §3.13 的两个文件分别保存为：
   - `.../EuroScope/Sectors/KSFO_DEMO/KSFO_DEMO.sct2`
   - `.../EuroScope/Sectors/KSFO_DEMO/KSFO_DEMO.ese`
   - 编码选 **ANSI/ASCII，无 BOM**。
2. 启动 EuroScope（3.2.x）。
3. 菜单：`Open SCT → Load Sector File…`，选择 `KSFO_DEMO.sct2`。`.ese` 会自动跟随，不需要单独打开。
4. 打开显示设置：`OTHER SETTINGS → Display Settings…`（或工具栏的显示设置图标）。
   - 勾选 `Runways`；
   - 展开 `GEO`，勾选 `KSFO DEMO RUNWAY`；
   - 勾选 `VOR`/`FIX`（如果默认没开）；
   - 如界面有 `Sector lines` / `Sectors`，也打开。
5. 把视野移到 SFO 附近（示例中心为 `N037.37.11.302 W122.22.29.356`，缩放约 5 NM）。应能看到：
   - 一条白色跑道线段；
   - `SFO` 标签；
   - 连接后，以 SFO 为圆心的 5 NM 扇区圈（是否显示取决于显示设置；归属需要连接）。
6. 连接测试：`CONNECT` → 呼号 `KSFO_TWR` → 选择 `Start simulator session`（或本地 FSD/私服）→ 连接。频率栏应显示 `120.500`，在 5 NM/3000 ft 内的模拟机目标应归你。
7. 保存布局：在 `Open SCT` 菜单中保存当前雷达布局为 `KSFO_DEMO.asr`。

**如果只看到 `SFO` 标签、屏幕几乎全黑**：这不是文件没加载，而是默认显示设置只开了少数图层；先完成第 4 步。**不要按 F7 找显示设置**，F7 是切换布局。

**如果完全没有任何文字/标签**：按 §4.5 的“文件是否真的加载”分支排查。

### 2.1 Step 1：定义范围与扇区架构

**目标**：在写任何一行代码前，先确定“谁管哪块、从哪到哪、边界怎么接”。

**输入**：AIP 航图、FIR/TMA 图、跑道图、席位表、SID/STAR 目录、LOA/COPX 约定。

**操作**：

1. 画一张层级表。以 KSFO 教学为例：

| 扇区 | 下限 ft | 上限 ft | 横向范围 | OWNER 优先级（从左到右） |
|---|---:|---:|---|---|
| `KSFO_TWR` | 0 | 3000 | SFO 5 NM 圆 | `KSFO_TWR`, `KSFO_APP` |
| `KSFO_APP` | 0 | 10000 | SFO 30 NM 圆 | `KSFO_APP`, `KSFO_TWR` |
| `KSFO_CTR` | 10000 | 60000 | SFO 60 NM 圆 | `KSFO_CTR`, `KSFO_APP`, `KSFO_TWR` |

2. 写一张“位置表”：每行 = 一个 `[POSITIONS]` 条目，至少包含 position name、callsign、frequency、identifier、prefix、suffix、A-code 范围。
3. 写一张“边界表”：每条边界线的名称、点序、是否闭合、被哪些扇区共享。
4. 写一张“程序表”：SID/STAR 名称、机场、适用跑道、完整路由点（按顺序）。
5. 写一张“COPX 表”：方向、FIX/机场、FROM/TO 扇区、爬升/下降高度。
6. 定规则：**子扇区/低扇区在前，父扇区/高扇区在后**；共享边界用同一组坐标（或同一 `SECTORLINE` 名称），不要各画一套近似线。

**输出**：`design.md`（或表格），包含上述 5 张表。

**验收**：

- 每个扇区都有 `BORDER`、`OWNER`、上下限；
- 每个 `OWNER` 都能在位置表中找到；
- 每个边界都能闭合；
- 不存在“大扇区先出现、小扇区永远抢不到”的顺序。

> 提示：`[AIRSPACE]` 的 `SECTOR` 是归属判定；`[ARTCC]` 的 FIR 线只是显示。不要把“FIR 边界画对了”当作“FIR 归属对了”。

### 2.2 Step 2：采集原始数据

**目标**：拿到可追溯、可缓存、可复现的原始数据。

**输入**：目标机场 ICAO、范围 bbox、AIRAC 周期。

**数据源与用途**：

| 需要什么 | 来源 | 用途/注意 |
|---|---|---|
| 滑行道、停机坪、建筑 | OpenStreetMap / Overpass API | `aeroway`/`building` 标签；量很大，必须裁剪+简化 |
| 跑道端点、机场坐标、频率 | OurAirports CSV | `runways.csv`、`airports.csv`、`airport-frequencies.csv`；ATIS 频率常错，用 AIP 核对 |
| FIX/VOR/NDB/ILS | X-Plane `earth_fix.dat`、`earth_nav.dat` | 当前 AIRAC；注意类型码（3=VOR、2=NDB、4=ILS） |
| SID/STAR | X-Plane `CIFP/Kxxx.dat` | 先抽样确认列格式；教程的解析器按逗号分隔，**不要未确认就照搬** |
| Class B/C/D 空域 | X-Plane `airspaces/airspace.txt`（OpenAir） | `AC/AN/AL/AH/DP` 块；DP 转十进制度、AL/AH 转英尺 |
| 飞行程序/限制/磁差/真值 | 官方 AIP、FAA aeronav、AirNav | **最终真值**；不要把 CSV 当权威 |

**操作**：

1. 建目录：`build/raw/`、`build/normalized/`、`build/out/`。
2. OSM 用 Overpass 查询并缓存 JSON。参考查询：

```overpass
[out:json][timeout:180];
(
  way["aeroway"](37.595,-122.415,37.655,-122.335);
  way["building"](37.595,-122.415,37.655,-122.335);
);
out geom;
```

3. 请求头带 `User-Agent`；准备 2–3 个 Overpass 镜像；返回 `elements` 为 0 时换镜像，不要直接写空文件。
4. OurAirports 直接下载 CSV：

```text
https://davidmegginson.github.io/ourairports-data/airports.csv
https://davidmegginson.github.io/ourairports-data/runways.csv
https://davidmegginson.github.io/ourairports-data/navaids.csv
https://davidmegginson.github.io/ourairports-data/airport-frequencies.csv
```

5. 导航数据按 AIRAC 解压后只读取所需文件；记录版本号、AIRAC 周期、数据提供方。
6. 写 `DATA_SOURCES.md`：每个文件的 URL/版本/日期/许可/用途。

**输出**：`build/raw/*`、`DATA_SOURCES.md`。

**验收**：

- 能说出每个输出数字来自哪个文件；
- 能重跑采集步骤；
- 没有把 Navigraph/Aerosoft 数据直接提交到公开仓库。

### 2.3 Step 3：归一化与坐标转换

**目标**：把不同来源的经纬度、高度、跑道号、单位统一成“写入前格式”。

**输入**：`build/raw/*`。

**操作**：

1. 所有坐标先转成十进制度（便于计算/绘图），写入前再转成 EuroScope DMS。转换函数见 §3.2。
2. 高度：`GND`/`SFC` → 0；`FL180` → 18000；`10000 MSL` → 10000。**AGL 不要直接当 MSL**，要么换算，要么单独标注。
3. 跑道号：以 AIP 为唯一真值；决定一个规范写法后，`[RUNWAY]`、`[SIDSSTARS]`、模拟机场景统一使用它。不要只在一处去前导零。
4. 单位：VOR 用 MHz，NDB 用 kHz；NDB 不要写 `0.335`。
5. 去重与裁剪：OSM 建筑按机场范围裁剪；滑行道/跑道按图层合并；保留原始 JSON 以便回溯。
6. 生成 `build/normalized/*.json`，每个对象带 `source` 字段。

**输出**：归一化 JSON/CSV + 转换日志。

**验收**：

- 任一坐标字符串都能通过 `^[NSEW]\d{3}\.\d{2}\.\d{2}\.\d{3}$`；
- 没有秒值 ≥ 60；
- 跑道号在 `[RUNWAY]` 与 `[SIDSSTARS]` 中一致；
- 高度没有把 `FL`/`GND`/`MSL` 混成同一个数。

### 2.4 Step 4：生成静态几何 `.sct2`

**目标**：输出可被 EuroScope 解析的静态地图。

**输入**：归一化数据、图层策略、颜色表。

**操作**：

1. 固定文件顺序：`[INFO]` → 颜色 `#define`（可选）→ `[VOR]` → `[NDB]` → `[FIXES]` → `[AIRPORT]` → `[RUNWAY]` → `[GEO]` → 可选 `[REGIONS]`/`[LABELS]`/`[SID]`/`[STAR]`。
2. `[INFO]` 严格 9 行（§3.3），不要插空行。
3. 写入 `[VOR]`/`[NDB]`/`[FIXES]`：每行一个对象，字段用空格分隔，坐标用 DMS。
4. 写入 `[RUNWAY]`：每条物理跑道一行，9 个字段，最后一个字段是机场 ICAO（§3.5）。
5. 写入 `[AIRPORT]`：ICAO、塔台频率、坐标、空域类别；机场 ICAO 必须与 `[RUNWAY]` 最后一列一致。
6. 写入 `[GEO]`：每行一个线段，格式 `组名 起点纬 起点经 终点纬 终点经 [颜色]`；同一组的后续行可省略组名（§3.6）。
7. 地面图层：跑道、滑行道、停机坪、建筑分别成组；建筑裁剪到机场范围；点列做 Douglas–Peucker 简化（§2.4 补充）。
8. 颜色统一用 `#define` 或十进制（§3.7）；不要写 `#RRGGBB`。
9. 需要填充的面（水域、草地、特殊区域）用 `[REGIONS]`；需要静态文字用 `[LABELS]`。

**简化参考**（教程经验值，可按机场调整）：

| 图层 | 容差（度） | 说明 |
|---|---:|---|
| `RWY` | `2e-5` | 跑道线必须保形 |
| `TWY` | `2e-5` | 滑行道不要丢拐点 |
| `APRON` | `8e-5` | 停机坪可略粗 |
| `BLDG` | `1.2e-4` | 建筑必须裁剪，否则会铺满屏幕 |

**输出**：`build/out/XXX.sct2`。

**验收**：

- `[INFO]` 9 行；`[RUNWAY]` 每行 9 字段；`[AIRPORT]` 每行 5 字段；
- 每个 `[RUNWAY]` 的机场都在 `[AIRPORT]` 中；
- 每个 `[GEO]` 行有 2 对坐标（4 个坐标 token）；
- 没有 `60.000` 秒；没有 UTF-8 BOM。

### 2.5 Step 5：生成运行逻辑 `.ese`

**目标**：让席位、扇区、SID/STAR、COPX 在 EuroScope 中真正生效。

**输入**：`design.md`、归一化数据、`[FIXES]`/`[VOR]`/`[NDB]`/`[RUNWAY]` 清单。

**操作**：

1. 写 `[POSITIONS]`：先写 TWR，再写 APP、CTR；每行 11 个基础字段。**第 4 字段 identifier 是 `OWNER` 的键**（§3.8）。
2. 写 `[AIRSPACE]`：
   - 每条边界一个 `SECTORLINE`，`COORD` 用 `纬度:经度`（注意是冒号）；
   - 或一个 `CIRCLE_SECTORLINE:name:center:radius`；
   - 每个 `SECTOR` 写 `SECTOR:name:lower:upper`，紧跟 `OWNER:` 和 `BORDER:`；
   - 顺序：TWR → APP → CTR；小/低在前，大/高在后；
   - `OWNER` 写 identifier，而不是呼号；后面的用于兜底。
3. 写 `[SIDSSTARS]`：每条 `SID`/`STAR` 一行；跑道字段与 `[RUNWAY]` 完全一致；路由点按顺序、且都在 FIX/VOR/NDB 中；长路由/带过渡点的行放前面（§3.10）。
4. 写 `COPX`/`FIR_COPX`：放在 `[AIRSPACE]` 内；11 个字段；越具体的规则越靠前（§3.9）。
5. 写 `[FREETEXT]`：位置、分组、文字；文字里不要用冒号（§3.11）。
6. 可选：`[RADAR]` 雷达覆盖、`[GROUND]` 滑行网络、`MSAW` 最低安全高度（在 `[AIRSPACE]` 内）。
7. 每个 `[POSITIONS]` identifier 唯一；每个 `SECTOR`/`SECTORLINE` 名称唯一。

**输出**：`build/out/XXX.ese`。

**验收**：

- 所有 `OWNER` 都能在 `[POSITIONS]` 找到；
- 所有 `BORDER` 都能在 `SECTORLINE`/`CIRCLE_SECTORLINE` 找到；
- 所有 `SID/STAR` 的机场、跑道、路由点都能解析；
- 没有重复的 sector/sectorline/position 名称。

### 2.6 Step 6：四层验证

**目标**：在打开 EuroScope 之前，先让机器和眼睛各查一遍。

1. **静态校验**：`python scripts/validate_sector.py out/BASE/BASE.sct2 out/BASE/BASE.ese --strict`；必须 0 error。
2. **离线渲染**：读回 SCT，画成 PNG；检查：
   - 跑道形状/方向是否正确；
   - 坐标轴是否反了（lat/lon 交换）；
   - 扇区圈是否闭合、位置是否正确；
   - 地面图层是否过密。
3. **EuroScope 几何加载**：打开后按 §2.7 打开显示设置；检查 `[INFO]` 中心、跑道、VOR、GEO、扇区线。
4. **模拟机/私服逻辑**：见 §2.7；检查频率、归属、SID、COPX。

**输出**：`validate.log`、`preview.png`、测试记录。

**验收**：见 §4.3 硬门槛清单。

### 2.7 Step 7：在 EuroScope 中加载与测试

**目标**：验证“文件格式”之外的真实行为。

1. 启动 EuroScope，`Open SCT → Load Sector File…`，选择 `XXX.sct2`。
2. 打开 `OTHER SETTINGS → Display Settings…`：
   - `Runways`：打开；
   - `GEO`：展开并打开你的图层组；
   - `VOR`/`NDB`/`Fixes`：按需打开；
   - `Sector lines`/`Sectors`：打开（名称随版本略有差异）。
3. 检查 `Message` 标签是否有加载错误；如果没有错误但屏幕黑，先查显示设置，再查 `[INFO]` 中心/缩放。
4. 保存 `.asr`：在 `Open SCT` 菜单中保存当前布局，交付时附带。
5. 连接：
   - 点击 `CONNECT`；
   - 呼号填 `KSFO_TWR`（必须与 `[POSITIONS]` 的 prefix+suffix 匹配）；
   - 选择 `Start simulator session`，可 `Browse` 一个 scenario，或连接本地 FSD/私服；
   - 连接后看频率栏是否显示 `120.500`。
6. 加载模拟机 scenario，观察（多扇区包 / 含 SID/COPX 的包）：
   - 5 NM/3000 ft 内的目标是否归 TWR；
   - 30 NM/10000 ft 内的目标是否归 APP；
   - 只开 TWR 时，外层是否按 `OWNER` 兜底给 TWR；
   - SID 是否自动匹配；
   - COPX 是否提示。
7. 若要测试 SID，scenario 的 `$FP` 路由中写入程序名或路由点。示例：

```text
PSEUDOPILOT:ALL
@N:CCA1234:1154:1:N037.37.00.000:W122.22.00.000:2000:0:0:0:0
$FPCCA1234:*A:I:B738:280:KSFO:0000:0000:29000:KLAX:00:00:0:0::/v/:CIITY3
```

> `CIITY3` 只是示例；如果你的 `[SIDSSTARS]` 没有这个程序，就不会匹配。先把程序写进 ESE，再用它测。

**输出**：测试记录、截图、`.asr`。

**验收**：几何可见、频率正确、至少一个扇区归属正确、至少一条 SID/COPX 通过。

### 2.8 Step 8：打包与交付

**目录建议**：

```text
KSFO_SECTOR/
├─ KSFO.sct2
├─ KSFO.ese
├─ KSFO.asr
├─ README.md
├─ DATA_SOURCES.md
└─ LICENSE.txt
```

**操作**：

1. 文件基名统一：`KSFO.sct2` + `KSFO.ese`；不要出现 `KSFO.sct2` + `KSFO_v2.ese`。
2. 清除测试数据；不要在交付包里放 `raw/`、`.venv/`、缓存 JSON（除非需要复现）。
3. `README` 写：版本、AIRAC、覆盖范围、席位、依赖、已知限制、数据许可。
4. 做一次“干净配置”测试：复制到另一目录/另一台机器，重新加载，确认 `.ese` 自动跟随。
5. 压缩为 `KSFO_SECTOR_v1.0.zip`；保留一个未压缩的开发目录。

**验收**：

- 解压后直接打开 `.sct2` 即可；
- 不依赖开发者机器上的绝对路径；
- 不包含未授权导航数据；
- 版本号、AIRAC、许可齐全。

---

## 三、关键配置与格式规范

### 3.1 通用规则

| 规则 | 要求 |
|---|---|
| 文件名 | 字母、数字、下划线；`.sct2` 与 `.ese` **同名**；不要用中文/空格 |
| 编码 | ANSI/ASCII，无 BOM；中文只放 `README`，不要放扇区文件 |
| 行尾 | Windows CRLF 或 LF 均可；不要混用 |
| 空白 | 字段分隔用空格；`[INFO]`、`[VOR]` 等允许连续空格；`[POSITIONS]`/`[AIRSPACE]` 用冒号 |
| 注释 | `;` 开头；行尾注释也常见；不要把 `;` 放进 `[LABELS]` 引号文本 |
| 大小写 | 席别/程序名/跑道号保持 AIP 风格；identifier 建议大写；不要依赖大小写不敏感 |
| 颜色定义 | `#define` 放 `[INFO]` 之后、其他数据段之前（真实扇区常见）；VRC 严格要求在所有 section 之前，放文件最顶部也兼容 |
| 坐标 | 统一 DMS；需要十进制时只用于中间计算/`[FREETEXT]` 等明确允许处 |
| 空段 | 可以保留空 section；但首版不要用空段，减少解析歧义 |

**分段顺序建议**：

- `.sct2`：`[INFO]` → `#define` → `[VOR]` → `[NDB]` → `[FIXES]` → `[AIRPORT]` → `[RUNWAY]` → `[GEO]` → `[REGIONS]`/`[LABELS]` → `[SID]`/`[STAR]`（可选）。
- `.ese`：`[POSITIONS]` → `[SIDSSTARS]` → `[AIRSPACE]` → `[FREETEXT]` → `[RADAR]` → `[GROUND]`。

> 不同版本对“段顺序”容忍度不同；按上面顺序写，最接近官方示例，也最容易排查。

### 3.2 坐标格式

EuroScope 的 SCT/ESE 坐标是 **14 字符定长 DMS**：

```text
N037.37.11.302
W122.22.29.356
```

| 部分 | 位数 | 说明 |
|---|---:|---|
| 半球 | 1 | 纬度 `N`/`S`；经度 `E`/`W` |
| 度 | 3 | 必须补足 3 位；纬度也写 `037` |
| 分 | 2 | 00–59 |
| 秒 | 2 | 00–59 |
| 毫秒/秒小数 | 3 | 00–999 |
| 分隔符 | 3 个点 | 不是空格、不是冒号 |

**范围**：纬度 0–90，经度 0–180；度等于 90/180 时，分/秒必须为 0。**禁止秒值显示为 `60.000`**；`59.9999` 秒四舍五入后必须进位到分/度。`N060.00.00.000` 本身是合法的 60° 进位结果，秒必须为 `00.000`。

**转换代码（已验证，可直接用）**：

```python
def fmt_dms(value: float, is_lat: bool = True) -> str:
    """Decimal degrees -> EuroScope 14-char DMS, with carry."""
    hemi = ("N" if value >= 0 else "S") if is_lat else ("E" if value >= 0 else "W")
    total_ms = int(abs(value) * 3600 * 1000 + 0.5)  # integer ms, half-up
    deg, rem = divmod(total_ms, 3600 * 1000)
    minute, rem = divmod(rem, 60 * 1000)
    sec, ms = divmod(rem, 1000)
    limit = 90 if is_lat else 180
    if deg > limit or (deg == limit and (minute or sec or ms)):
        raise ValueError("coordinate out of range")
    return f"{hemi}{deg:03d}.{minute:02d}.{sec:02d}.{ms:03d}"


def dms_to_dec(deg: int, minute: int, sec: float, hemi: str) -> float:
    sign = -1 if hemi in "SW" else 1
    return sign * (deg + minute / 60 + sec / 3600)
```

**例子**：

```python
fmt_dms(37.619806111, True)    # 'N037.37.11.302'
fmt_dms(-122.374821111, False) # 'W122.22.29.356'
fmt_dms(-33.946111, True)      # 'S033.56.46.000'
fmt_dms(59.9999999, True)      # 'N060.00.00.000'（进位正确）
```

**坐标轴**：先纬后经；`[VOR]`/`[FIXES]`/`[RUNWAY]`/`[GEO]` 是“纬度 经度”，`[AIRSPACE] COORD:` 是“纬度:经度”。不要把顺序写反。

### 3.3 `[INFO]`

固定 **9 行数据**（`[INFO]` 标题不计），顺序不能乱：

| 行 | 字段 | 示例 | 说明 |
|---:|---|---|---|
| 1 | 扇区显示名 | `KSFO DEMO SECTOR` | 可含空格 |
| 2 | 代号 | `KSFO_DEMO` | 显示/兼容用；建议与文件基名一致 |
| 3 | 主机场 ICAO | `KSFO` | 用于默认机场/活动机场列表 |
| 4 | 默认中心纬度 | `N037.37.11.302` | 打开时的中心 |
| 5 | 默认中心经度 | `W122.22.29.356` | 同上 |
| 6 | 每度纬度的 NM | `60.000` | 固定 60 左右 |
| 7 | 每度经度的 NM | `47.525` | `60 × cos(中心纬度)`；写错会横向变形 |
| 8 | 磁差（度） | `0.000` | 用于屏幕磁北旋转；不是缩放；可正可负 |
| 9 | 默认显示比例/scale | `1.000` | 常用 1.000；不影响坐标 |

**计算第 7 行**：

```python
import math
lat = 37 + 37 / 60 + 11.302 / 3600
print(60 * math.cos(math.radians(lat)))  # 47.5247...
```

> 校准：教程把第 8 行 `7.500` 标成“默认缩放”。按官方 VRC 格式，第 8 行是磁差；EuroScope 的手册也明确“磁北来自 SCT 文件”。本示例用 `0.000`（真北），配合按真向填写的跑道字段；生产环境请用 AIP 磁差并验证符号约定。
>
> 第 6/7 行影响投影（形状/比例）；第 8/9 行不移动坐标。不要把 `[INFO]` 的 9 行省成 8 行或插入空行。

### 3.4 `[VOR]` / `[NDB]` / `[FIXES]`

| 段 | 每行字段 | 分隔 | 示例 |
|---|---|---|---|
| `[VOR]` | 识别码 频率(MHz) 纬度 经度 | 空格 | `SFO 115.800 N037.37.10.197 W122.22.26.402` |
| `[NDB]` | 识别码 频率(kHz) 纬度 经度 | 空格 | `CC 335.000 N038.02.47.033 W122.01.58.790` |
| `[FIXES]` | 名称 纬度 经度 | 空格 | `SFO N037.37.11.302 W122.22.29.356` |

- **VOR 用 MHz，NDB 用 kHz**：`335.000` 不是 `0.335`；写成 `0.335` 会显示成 `0.33`。
- `[FIXES]` 名称必须唯一；SID/STAR 的路由点在这里（或 `[VOR]`/`[NDB]`）解析。
- 教程提到 VOR 可写 `SFO/San Francisco` 带全名；不同版本/客户端对扩展字段容忍度不同。**交付文件建议只用四字段**，全名放到 `[FREETEXT]`/文档。

### 3.5 `[AIRPORT]` / `[RUNWAY]`

**`[AIRPORT]`：5 个空格分隔字段**

```text
KSFO 120.500 N037.37.11.302 W122.22.29.356 D
```

| 字段 | 含义 | 说明 |
|---|---|---|
| 1 | ICAO | 必须与 `[RUNWAY]` 最后一列一致 |
| 2 | 塔台频率 | 按 SCT 规范；`000.000` 可作占位 |
| 3 | 纬度 | DMS |
| 4 | 经度 | DMS |
| 5 | 空域类别 | 通常 `B`/`C`/`D`/`E`/`G`；教程写 `D` 表示大型机场，实际是空域分类 |

**`[RUNWAY]`：9 个空格分隔字段**

```text
10L 28R 118 298 N037.37.43.471 W122.23.36.276 N037.36.48.737 W122.21.25.776 KSFO
```

| # | 字段 | 说明 |
|---:|---|---|
| 1 | 一端跑道号 | 如 `10L`；保留前导零，如 `01L` |
| 2 | 另一端跑道号 | 如 `28R` |
| 3 | 一端磁向 | 度；如 `118`；按 AIP |
| 4 | 另一端磁向 | 如 `298`；一般 +180 |
| 5 | 一端纬度 | DMS |
| 6 | 一端经度 | DMS |
| 7 | 另一端纬度 | DMS |
| 8 | 另一端经度 | DMS |
| 9 | 机场 ICAO | **不能漏**；必须存在于 `[AIRPORT]` |

- 一条物理跑道一行，同时写两端；不要拆成两行。
- 跑道号必须与 `[SIDSSTARS]` 完全一致；**不要按教程的“去前导零”规则单方面改名**。如果 CIFP 用 `1L`，就把 `[RUNWAY]` 也统一成 `1L`，或全部统一成 `01L`；两边一致即可。
- 本示例 `[INFO]` 磁差为 `0.000`，所以 118/298 按真向填写；生产环境用磁向 + 磁差。

### 3.6 `[GEO]` / `[REGIONS]` / `[LABELS]`

**`[GEO]`：每行一个线段**

```text
KSFO DEMO RUNWAY N037.37.43.471 W122.23.36.276 N037.36.48.737 W122.21.25.776 16777215
```

- 结构：`组名` + 4 个坐标 token（起点纬、起点经、终点纬、终点经） + 可选颜色。**一行恰好 2 对坐标**。
- 同一组的后续行可省略组名，沿用上一组；也可以重复组名（不同版本容忍度不同，建议首行写、续行省）。
- 颜色字段：教程说可省略；官方 VRC 规范把它列为字段。**为兼容，始终写颜色**。
- 同名组在 Display Settings 中整组开关；组名不要与内置符号名冲突（如 `ILS`）。
- 轮廓闭合：最后一段的终点 = 第一段起点；`[GEO]` 只画线，不填充。
- 坐标轴/格式错误会导致整行不显示或整段错位；用 §4.4 的校验器检查。

**`[REGIONS]`：填充多边形（SCT2 扩展，EuroScope 也常见于 .sct）**

```text
#define kWater 16711680

[REGIONS]
REGIONNAME KSFO DEMO WATER
kWater N037.60.00.000 W122.40.00.000
       N037.60.00.000 W122.30.00.000
       N037.50.00.000 W122.30.00.000
       N037.50.00.000 W122.40.00.000
```

- 首行：`颜色` + 第一个点；续行缩进 + 点；自动闭合，不必重复首点。
- 只建议放水域/草地/大范围色块；不要用 `[REGIONS]` 画滑行道线（用 `[GEO]`）。

**`[LABELS]`：静态文字（SCT2 扩展）**

```text
[LABELS]
"KSFO TOWER" N037.37.20.000 W122.22.50.000 16777215
```

- 文字用双引号；后跟经纬度和颜色。
- 需要分组/动态语义时用 `[FREETEXT]`（§3.11）。

### 3.7 颜色系统

EuroScope/SCT 使用 Windows `COLORREF`：`0x00BBGGRR`，不是 `#RRGGBB`。十进制公式：

```text
value = R + 256*G + 65536*B
```

| 颜色 | 十进制 | 说明 |
|---|---:|---|
| 白 | `16777215` | `0xFFFFFF` |
| 红 | `255` | `0x0000FF`（BGR 的“红”在最低字节） |
| 绿 | `65280` | `0x00FF00` |
| 蓝 | `16711680` | `0xFF0000` |
| 青 | `16776960` | `0xFFFF00` |
| 黄 | `65535` | `0x00FFFF` |
| 浅灰 | `12632256` | `0xC0C0C0` |
| 中灰 | `8421504` | `0x808080` |

**宏定义**：

```text
#define kRwy 16777215
#define kTwy 8421504
#define kIls 16776960
```

- 放在 `[INFO]` 之后、其他数据段之前（真实扇区常见）；VRC 严格要求在所有 section 之前，放文件最顶部也兼容。
- 不要用内置符号名做自定义宏（例如 `ILS` 可能被内置 ILS 颜色覆盖）；统一加 `k` 前缀。
- 如果颜色显示不对，先怀疑把 RGB 当成了 COLORREF；交换 R/B 再试。

### 3.8 `[POSITIONS]`

11 个基础字段，冒号分隔；最多再加 4 对可见中心（8 个字段）：

```text
KSFO_TWR:San Francisco Tower:120.500:KSFO_TWR:T:KSFO:TWR:-:-:7101:7177
```

| # | 字段 | 示例 | 规则 |
|---:|---|---|---|
| 1 | 位置名 | `KSFO_TWR` | 内部名称；建议与呼号一致 |
| 2 | 无线电呼号 | `San Francisco Tower` | 人类可读 |
| 3 | 频率 | `120.500` | 用小数点；`120.5` 也能解析，但建议统一三位小数 |
| 4 | identifier | `KSFO_TWR` | **`OWNER` 引用的就是它**；必须唯一 |
| 5 | 中间字母 | `T` | 按席位表；简单场景可用 `T`/`-` |
| 6 | prefix | `KSFO` | 与 suffix 拼出 callsign |
| 7 | suffix | `TWR` | 如 `TWR`/`APP`/`CTR` |
| 8 | 未使用 | `-` | 保留 |
| 9 | 未使用 | `-` | 保留 |
| 10 | A-code 起始 | `7101` | 4 位；不用可空 |
| 11 | A-code 结束 | `7177` | 4 位；不用可空 |
| 12+ | 可见中心 | `N...:W...` | 可选，最多 4 对 |

**callsign 匹配**：EuroScope 用 prefix + suffix 识别席位。`KSFO` + `TWR` 对应 `KSFO_TWR`。连接时呼号必须与这个格式一致，不能多字少字。

**OWNER 与 identifier**：

```text
[POSITIONS]
KSFO_TWR:...:TWR:T:KSFO:TWR:-:-:7101:7177   ; identifier = TWR
[AIRSPACE]
OWNER:TWR                                   ; 必须写 TWR
```

或者像本文示例：

```text
KSFO_TWR:...:KSFO_TWR:T:KSFO:TWR:-:-:7101:7177  ; identifier = KSFO_TWR
OWNER:KSFO_TWR
```

> 教程的 `[POSITIONS]` 第 4 字段是 `TWR`，但 `OWNER` 写了 `KSFO_TWR`，这是不一致的。按官方文档，`OWNER` 用 identifier；两种改法任选其一，但必须全文件一致。

### 3.9 `[AIRSPACE]`

#### 3.9.1 扇区线

**多边形线**：

```text
SECTORLINE:KSFO_APP_B
COORD:N037.44.10.000:W122.23.03.000
COORD:N037.44.10.000:W122.21.53.000
COORD:N037.44.03.000:W122.20.43.000
COORD:N037.44.10.000:W122.23.03.000
```

- `COORD:` 后是 `纬度:经度`，**不是空格**。
- 单条线独立围成边界时，首尾必须同点（上面第 4 行 = 第 1 行）。
- 多条线拼成一个 `BORDER` 时，每段的首尾要能接上；`BORDER` 里的顺序建议按环写，至少保证端点闭合。

**圆**：

```text
CIRCLE_SECTORLINE:KSFO_TWR_B:SFO:5
```

- 格式：`CIRCLE_SECTORLINE:名称:中心FIX/VOR/机场:半径NM`。
- 也可直接写坐标：`CIRCLE_SECTORLINE:NAME:N037.37.11.302:W122.22.29.356:5`。
- 中心点必须已在 `[FIXES]`/`[VOR]`/`[NDB]`/`[AIRPORT]` 中存在；否则报错。

#### 3.9.2 扇区与所有权

```text
SECTOR:KSFO_TWR:0:3000
OWNER:KSFO_TWR
BORDER:KSFO_TWR_B
```

| 指令 | 格式 | 说明 |
|---|---|---|
| `SECTOR` | `SECTOR:名称:下限:上限` | 高度单位英尺；`0` = 地面；不要写 `FL180` |
| `OWNER` | `OWNER:id1:id2:...` | 按优先级；第一个在线者获得；后面的兜底 |
| `BORDER` | `BORDER:线1:线2:...` | 引用 `SECTORLINE`/`CIRCLE_SECTORLINE`；必须闭合 |
| `ALTOWNER` | `ALTOWNER:规则名:id1:id2` | 可选；需要配套的 ownership 设置 |
| `DISPLAY` | `DISPLAY:当前扇区:扇区A:扇区B` | 可选；边界高亮条件 |
| `DISPLAY_SECTORLINE` | 同上，带线名 | 可选 |

> 三个命名空间不要混：`SECTOR` 名供 `COPX` 的 FROM/TO 引用；`SECTORLINE` 名供 `BORDER` 引用；`OWNER` 只查 `[POSITIONS]` 的 identifier。它们可以重名，但建议按 `TWR`/`APP`/`CTR` 语义起名，避免排查时混淆。

**顺序**：`SECTOR` 的顺序就是判定顺序；**小扇区/低扇区必须写在前面**。例：

```text
SECTOR:KSFO_TWR:0:3000
...
SECTOR:KSFO_APP:0:10000
...
SECTOR:KSFO_CTR:10000:60000
...
```

**兜底**：`OWNER` 后面的位置用于“前面的人不在线”时接管。单开 TWR 时，如果 APP/CTR 不在线，TWR 应能按 `OWNER` 接管外层；否则测试时会看到“只亮一个圈”。

**共享边界**：相邻扇区共用同一条 `SECTORLINE`（或同坐标的不同线），不要各自画近似线；否则会出现缝或重叠。共享线的方向可以不同，但端点必须一致。

#### 3.9.3 COPX / FIR_COPX

格式（11 个字段，冒号分隔；`|` 表示二选一，不是字面字符）：

```text
类型:DEP|FIXBEFORE:DEP RWY:FIX:ARR|FIXAFTER:ARR RWY:FROM SECTOR:TO SECTOR:CLIMB:DESCEND:COPNAME
```

示例：

```text
FIR_COPX:*:*:SERFR:KSFO:*:ZOA_CTR:SFO_APP:*:10000:SERFR
COPX:*:*:*:*:*:SFO_APP:ZOA_CTR:10000:*:APP_CTR
```

- `FIR_COPX`：用于 FIR 出口；`COPX`：用于扇区进出口。
- `FIX` 可写具体点，也可写 `*`；`FIX=*` 时高度仅用于显示，不参与剖面计算。
- `FROM`/`TO` 是 **SECTOR 名**，不是 identifier；如果两个扇区归同一管制员，该条会被跳过。
- 越具体的规则越靠前；用 `*` 的通配规则放后面。
- 教程示例：飞越 `SERFR` 前往 `KSFO`、从 `ZOA_CTR` 到 `SFO_APP`、下降到 `10000`。

#### 3.9.4 MSAW

`MSAW` 不是独立 `[MSAW]` 段；在 `[AIRSPACE]` 内写：

```text
MSAW:KSFO_MSAW:3000
COORD:N037.50.00.000:W122.30.00.000
COORD:N037.50.00.000:W122.10.00.000
COORD:N037.25.00.000:W122.10.00.000
COORD:N037.25.00.000:W122.30.00.000
COORD:N037.50.00.000:W122.30.00.000
```

- `MSAW:<Name>:<Altitude>`，后跟 `COORD` 闭合多边形；低于该高度时标牌显示 MSAW。
- 不确定是否支持时，先在测试配置中验证再交付。

### 3.10 `[SIDSSTARS]`

格式：

```text
SID:KSFO:10L:CIITY3:ORYAN SAHEY CIITY BCEEE DEDHD
STAR:KSFO:28R:...
```

| # | 字段 | 示例 | 说明 |
|---:|---|---|---|
| 1 | 类型 | `SID`/`STAR` | 离场/进场 |
| 2 | 机场 | `KSFO` | 必须是 `[AIRPORT]` 中的 ICAO |
| 3 | 跑道 | `10L` | 必须与 `[RUNWAY]` 完全一致 |
| 4 | 程序名 | `CIITY3` | 同一机场+跑道+类型下唯一；同一程序名可因跑道不同重复 |
| 5 | 路由点 | `ORYAN SAHEY ...` | 空格分隔；每个点必须存在于 `[FIXES]`/`[VOR]`/`[NDB]` |

- 匹配顺序：从上到下，第一条满足条件的行生效；**长路由/带过渡点的行放前面**。
- 同一程序多条过渡/多条跑道：写多行，按航路点数量从多到少排；跑道不同的同名程序是正常的。
- 路由点顺序按程序实际顺序写；不要为了“看起来全”而打乱。
- 不要用 `[SID]`/`[STAR]`（SCT 地图线）来指望飞行计划匹配；那是另一层。

### 3.11 `[FREETEXT]`、`[RADAR]`、`[GROUND]`

**`[FREETEXT]`**：

```text
[FREETEXT]
N037.37.11.302:W122.22.29.356:KSFO:KSFO TOWER 120.500
```

- 格式：`纬度:经度:[组名:]文字`；组名可省。
- 坐标用冒号分隔；文字里不要用冒号；不支持 CR/换行；用 ASCII。
- 组名用于显示设置分组；文字过长会重叠，注意位置。

**`[RADAR]`（可选）**：

```text
[RADAR]
RADAR2:KSFO ASR:N037.37.00.000:W122.22.00.000:60:100:3100:80:100:3100:100:100:3100
```

- `RADAR2` 字段：名称、纬度、经度、P 范围、P 高度、P 锥坡、S 范围、S 高度、S 锥坡、C 范围、C 高度、C 锥坡（具体含义见官方手册）。
- 上面的数值只是格式示例，不是真实雷达参数；不要照抄到生产。

**`[GROUND]`（可选）**：

```text
[GROUND]
EXIT:10L:A:LEFT:20
COORD:N037.37.00.000:W122.23.00.000
COORD:N037.36.58.000:W122.22.57.000
```

- 仅在需要地面滑行仿真时使用；不是扇区加载的必需项。
- `EXIT` 定义跑道出口；`TAXI` 定义滑行道；坐标用 `COORD` 逐点。
- 地面网络必须首尾连通；顺序按跑道端到出口排列。

### 3.12 段速查表

| 段 | 文件 | 必需 | 每行关键字段 | 备注 |
|---|---|---|---|---|
| `[INFO]` | SCT | 是 | 9 行 | 不可少行；中心/投影/磁差 |
| `[VOR]` | SCT | 否 | 识别码 频率 纬度 经度 | MHz |
| `[NDB]` | SCT | 否 | 识别码 频率 纬度 经度 | kHz |
| `[FIXES]` | SCT | 否 | 名称 纬度 经度 | SID/STAR 路由点 |
| `[AIRPORT]` | SCT | 是 | ICAO 频率 纬度 经度 类别 | 跑道最后列要引用它 |
| `[RUNWAY]` | SCT | 是 | 9 字段 | 每条物理跑道一行 |
| `[GEO]` | SCT | 否 | 组名 + 2 对坐标 + 颜色 | 线段；不填充 |
| `[REGIONS]` | SCT2 | 否 | 颜色 + 点列 | 填充；自动闭合 |
| `[LABELS]` | SCT2 | 否 | `"文字" 纬度 经度 颜色` | 静态文字 |
| `[POSITIONS]` | ESE | 是 | 11 字段 | identifier 被 OWNER 引用 |
| `[AIRSPACE]` | ESE | 是 | SECTORLINE/COORD、SECTOR、OWNER、BORDER | 归属核心 |
| `[SIDSSTARS]` | ESE | 否 | 5 字段 | 程序匹配 |
| `[FREETEXT]` | ESE/SCT | 否 | 纬度:经度:[组:]文字 | 不要冒号 |
| `[RADAR]` | ESE | 否 | RADAR2 | 专业模式 |
| `[GROUND]` | ESE | 否 | EXIT/TAXI + COORD | 地面仿真 |
| `[SID]`/`[STAR]` | SCT | 否 | 固定 26 字符图名 + 线段 | 地图图，不是匹配表 |
| `[ARTCC]` | SCT | 否 | 名称 + 两端坐标 | 只画线，不归属 |
| `[LOW AIRWAY]`/`[HIGH AIRWAY]` | SCT | 否 | 名称 + 两端坐标 | 航路显示 |

### 3.13 最小可运行示例

**`KSFO_DEMO.sct2`**（保存为 ANSI/ASCII，无 BOM）：

```text
; KSFO_DEMO.sct2 - minimal EuroScope sector, static geometry
; Save as ANSI (ASCII only). No UTF-8 BOM.
; Demo data only; not for operational use.

[INFO]
KSFO DEMO SECTOR
KSFO_DEMO
KSFO
N037.37.11.302
W122.22.29.356
60.000
47.525
0.000
1.000

[VOR]
SFO 115.800 N037.37.10.197 W122.22.26.402

[FIXES]
SFO N037.37.11.302 W122.22.29.356

[RUNWAY]
10L 28R 118 298 N037.37.43.471 W122.23.36.276 N037.36.48.737 W122.21.25.776 KSFO

[AIRPORT]
KSFO 120.500 N037.37.11.302 W122.22.29.356 D

[GEO]
KSFO DEMO RUNWAY N037.37.43.471 W122.23.36.276 N037.36.48.737 W122.21.25.776 16777215
```

**`KSFO_DEMO.ese`**：

```text
; KSFO_DEMO.ese - minimal EuroScope sector, operational logic
; Must have the same base name as KSFO_DEMO.sct2 and sit in the same folder.

[POSITIONS]
KSFO_TWR:San Francisco Tower:120.500:KSFO_TWR:T:KSFO:TWR:-:-:7101:7177

[AIRSPACE]
CIRCLE_SECTORLINE:KSFO_TWR_B:SFO:5
SECTOR:KSFO_TWR:0:3000
OWNER:KSFO_TWR
BORDER:KSFO_TWR_B
```

**说明**：

- `[INFO]` 第 8 行为 `0.000`（真北），所以示例跑道 118/298 按真向；生产环境请按 AIP 磁向/磁差成对填写。
- `[POSITIONS]` 第 4 字段 `KSFO_TWR` 与 `OWNER` 一致；这样无论 EuroScope 版本按 identifier 还是按名称，都能对上。
- `CIRCLE_SECTORLINE` 中心 `SFO` 同时存在于 `[VOR]` 和 `[FIXES]`；中心解析不会找不到。
- `.ese` 必须与 `.sct2` 同名同目录；不要单独打开 `.ese`。
- 已验证：`validate_sector.py` 对该示例返回 `OK: 0 errors, 0 warnings`；在 EuroScope 3.2.11.0 中打开时可见 `SFO` 标签。跑道/GEO/扇区圈默认未显示，需按 §2.0 打开显示设置并连接后复核。

### 3.14 加一层进近（两扇区示例）

在最小示例上增加 APP，演示“小扇区在前 + OWNER 兜底”：

```text
[POSITIONS]
KSFO_TWR:San Francisco Tower:120.500:KSFO_TWR:T:KSFO:TWR:-:-:7101:7177
KSFO_APP:San Francisco Approach:124.200:KSFO_APP:A:KSFO:APP:-:-:5201:5277

[AIRSPACE]
CIRCLE_SECTORLINE:KSFO_TWR_B:SFO:5
CIRCLE_SECTORLINE:KSFO_APP_B:SFO:30

SECTOR:KSFO_TWR:0:3000
OWNER:KSFO_TWR:KSFO_APP
BORDER:KSFO_TWR_B

SECTOR:KSFO_APP:0:10000
OWNER:KSFO_APP:KSFO_TWR
BORDER:KSFO_APP_B
```

- 顺序：先 TWR（0–3000/5 NM），再 APP（0–10000/30 NM）。
- 只开 TWR 时，TWR 通过 `OWNER` 兜底接管 APP 外层；只开 APP 时，TWR 扇区由 APP 接管。
- 如果两个都在线，5 NM/3000 ft 内归 TWR，其余 30 NM/10000 ft 归 APP。
- 不要把 APP 写在 TWR 前面；否则 TWR 永远匹配不到。

### 3.15 常见分隔符速查

| 场景 | 分隔符 | 示例 |
|---|---|---|
| `[INFO]`、`[VOR]`、`[RUNWAY]`、`[GEO]` 字段 | 空格 | `SFO 115.800 N... W...` |
| `[POSITIONS]` 字段 | 冒号 | `KSFO_TWR:...:120.500:...` |
| `[SECTOR]`/`OWNER`/`BORDER`/`COPX` | 冒号 | `SECTOR:KSFO_TWR:0:3000` |
| `[SECTORLINE]` 的 `COORD` | 纬度:经度 | `COORD:N037.44.10.000:W122.23.03.000` |
| `[FREETEXT]` | 纬度:经度:组:文字 | `N...:W...:KSFO:文字` |
| `[SIDSSTARS]` 路由点 | 空格 | `ORYAN SAHEY CIITY` |
| `[GEO]` 坐标 | 空格（4 个坐标 token） | `N... W... N... W...` |
| 注释 | `;` | `; comment` |

---

## 四、常见错误与校验

### 4.1 四个验证层次

1. **结构/静态语义**：ASCII/ANSI、无 BOM、`[INFO]` 9 行、段名/字段数正确；坐标合法、引用存在、边界闭合、扇区顺序/高度正确、SID/STAR 可解析。
2. **离线渲染**：跑道/滑行道/边界形状与 AIP 目视一致；坐标轴和投影比例正确。
3. **EuroScope 几何**：加载无报错；显示设置打开后可见；中心/缩放正确。
4. **EuroScope 逻辑**：连接后频率正确；扇区归属正确；SID 匹配；COPX 提示。

### 4.2 常见症状表

| 现象 | 最可能原因 | 处理/验证 |
|---|---|---|
| 打开后全黑，或只有一两个标签 | 显示设置未开 `GEO`/`Runways`；中心/缩放不对 | 用 `OTHER SETTINGS → Display Settings…` 打开图层；不要按 F7 找显示设置；检查 `[INFO]` 中心 |
| 有地面图但没有跑道 | `Runways` 未开；`[RUNWAY]` 缺机场 ICAO；`[RUNWAY]` 字段数不对 | 开 `Runways`；确认 9 字段；机场 ICAO 在 `[AIRPORT]` |
| 连上后频率栏为空，或“不算我的” | 呼号与 prefix/suffix 不匹配；`[POSITIONS]` 未加载；identifier 与 OWNER 不一致 | 用 `KSFO_TWR` 登录；查 `.ese` 是否同名；查 `OWNER` 是否用 identifier |
| 看不到扇区圈/边界 | 未连接；该扇区不归你；`SECTOR` 顺序错；`BORDER` 未闭合 | 先连接顶层席位；查 `SECTOR` 顺序；查 `BORDER` 引用与首尾 |
| 扇区归属错/外层抢不到 | 大扇区写在小扇区前；`OWNER` 写成了呼号；高度区间反了 | 小/低在前；`OWNER` 用 identifier；`lower < upper` |
| 边界画不出来/缺一段 | 单条 `SECTORLINE` 首尾不同；`BORDER` 引用不存在的线；共享边端点不一致 | 补首点；查引用；共享边用同坐标/同名线 |
| 边界重叠或缝隙 | 相邻扇区各画了一套近似线；坐标舍入不一致 | 共用 `SECTORLINE` 或共用顶点；用同一数据源 |
| SID 永远匹配不上 | 跑道号不一致（`01L` vs `1L`）；路由点不在 FIX/VOR/NDB；长路由排在短路由后；程序名不在飞行计划 | 统一 runway 字符串；补 `[FIXES]`；长路由在前；检查 `$FP` 路由 |
| 条子上有 SID 图但无匹配 | 把 SCT 的 `[SID]` 当成了 `[SIDSSTARS]` | 匹配逻辑写在 ESE 的 `[SIDSSTARS]`；`[SID]` 只是图 |
| NDB 频率显示 `0.33` | 把 kHz 写成 MHz（`0.335`） | 写 `335.000` |
| 坐标报非法/整段不显示 | 秒出现 `60.000`；缺 3 位度；用负号；分/秒 >59；经纬反了 | 用 `fmt_dms`；检查 14 字符；先纬后经 |
| `.ese` 没加载 | 文件不同名；不在同一目录；扩展名不是 `.ese`；编码/BOM；语法错误 | 改成 `XXX.sct2` + `XXX.ese`；查 `Message` 标签；重新保存 ANSI |
| 换机/改名后 `.ese` 没加载 | 只改了主文件名没改 `.ese`；或只复制了 `.sct2` | 两个文件一起复制并保持同名；查 `Message` 标签 |
| 中文/特殊字符乱码 | 保存为 UTF-8（含 BOM）或系统 ANSI 不匹配 | 交付文件只用 ASCII；中文放 README；不要 BOM |
| 地面像一团乱线 | 建筑未裁剪；未简化；图层混在一起；重复线段 | 按机场半径裁剪；RDP 简化；分层；去重 |
| 颜色不对/整段不显示 | 用了 `#RRGGBB`；宏名冲突（`ILS`）；颜色字段缺失 | 用十进制/`#define kXxx`；统一前缀；显式写颜色 |
| 扇区边界显示但归属不生效 | 只画了 `[ARTCC]`；没写 `SECTOR`/`OWNER`；`SECTOR` 没匹配高度 | 归属必须写 `[AIRSPACE]`；检查高度/顺序 |
| `[FREETEXT]` 不显示 | 冒号数量不对；文字含冒号；坐标非法；组名未开 | 用 `纬度:经度:组:文字`；去掉文字中的冒号；打开组 |
| 建筑/滑行道文件过大 | 未裁剪/未简化；保留所有 OSM 节点 | RDP；裁剪；只保留机场范围 |
| 打开时报语法错误 | 段名拼错；字段数不对；[INFO] 少行；混入空段/全角字符 | 看 `Message`；用校验器；逐段注释定位 |
| 运行缓慢/加载很久 | 单文件数 MB–数十 MB；几何过密 | 简化；分层；拆分非必要数据；压缩交付 |
| Active airport/runway 列表为空 | `[AIRPORT]` 缺失/ICAO 拼错；未设置活动机场 | 查 `[AIRPORT]`；在 `Active airports/runways` 中勾选 |

### 4.3 硬门槛清单

发布前逐项打勾：

- [ ] `.sct2` 与 `.ese` 同名同目录，ASCII/ANSI 无 BOM。
- [ ] `[INFO]` 9 行；中心/比例/磁差合理。
- [ ] 所有坐标 14 字符；无 `60.000`；纬度 ≤90，经度 ≤180。
- [ ] `[RUNWAY]` 9 字段；每个机场 ICAO 存在于 `[AIRPORT]`。
- [ ] 每个 `[GEO]` 行 4 个坐标 token；组名/颜色可解析。
- [ ] 每个 `OWNER` 的 identifier 存在于 `[POSITIONS]`。
- [ ] 每个 `BORDER` 的线存在；单线闭合；多线 ring 闭合；无重复线名。
- [ ] `SECTOR` 顺序小/低在前；`lower < upper`；无重叠高度/范围冲突（按设计）。
- [ ] 每个 `SID/STAR` 的机场/跑道/路由点可解析；长路由在前。
- [ ] 若包内有 SID/STAR：至少一条在模拟机中匹配；若包内有 COPX：至少一条提示。
- [ ] `validate_sector.py --strict` 0 error。
- [ ] 真机/模拟机截图；`.asr` 可复现；`README`/许可齐全。

### 4.4 自动校验

随附 `scripts/validate_sector.py`：

```powershell
python scripts/validate_sector.py examples/KSFO_DEMO/KSFO_DEMO.sct2 examples/KSFO_DEMO/KSFO_DEMO.ese --strict
```

期望：

```text
OK: 0 errors, 0 warnings
```

它会检查：

- BOM/非 ASCII；
- `[INFO]` 9 行、中心坐标；
- `[VOR]`/`[NDB]`/`[FIXES]`/`[AIRPORT]`/`[RUNWAY]` 字段数、坐标、频率、机场引用；
- `[GEO]` 每行两对坐标；
- `[POSITIONS]` 字段数与 identifier；
- `[AIRSPACE]` 的 `OWNER`/`BORDER` 引用、扇区高度、单线闭合；
- `[SIDSSTARS]` 的机场/跑道/路由点（跨包引用默认降级为 warning）；
- `COPX` 字段数；
- `[FREETEXT]` 坐标。

> 它是“关键不变量”校验器，不是 EuroScope 解析器的完整复刻。最终仍以真机加载和模拟机测试为准。

### 4.5 排查树

```text
文件真的加载了吗？
├─ 没有任何标签/地图 → 检查文件路径、编码、[INFO]、Message
├─ 有标签但无跑道/GEO → 检查 Display Settings 的 Runways/GEO 组
├─ 有几何但无扇区圈 → 检查是否连接、SECTOR/OWNER/BORDER、是否顶层席位
├─ 有扇区但频率为空 → 检查 callsign 与 prefix/suffix、identifier/OWNER
├─ SID 不匹配 → 检查 [SIDSSTARS]、runway 字符串、路由点、$FP 路由
└─ COPX 不提示 → 检查 FIX/机场、FROM/TO、高度、规则顺序
```

**先分“静态”还是“动态”**：

- 静态：跑道、VOR、FIX、GEO、滑行道 → 不依赖连接，靠显示设置和 `[INFO]`。
- 动态：席位频率、扇区归属、SID、COPX → 通常需要连接/模拟机。

### 4.6 不是所有“没显示”都是错误

- EuroScope 默认只开部分图层；`[GEO]`/跑道不显示很可能是显示设置问题。
- 离线时扇区圈不亮，是正常的；归属逻辑需要连接。
- `[SID]`/`[STAR]` 地图线默认也不一定开；不要和 `[SIDSSTARS]` 匹配混淆。
- `.asr` 保存的是“你的显示选择”，换机器后可能需要重新勾选。

---

## 五、交付与维护

### 5.1 交付文件清单

| 文件 | 说明 |
|---|---|
| `SKILL.md` | Agent 入口（工作流/规则/命令） |
| `references/full-guide.md` | 本完整参考 |
| `examples/KSFO_DEMO/KSFO_DEMO.sct2` | 最小静态示例 |
| `examples/KSFO_DEMO/KSFO_DEMO.ese` | 最小逻辑示例 |
| `scripts/validate_sector.py` | 静态校验器 |
| `README.md` / `DATA_SOURCES.md` | 版本、AIRAC、来源、许可、已知限制 |
| `XXX.asr` | 显示布局（可选但建议） |

### 5.2 版本与维护

- 扇区版本号与 AIRAC 周期绑定，例如 `KSFO_SECTOR_v1.0_2601`。
- 每次换 AIRAC：更新导航数据、跑一次校验、用同一 scenario 回归 SID/COPX。
- 每次改边界：同步检查相邻扇区的共享线、重复/缺口、`SECTOR` 顺序。
- 每次改席位：同步检查 `OWNER` 的 identifier、callsign、频率、A-code。
- 在 `README` 写“本包仅用于模拟飞行/ATC 训练；数据版权归来源方”。

### 5.3 已知限制

- 本 Skill 的示例数据是教学用，不保证当前 AIRAC 精度；生产环境以 AIP 为准。
- `[INFO]` 第 8 行磁差、第 9 行 scale 在不同客户端/版本中的行为可能有差异；以目标版本实测为准。
- 复杂空域（多段共享边界、动态 ACTIVATE、GUEST、ALTOWNER）需要额外的场景测试；本 Skill 只给最小可用路径。
- 雷达/地面/滑行网络/风雨雪等高级功能不在最小流程内；需要时按官方手册单独验证。

### 5.4 参考资料

- 原始教程：`EuroScope扇区制作教程.docx`（KSFO 实例，版本 1.0）。
- EuroScope ESE Files Description：<https://www.euroscope.hu/wp/ese-files-description/>
- EuroScope User’s Manual 3.2.14.0：<https://www.euroscope.hu/documents/EuroScopeUsersManual.3.2.14.0.pdf>
- EuroScope Quick Start：<https://www.euroscope.hu/wp/quick-start/>
- VRC Appendix F（SCT2 Regions/Labels）：<https://vrc.rosscarlson.dev/docs/appendix_f.shtml>
- VRC Appendix G（SCT 格式要求）：<https://vrc.rosscarlson.dev/docs/appendix_g.shtml>
- VATSIM-UK Sector File Wiki（Coordinates、Basic、Runway、SCT、ESE）：<https://github.com/VATSIM-UK/UK-Sector-File/wiki>
- OurAirports 数据：<https://davidmegginson.github.io/ourairports-data/>
- Overpass API：<https://wiki.openstreetmap.org/wiki/Overpass_API>
- X-Plane Navdata：<https://developer.x-plane.com/article/navdata-in-x-plane-11/>

---

**Skill 使用原则**：先跑通最小示例，再逐步加机场、扇区、程序；每次只改一层，改完立刻校验。不要在没有备份的情况下直接编辑一个已经能跑的大扇区。
