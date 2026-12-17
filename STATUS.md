# STATUS — bohrium-photon-guard

## 目标

为玻尔·科学空间（Bohrium / SciX）提供一个可安装的本地 Skill，让用户在高耗光子任务前查看余额与到期风险，并可按厂商口径对光子流水对账；源码作为公开 GitHub 仓库发布，同时安装到本机玻尔客户端 Skill 扫描根。

## 完成内容

- 工作副本：`D:\Claude\人工智能产品测试\projects\01-agent-tooling\bohrium-photon-guard\`
  - `SKILL.md`：仅 `name` + `description` 的 frontmatter，工作流与汇报规则、触发词与不触发边界。
  - `scripts/photon_status.py`：余额、本月套餐、额外光子、会员到期日、逐笔礼包（按到期日排序，到期日只到日，30 天内到期提醒），支持 `--json`、`--cookies` / `BOHRIUM_COOKIES`、`--base-url`（测试用）。
  - `scripts/photon_audit.py`：全量流水分页拉取，事件语义分类（扣费 / 退还冲销 / 发放），输出 Markdown + CSV 与汇总，注明「推算式数字不能替代官方余额」。
  - `scripts/_bohrium_common.py`：共享只读请求、口径与错误码。
  - `references/api-notes.md`：接口、请求头与口径（脱敏）。
  - `tests/test_photon_guard.py` + `tests/fixtures/`：离线夹具测试（本地回环假服务，10 项）。
  - `README.md`、`LICENSE`（MIT）、`.gitignore`；`output/` 留验证与自检记录。
- 已安装到：`C:\Users\LENOVO\.bohrium\skills\bohrium-photon-guard\`（仅 `SKILL.md`、`scripts/`、`references/`），读回 `SKILL.md` 与 `scripts/` 与工作副本一致；下一轮会话生效。
- 公开仓库：https://github.com/shen1950/bohrium-photon-guard

## 验证结果

- 离线夹具测试：`python tests/test_photon_guard.py` → 10 项全部通过（分类、汇总、日期格式、分页、未登录/被拒退出码、输出不含 token）。
- 真实账号只读实跑：`photon_status.py --json` 与 `photon_audit.py --out-dir <临时目录>` 均退出码 0，字段齐全、日期仅到日、CSV/Markdown 结构完整；报告只记「实跑成功、字段齐全」，未写入任何真实数字（见 `output/real-run-verification.md`）。
- Skill 三类提示自检（代表性触发 / 边界 / 非触发）：通过（见 `output/skill-self-check.md`）。
- 安装读回核对：通过。

## 仓库路径与 commit

- 本地：`D:\Claude\人工智能产品测试\projects\01-agent-tooling\bohrium-photon-guard\`
- 远端：`https://github.com/shen1950/bohrium-photon-guard.git`（public，`main`）
- commit：`9a530f2` `feat: add bohrium-photon-guard skill for Bohrium photon balance and ledger audit`；`b1b9762` `chore: add STATUS and workspace hygiene config`
- 注：`.wsproject` 已登记 `keep_in_root: ["SKILL.md"]`，避免 wsweep 把 Skill 入口文件当根目录产物收走。

## 是否已推送

已推送。远端 `HEAD` 与本地 commit 一致（`9a530f2ab6839b67de4521ee3d0db7483856b0bb`）。本机无 gh CLI，使用本机既有 HTTPS git 凭证经 GitHub API 创建公开仓库后推送，未把任何凭据写入仓库。

## 下一步

- 在玻尔客户端开新一轮会话，用「帮我全面审稿这篇论文，先看看玻尔光子还剩多少」验证已安装 Skill 能被发现并触发。
- 如后续玻尔接口字段变化，更新 `references/api-notes.md` 与测试夹具后重新拷贝到 `~/.bohrium/skills/bohrium-photon-guard/` 并提交推送。
