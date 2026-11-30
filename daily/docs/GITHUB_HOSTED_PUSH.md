# GitHub 托管 runner 推公众号草稿箱

> **已废弃（2026-10-26 用户定调）**：代理路线实测不通，托管 runner 通过
> `WECHAT_HTTPS_PROXY` 仍推不进草稿箱。**草稿箱推送统一走本机「言序」连接器**
> （`list_wechat_accounts` → `create_article` → `publish_article`），
> 官方接口 `wechat_draft_push.py` 只作本机备份（本机公网 IP 已在白名单）。
> 本文件仅作历史记录，**不要再用代理方案，也不要为此买代理**。

> **非主流程**：当前产品目标为 Actions 定时 **成稿入库**（见 README），不再依赖推草稿箱。下文仅供仍想用官方接口推送时参考。

# GitHub 托管 runner 推公众号草稿箱（可选）

托管 runner（`ubuntu-latest`）出口 IP 是动态的，**不能**填进公众号白名单。要在 Actions 里完成推送，需要：

1. 仓库 Secrets：`WECHAT_APPID`、`WECHAT_APPSECRET`
2. **静态出口代理** Secret：`WECHAT_HTTPS_PROXY`（形如 `http://user:pass@host:port`）
3. 公众号后台 **IP 白名单** 只加代理服务商文档里的 **固定 egress IP**（不是 GitHub 的 IP）
4. 建议配置 `IMAGE_API_*`，否则长文可能缺封面（会尝试 `assets/bg` 兜底图）

## 手动验收

**只推草稿箱（Secret 已在 GitHub Actions）**：Actions → **「微信草稿箱推送」** → Run workflow，填 `run_date`（如 `2026-10-26`）。未提交 `wechat_payload/` 时勾选 `rebuild_payload=1`。

Actions →「人民日报周更·云端备料」→ Run workflow，可选填 `run_date`。

推送相关步骤会在配置了 `WECHAT_*` 时自动执行；未配置则只备料（与以前一致）。

本地（本机 IP 已在白名单）可：

```bash
export WECHAT_APPID=wx...
export WECHAT_APPSECRET=...
python scripts/build_yanxu_payload.py --drafts drafts/2026-10-05.json --mode article --local-images --out wechat_payload/2026-10-05
python scripts/build_yanxu_payload.py --drafts drafts/2026-10-05-stickers.json --mode stickers --local-images --out wechat_payload/2026-10-05
python scripts/wechat_draft_push.py --check
python scripts/wechat_draft_push.py --payload-dir wechat_payload/2026-10-05
```

凭据也可放在**不入库**的 `config.local.json`：

```json
{"wechat": {"appid": "wx...", "appsecret": "...", "default_author": "吃喝玩乐GOO"}}
```

## 排错

| 现象 | 处理 |
|------|------|
| `61004` / `40164` | 白名单缺当前出口 IP；托管 runner 应检查代理 egress；本机直连则加本机公网 IP |
| `40007` | 缺封面图，配 `IMAGE_API_*` 或补 `output/<日期>/images/` |
| 贴图方块 | workflow 已装 `fonts-noto-cjk`，仍失败则检查 runner 日志 |

更省心的替代方案仍是 [RUNNER_SETUP.md](RUNNER_SETUP.md)（self-hosted runner + 固定云主机 IP，不必买代理）。
