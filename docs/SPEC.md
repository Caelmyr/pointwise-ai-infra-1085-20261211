# 台面请求与回执

工作台有一个读相机档案的入口和一套接台动作。所有命令由 CLI `op` 或 HTTP `POST /api/<action>` 提供。入口接受 JSON 对象。CLI 的请求参数可为 `@文件路径`、`-` 或 JSON 文本。错误响应有 `error` 字段。

## 相机与暗片

| 动作 | 接收内容与结果 |
| --- | --- |
| `camera-register` | 相机 `camera`、`revision`、`width`、可选 `mount`，以及 `bands`。每带含 `band`、`start`、`stop`、`min_rows` 与可选检测线 `stripe_bps`、`quiet_span`。 |
| `camera` / `column-routes` | 一对 `camera`、`revision`。可读原卡、带内单列地址与成对地址。 |
| `column-lookup` | 相机修订和 `columns`。查列的物理带号与实际读组。 |
| `dark-open` | `run`、`camera`、`revision` 和实体遮光配置标识 `shutter`。 |
| `dark-add` | `run` 和 `lines` 数组。每条含 `source`、物理 `frame`、物理 `line`、`band`、整带 `samples` 及可选 `masked`。 |
| `dark-lock` / `dark-status` / `dark-worklist` | `run`，分别封存、查看进度或列出缺件。 |
| `survey` / `certify` | `survey` 计算闭光批报告。`certify` 接收 `run` 与 `certificate`，保存正式报告。 |
| `band-report` / `certificate-audit` | 查看具名证书的带级结果或证书与原封存批的指纹。 |

所有窗口和带范围均采用绝对物理列 `[start, stop)`。`samples` 保留完整的位置顺序。`null` 表示这一列无读数，值 0 是实测。镜像上报可有不同 `source`，同一暗片物理行由 `frame`、`line`、`band` 三个字段识别。台账保留原报告和封存指纹。

## 读头与接台

| 动作 | 接收内容与结果 |
| --- | --- |
| `readout-capacity` | 给 `exposure` 和 `certificate` 查传感器宽度、每档读组数和读头占用。 |
| `capture` | `exposure`、`certificate`、`mode`、完整 `charges`，可附 `material`。`mode` 为 `native` 或 `paired`。 |
| `readout` / `verify-readout` | `exposure`，查看或验证原读出分组。`readout-segment` 另接受从 0 起的读组序号 `first` 和 `count`。 |
| `evaluate` / `window-map` / `measure-window` | `exposure`、`kind`、`start`、`stop`、`threshold`。可读测量条件及数据所覆盖的物理列组。 |
| `receiver-register` | `station`、`kind`、`threshold`、`min_width` 和可选 `bench`。类型为 `wide` 或 `edge`。 |
| `receive` / `receiver-preview` | `station`、`exposure`、`start`、`stop` 和 `slip`。成功交验由 `receive` 签发。 |
| `slip` / `verify-slip` | `slip`。读回交验记录及检查它引用的读头数据。 |
| `intake` / `verify-intake` | `station`。查看接台结果及收据核验。 |

`charges` 是读头测试端提交的原模拟量，每列为整数。原尺度保持逐列，合读保持固定物理边界的两列和值。已消费的曝光只认原请求；同一实拍的读出可交给不同接台请求。宽面阈值为每列最低值，查成对数据时用相同单位。窄边阈值为左列减右列。
