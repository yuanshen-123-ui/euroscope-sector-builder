# <SECTOR TITLE>

- 版本：`<VERSION>`
- AIRAC / 数据集：`<AIRAC_OR_DATASET>`
- 覆盖范围：`<AIRPORT / TMA / ACC>`
- 生成器：`euroscope-sector-builder`
- 生成日期：`<YYYY-MM-DD>`

## 文件

- `<BASE>.sct2` — 静态几何
- `<BASE>.ese` — 席位、扇区、SID/STAR、COPX
- `<BASE>.asr` — 显示布局（可选）
- `DATA_SOURCES.md` — 数据来源与许可（如果有外部数据）

## 验证状态

- [ ] `validate_sector.py --strict` 通过（0 errors）
- [ ] EuroScope 3.2.x 加载通过（`SCT` + `ESE`）
- [ ] 显示设置打开后跑道/GEO/扇区可见
- [ ] 模拟机/私服：频率、扇区归属、SID/COPX 已验证
- [ ] 在干净目录/另一台机器上复测

## 数据来源与许可

列出 AIP、OSM、OurAirports、X-Plane/Navigraph/Aerosoft 等来源、AIRAC 周期、URL、许可。不要包含未授权的原始导航数据。

## 已知限制

- 仅用于模拟飞行/ATC 训练。
- 示例数据/占位数据的位置。
- 未完成的验证项。
- 与真实 AIP 的差异。

## 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.0.0 | YYYY-MM-DD | 初始版本 |
