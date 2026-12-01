# 科技馆参观卡片重排 · 业务规格

场馆内容运营提交亲子参观时段。按观众兴趣和到场距离打分，排除排队超标及关闭展项，避免楼层来回和连续同类。

最终输出为限流后的展项导览卡序列。决策状态以 `result.decision` 为准，`stages` 按计算顺序保留输入与结果摘要。

## 决策阶段

### `visit_profile`

同一成员的同主题重复信号取最大权重后按全家合并，消除重复埋点偏差。

输入字段 `visits`（rows）、`access_floor`（int）。

可复算核对项 `family_interests.space`、`visitors`。

### `gallery_timings`

开放时段采用左闭右开，始终优先拦截时段与等候超限。

输入字段 `cards`（rows）、`visit_minute`（int）、`queue_limit`（int）。卡片可带 `revision`（int，默认 1）与样本字段 `observations`、`legacy_observations`（int），随准入结果原样下传。

可复算核对项 `admitted_cards.1.id`、`blocked_cards.Laser`。

### `engagement_prior`

将兴趣和展项互动先验分开，低支持混入馆内均值，距离与等待消耗单独入分。

展项改版（`revision > 1`）后，旧版互动只作证据保留在 `legacy_observations`，不充作新版样本：当版平滑只计 `observations`，未登记当版互动时支持度按 0 处理、先验整体回退馆内均值，避免旧互动把推荐排序带偏。未改版展项沿用未登记样本按 5 条处理的旧约定。

输入字段 `admitted_cards`（rows）、`family_interests`（obj）、`starting_floor`（int）、`prior_strength`（num）。

可复算核对项 `ranked_cards.0.id`、`ranked_cards.0.posterior`。

### `deck_diversify`

贪心重排在每次选卡时重算楼层变更成本，强制打散连续同类展项。

馆员试推通过可选单据字段 `trial_push`（`exhibit_ids` 为字符串数组，可选 `limit` 名额）从同一组卡入口提交。基线导览先按原规则、且在**排除试推卡**的卡池中计算；试推卡只经受控环节进入：

- 同主题原位替换：试推卡与被替换卡同楼层（楼层动线逐段不变）、不破坏连续同类打散，并保住原导览覆盖的兴趣主题；
- 同层追加：仍有名额与卡位余量时，仅在当前楼层、不同分组追加，绝不新增楼层移动；
- 不满足条件的试推卡逐条记入 `trial_push.deferred` 及原因，名额受 `limit` 约束。

输入字段 `ranked_cards`（rows）、`starting_floor`（int）、`card_limit`（int）、`switch_cost`（num）、`trial_push`（obj，可选）。

可复算核对项 `tour_cards.0.id`、`tour_cards.1.id`、`tour_cards.2.id`。

### `route_release`

为导览卡形成动线与拦截凭据，空集明确回退到现场路线图。试推卡在 `journey` 与 `handoff.trial_exhibits` 中以 `trial` 标记，签发结论与普通导览单一致。

输入字段 `tour_cards`（rows）、`blocked_cards`（obj）、`starting_floor`（int）、`left_out`（words）。

可复算核对项 `decision`、`changes_of_floor`、`journey.2.exhibit`。

## 单据与核对

`rows` 是由对象组成的数组，`obj` 是键值对象，`words` 是字符串数组，`ints` 是整数数组。数值须有限。快照中的后续字段由前序模块派生。除 `trial_push` 为可选字段外，其余顶层字段均为必填，未声明字段一律按 422 退回。

单据时点使用业务输入约定的分钟或日序，具体单位见阶段规则。运行指纹以按键排序的 UTF-8 JSON 计算 SHA-256。相同单据与策略重跑生成同一指纹。晚到的互动只进入其后的新单据，不能改写已签发导览单；凭原始单据对旧单执行核对，仍复现签发时的站序与指纹。

下游动作由 `result.handoff` 记录。业务状态与请求错误分别处理。字段缺失或无效返回 422。有效单据依据模块输出给出签发、冻结、转派或保留证据的结论。
