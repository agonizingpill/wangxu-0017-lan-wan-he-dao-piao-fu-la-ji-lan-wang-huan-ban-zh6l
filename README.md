# 拦湾 · 河道漂浮垃圾拦网换班

北汀河段保洁队维护四处漂浮垃圾拦网。巡检员曾用同一张表记录正常空网和封航未到场，队长根据几次大重量手工估算更换周期，临时领取备网也会挤掉别组的班次。系统从巡检记录估计每张网在未来几天的捕集量，把备网规格和班组名额带入现场排班，最终给清运队生成撤下物料的交接凭条。

| 角色 | 操作 |
|---|---|
| `admin` | 登记网、备网与班组，排班、取消未出发班次，签交接 |
| `operator` | 录巡检，提交捕集预测，登记出发 |
| `viewer` | 读取网区巡检、预测及交接凭条 |

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl http://127.0.0.1:18436/health
docker compose exec -T backend python -m scripts.seed_demo
docker compose down -v --remove-orphans
```

HTTP 网关、FastAPI、PostgreSQL 分别监听 18436、19436、17936。OpenAPI 为 `/openapi.json`。Python 3.11 的 FastAPI 承担鉴权、审计及数据校验，PostgreSQL 保存业务记录和队列，Redis 支持 worker 心跳，Nginx 转发 HTTP API。也可在 `backend` 安装 `requirements.txt`，设置 `PROJECT_ID`、`DATABASE_URL`、`REDIS_URL`、`JWT_SECRET` 后运行 `uvicorn main:app` 与 `python -m core.queue_worker`。示例环境启用 `SEED_DEMO` 并创建 admin、operator、viewer，密码分别为 admin-wangxu-demo、operator-wangxu-demo、viewer-wangxu-demo。可用 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD` 设置新建演示账户密码。

## 2026 年 11 月 28 日值班剧本

1. 08:00 找到西堤网 `NET-CANAL-A`，网幅 390 cm，换网估计门槛 14 kg。
2. 08:10 查阅截至 11 月 25 日的 14 天巡检。捕集非零 4 天，空网仍有记录。
3. 08:20 提交 6 天负荷预估，平滑系数 0.2，等 worker 写入预测凭据。
4. 08:23 对码头近岸网试算，看到 11 月 17 日封航导致窗口无效。
5. 08:35 申请 `SPARE-390-A` 和 `CREW-EARLY`。此班组只有 1 个名额。
6. 09:00 班组领出备网，值班状态进入河道作业。已出发的任务不能被后台取消。
7. 11:20 清运称重 19.30 kg，使用 `BAG-CANAL-93` 和两个现场见证生成交接凭条。备网状态记录为已就位。

## 计算和记录

采用 Croston SBA。首次非零捕集的重量和距样本起点日数分别初始化平滑重量和间隔。每次非零捕集更新这两项，日预估为平滑重量除以间隔再乘以 `1 − α/2`，多日总量乘以预测长度并保留三位小数。全零且巡检齐全时估计为零。缺日或封航时，worker 返回具体失效日期。预测保存巡检日期与重量的 SHA-256，同一组数据、窗口和参数沿用同一预测凭据。

`backend/migrations` 定义护栏，`backend/domain` 负责巡检、估计、备网、排班、回执。巡检状态定义于迁移 010 和 `patrol_log.py`，备网和班次状态定义于迁移 030 与 `shifts.py`、`handover.py`，账户角色定义于基础迁移与各路由。演示数据为合成日账。许可证见 LICENSE。
