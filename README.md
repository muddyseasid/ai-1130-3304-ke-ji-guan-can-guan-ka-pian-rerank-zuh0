> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 科技馆参观卡片重排

场馆内容运营用它处理亲子参观时段，取得限流后的展项导览卡序列。按观众兴趣和到场距离打分，排除排队超标及关闭展项，避免楼层来回和连续同类。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m gallery_path.cli compose-tour --summary
docker compose exec -T app python -m gallery_path.cli compose-tour --case exception --summary
docker compose exec -T app python -m gallery_path.cli inspect visit_profile
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18263/docs`


调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

## 改版展项试推

馆员从同一组卡入口（`/api/run` 或 `compose-tour`）提交可选字段 `trial_push`：

- 卡片用 `revision` 标注版次，改版前互动放在 `legacy_observations`，只留证据、不进新版先验，避免旧样本扭曲推荐排序；
- `trial_push.exhibit_ids` 给出试推展项，可选 `limit` 限制名额；
- 仅当试推卡能同层原位替换（保住原导览兴趣主题、不增加楼层移动、不破坏连续同类打散）或同层追加时才签发，否则逐条进入 `trial_push.deferred` 并注明原因；
- 试推卡在导览单 `journey` 与 `handoff.trial_exhibits` 中以 `trial` 标记。已签发导览单的指纹不随后到互动变化，`verify` 始终复现签发时的站序。

示例单据见 [sample_data/gallery_path_trial.json](sample_data/gallery_path_trial.json)：

```bash
python -m gallery_path.cli compose-tour --input sample_data/gallery_path_trial.json --summary
```

[业务规格](docs/SPEC.md)
