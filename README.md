# ColumnGate 检测相机交验台

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m columngate demo
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m columngate bench --rows 256 --passes 10
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m columngate fuzz --trials 30 --seed 12
```

需要 Python 3.11 与标准库。`demo` 用独立台账走完闭光采样、签证、实拍、窄边交验。`bench` 测量同一具名闭光批的巡检吞吐、P95 和内存峰值。`fuzz` 将实采报告拆批、换序与重送，比较封存和签证结果。

## 固定列纹诊断与自动读出档

证书的每带结果给出 `stripe_intensity_bps`（去掉每行零点后的条带解释度，满分 10000）、`stripe_orientation`（`even`/`odd`）与 `stripe_required_bps`。同向固定列纹达到 `stripe_bps` 即标为 `stripe`。宽面接台只能用合读档进入已确证条纹带，窄边仍需原尺度两枚单列。

`capture` 可省略 `mode`，改为提供窗口：

```sh
python3 -m columngate op capture '{"exposure":"ticket-1","certificate":"proof-a","charges":[1,7,1,7,7,-1],"kind":"wide","start":0,"stop":4}'
python3 -m columngate op capture-review '{"exposure":"ticket-2","certificate":"proof-a","kind":"edge","start":4,"stop":6}'
```

应用在消费曝光前选出唯一读出档并锁定；`readout` 的 `selection` 字段保留理由与覆盖带。

## 使用真实台账

```sh
export PYTHONPATH=src
export PYTHONDONTWRITEBYTECODE=1
python3 -m columngate op camera-register @samples/camera.json
python3 -m columngate op dark-open '{"run":"shift-a","camera":"cell-a","revision":"r1","shutter":"inserted"}'
python3 -m columngate op dark-add @samples/dark.json
python3 -m columngate op dark-lock '{"run":"shift-a"}'
python3 -m columngate op certify '{"run":"shift-a","certificate":"proof-a"}'
python3 -m columngate op capture @samples/panel.json
python3 -m columngate op receiver-register '{"station":"micro","kind":"edge","threshold":4,"min_width":2}'
python3 -m columngate op receive @samples/receipt.json
python3 -m columngate op verify-slip '{"slip":"micro-a"}'
```

默认台账文件是 `inspection.json`。通过全局选项 `--cabinet` 或环境变量 `COLUMN_CABINET` 指向另一份台账。首个进程登记后可直接启动新进程读回。

HTTP 入口用 `PYTHONPATH=src python3 -m columngate serve`。`GET /healthz` 可查进程状态，`GET /routes` 返回命令名。发送 JSON 至 `POST /api/<action>` 与上述命令操作同一台账。字段与流程见 `docs/SPEC.md`，读出记录的边界及台账见 `docs/DESIGN.md`。

## 可选容器部署

用 `docker compose up --build` 启动单个服务，端口为 22291。台账卷名为 `cabinet`。
