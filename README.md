# bohrium-photon-guard（玻尔光子守护）

面向 **玻尔·科学空间（Bohrium / SciX）** 的本地 Agent Skill：在跑高耗光子任务（全面审稿「预计消耗数百光子」、深度审稿、长文献调研等）之前，先看清光子余额与到期风险；也支持按厂商口径对账光子流水。

全程**只读**：只读本机已登录玻尔客户端的 cookie 文件，只发查询请求；不写不改玻尔数据，不打印、不落盘 token。

## 功能

| 脚本 | 作用 |
|---|---|
| `scripts/photon_status.py` | 输出总剩余光子、本月套餐剩余/总量、额外光子剩余、会员到期日、按到期日排序的逐笔礼包（含 30 天内到期提醒）；支持 `--json` |
| `scripts/photon_audit.py` | 分页拉取全量光子流水，按事件语义分类（发放 / 扣费 / 退还冲销），输出 Markdown 表 + CSV 与汇总 |

## 安装

### 方式一：拷贝到玻尔客户端 Skill 扫描根（本机）

```bash
mkdir -p ~/.bohrium/skills/bohrium-photon-guard
cp SKILL.md ~/.bohrium/skills/bohrium-photon-guard/
cp -r scripts references ~/.bohrium/skills/bohrium-photon-guard/
```

Windows 默认路径为 `C:\Users\<用户名>\.bohrium\skills\bohrium-photon-guard`。目录名必须是 `bohrium-photon-guard`，放进扫描根后**下一轮会话**即可被识别；没有单独的发布或注册 API。

### 方式二：直接使用脚本

只需要 Python 3（标准库，无第三方依赖）。登录态默认读 `%LOCALAPPDATA%\com.bohrium.scix\.cookies`，也可用 `--cookies <路径>` 或环境变量 `BOHRIUM_COOKIES` 指定。

## 用法

```bash
# 1) 看余额与到期（人类可读 / JSON）
python scripts/photon_status.py
python scripts/photon_status.py --json

# 2) 流水对账（在当前目录写出 photon_audit.md 与 photon_audit.csv，并打印 Markdown）
python scripts/photon_audit.py --out-dir output

# 3) 指定登录态文件
python scripts/photon_status.py --cookies /path/to/.cookies
```

在玻尔客户端里直接对 Agent 说：

- 「玻尔光子还剩多少」
- 「套餐什么时候到期」
- 「开审稿前看看额度」
- 「本月用了多少光子」

Skill 会先跑 `photon_status.py`，在全面审稿/深度审稿/长文献调研前提醒余额与 30 天内到期礼包；对账时再跑 `photon_audit.py`。

### 退出码

| 退出码 | 含义 |
|---:|---|
| 0 | 成功 |
| 1 | 参数或输出写入错误 |
| 2 | 没找到登录态 / 登录态文件无效（中文提示如何登录） |
| 3 | 登录态被服务端拒绝（401/403），需在客户端重新登录 |
| 4 | 网络或服务端返回异常 |

## 脱敏输出示例

> 以下数字与日期均为**虚构示例**，仅用于展示格式。

`photon_status.py`：

```text
玻尔·科学空间 光子状态

- 总剩余光子：12000
- 本月套餐：剩 3826 / 总量 4000
- 额外光子（剩余）：8174
- 会员到期日：2099-01-15（Plus）

30 天内到期的礼包：
- 2098-12-25 到期：3000 光子（学术写作升级赠送）
- 2099-01-05 到期：100 光子（社区任务奖励）

逐笔礼包（按到期日排序，到期日厂商只给到日）：

| 到期日 | 数量（光子） | 到账时间 | 备注 |
|---|---:|---|---|
| 2098-12-25 | 3000 | 2098-12-01T10:00:00+08:00 | 学术写作升级赠送 |
| 2099-01-05 | 100 | 2098-12-10T08:00:00+08:00 | 社区任务奖励 |
| 2099-01-14 | 4000 | 2098-12-15T00:00:00+08:00 | Plus会员权益 |
```

`photon_audit.py` 摘要（节选）：

```markdown
| 项目 | 数值 | 笔数 |
|---|---:|---:|
| 真实发放合计（不含退还冲销） | 8650 | 5 |
| 消耗合计（扣费） | 12 | 1 |
| 退还冲销合计（任务中止退回，不计入发放） | 207 | 2 |
| 推算余额（发放 − 消耗 + 退还冲销） | 8845 | — |
| 官方当前剩余（quota/info total） | 12000 | — |

> 口径说明：推算式数字不能替代官方余额。
```

## 口径说明

- **登录态**：`%LOCALAPPDATA%\com.bohrium.scix\.cookies` 是玻尔客户端的明文 JSON 数组（`raw_cookie` 等字段）。接口需要 `Cookie` 中的 `sso-brmToken` 以及请求头 `X-Bohrium-Platform: bohrium-account`。
- **`total` 是当前剩余余额**，不是发放总额；`quotaTotal` / `quotaAvailable` 是本月套餐发放额 / 剩余；`extraTotal` 是额外光子**剩余**，不是总额。
- **`eventType=2` 是扣费**，其 `changeNum` 也是正数，不能看符号。
- **退还冲销**：备注（`remark` / `remarkEn`）含「退还 / 退回 / 返还 / refund / return / revert」的发放事件是任务中止退分，属于冲销，不计入发放合计。
- **到期日只到日**：`expireAt` 原样保留厂商给的 `YYYY-MM-DD`，不自行补 `23:59`；到账时间 `createTime` 原样展示。
- **推算式数字不能替代官方余额**：流水求和得到的推算余额仅供参考，官方余额以额度接口的 `total` 为准。

接口与字段细节见 [references/api-notes.md](references/api-notes.md)。

## 目录结构

```text
bohrium-photon-guard/
├── SKILL.md                 # Skill 定义（仅 name + description frontmatter）+ 工作流
├── scripts/
│   ├── photon_status.py     # 余额 / 套餐 / 会员到期 / 逐笔礼包
│   ├── photon_audit.py      # 全量流水分类对账（Markdown + CSV）
│   └── _bohrium_common.py   # 共享只读请求与口径函数
├── references/api-notes.md  # 接口与口径（脱敏）
├── tests/
│   ├── test_photon_guard.py # 离线夹具测试（本地假 HTTP 服务）
│   └── fixtures/            # 虚构接口返回值
├── LICENSE                  # MIT
└── README.md
```

## 测试

```bash
python tests/test_photon_guard.py
```

离线测试用本地回环假服务返回固定夹具，验证分类、汇总、日期格式、分页、未登录/被拒退出码，以及输出不含 token。

## 边界

- 不做充值、支付、签到、领取、改账号或重新登录。
- 不适用于 Qoder、WorkBuddy 等其他平台的额度查询。
- 不绕过玻尔客户端登录态；登录失效时提示用户在客户端重新登录。

## License

[MIT](LICENSE) © 2026 shen1950
