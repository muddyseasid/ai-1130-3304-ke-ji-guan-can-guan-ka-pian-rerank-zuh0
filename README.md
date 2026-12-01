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

[业务规格](docs/SPEC.md)
