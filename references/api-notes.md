# 玻尔接口与口径说明（脱敏）

本文档只记录接口路径、请求头要求与字段语义，不含任何 cookie 值、uid、用户名或真实余额数字。

## 登录态

- 位置：`%LOCALAPPDATA%\com.bohrium.scix\.cookies`（玻尔客户端明文 cookie 罐）。
- 格式：JSON 数组，每项含 `raw_cookie`（形如 `name=value; Path=/; ...`）、`domain`、`expires`。
- 相关 cookie：`sso-brmToken`、`brmToken` 等。额度/会员/账号接口实际以完整 cookie 罐携带的 `sso-brmToken` 鉴权（仅带单个 `brmToken` 会 401）。
- 脚本只把 cookie 放在请求头里，不打印、不落盘。

## 请求要求

- 域名：`https://www.bohrium.com`
- 请求头必须包含：`X-Bohrium-Platform: bohrium-account`、`Cookie: ...`
- 建议同时带 `Origin: https://agent.bohrium.com`、`Referer` 与常见 `User-Agent`。
- 所有接口为只读查询（`integral_page` 虽为 POST，语义是分页查询）。

## 接口清单

| 用途 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 账号信息 | GET | `/bohrapi/v1/account/info` | 含 `userName` 等；缺平台头时可能 200 但字段不全 |
| 光子额度 | GET | `/platform-gateway/v1/benefits/quota/info` | 返回 `total`、`quotaTotal`、`quotaAvailable`、`extraTotal`、`extraExpireTime` 等 |
| 会员信息 | GET | `/platform-gateway/v1/membership/info` | 返回 `level`、`expireDate`、`photonNumber` 等 |
| 光子逐笔流水 | POST | `/bohrapi/v1/account/user/integral_page` | body：`{"page": 1, "pageSize": 200, "productLine": "Bohrium"}`；返回 `items` 与 `totalPage` |

## 字段口径与易错点

- `total`：**当前剩余余额**（= 套餐剩余 + 额外剩余），不是发放总额。
- `quotaTotal`：本月套餐发放额；`quotaAvailable`：本月套餐剩余。
- `extraTotal`：额外光子的**剩余**，不是总额。
- 会员到期日：`membership/info` 的 `expireDate`（只到日）。逐笔礼包的 `expireAt` 通常早一天，是额度本身的到期日。
- 逐笔流水字段：`eventType`（1=发放，2=扣费）、`changeNum`（数量；**`eventType=2` 时也是正数**）、`createTime`（到账时刻，带时区）、`expireAt`（到期日，**只到日，可能为空串**）、`remark`（备注）、`rechargeSource`（1=会员赠送，2=购买）。
- 事件分类：
  - `eventType=2` → 扣费（消耗）；
  - `eventType=1` 且备注含「退还 / 退回 / 返还 / refund / return / revert」→ 退还冲销（任务中止退回，不是新发放），不计入发放合计；
  - 其余 `eventType=1` → 发放。
- 日期展示：`expireAt` 只保留厂商给的 10 字符日期（如 `YYYY-MM-DD`），**不补 `23:59`**；`createTime` 原样展示。
- 对账口径：真实发放合计、消耗合计、退还冲销合计来自逐笔流水求和；推算余额 = 发放 − 消耗 + 退还冲销，只能作参考，**推算式数字不能替代官方余额**（官方余额以 `quota/info` 的 `total` 为准）。
- 流水分页：按 `page` 递增直到 `page >= totalPage` 或 `items` 为空；脚本设有页数上限防止异常死循环。

## 只读边界

本 Skill 只调用上表中的 GET 与查询类 POST，不调用任何签到、领取、充值、下单、登出或账号修改接口。
