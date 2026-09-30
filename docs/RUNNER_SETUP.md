# 云主机 + self-hosted runner：让推送彻底脱离本机

## 为什么本机甩不掉

微信官方接口取 `access_token`（含稳定版 `stable_token`）**强制校验 IP 白名单**，
官方文档原话：白名单内的 IP 才可以调用获取接口调用凭据接口或获取稳定版接口调用凭据接口。

而 GitHub 托管 runner 的出口 IP 是动态的：`api.github.com/meta` 里 `actions` 字段有
**5859 个 IPv4 CIDR**（还在变），根本没法填进白名单，也没有开放接口可以自动改白名单。

结论：想让 GitHub 定时推送，就必须有一个**固定公网 IP** 的执行环境。
做法：买一台轻量云主机 → 装 GitHub self-hosted runner → workflow 写
`runs-on: self-hosted`。这样**编排、定时、日志、代码全在 GitHub**，
只有 job 实际跑在你的云主机上，出口 IP 固定，白名单填一个就够。

---

## 1. 买云主机

| 项 | 建议 |
|---|---|
| 厂商 | 腾讯云轻量 / 阿里云轻量（哪家有活动买哪家） |
| 配置 | 2 核 2G 就够（每周只跑一次，纯 CPU 轻任务 + 几张图） |
| 价格 | 约 45 元/月；年付约 459 元（≈38 元/月）；新用户常有几十元/年的活动 |
| 地域 | 国内任意（上海/广州/北京/成都），不影响微信接口 |
| 系统 | Ubuntu 22.04 LTS |
| 关键 | 必须有**固定公网 IP**（轻量默认就带，买时确认） |

买好后在控制台记下：**公网 IP**、root 密码（或配置好 SSH 密钥）。

---

## 2. 装依赖（SSH 登录云主机执行）

```bash
sudo apt update
sudo apt install -y python3 python3-pip git fonts-noto-cjk curl
# fonts-noto-cjk 很关键：贴图图卡渲染要中文字体，不装会出方块或报错
python3 -m pip install --upgrade pip
```

验证字体：

```bash
fc-list :lang=zh | head -3      # 有输出说明中文装好了
```

---

## 3. 装 GitHub self-hosted runner

在 GitHub 打开 `sandsboy/gongzhonghao` → Settings → Actions → Runners →
**New self-hosted runner** → Linux x64，页面会给出带 token 的命令，照抄执行即可。
通用形态如下（token 以页面生成的为准，别手抄这里的）：

```bash
mkdir -p ~/actions-runner && cd ~/actions-runner
curl -o actions-runner-linux-x64-2.3xx.tar.gz -L \
  https://github.com/actions/runner/releases/download/v2.3xx/actions-runner-linux-x64-2.3xx.tar.gz
tar xzf ./actions-runner-linux-x64-2.3xx.tar.gz
./config.sh --url https://github.com/sandsboy/gongzhonghao --token <页面给的TOKEN>
```

装成开机自启的服务（这样重启后也能接任务）：

```bash
sudo ./svc.sh install
sudo ./svc.sh start
sudo ./svc.sh status        # 看到 active(running) 就对了
```

回到仓库 Settings → Runners，能看到这台机器状态为 **Idle / 绿色** 即注册成功。

---

## 4. 配置公众号 IP 白名单

在云主机上确认真实出口 IP：

```bash
curl -s https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential 2>/dev/null
curl -s ifconfig.me
```

然后到**公众号后台 → 设置与开发 → 基本配置 → IP 白名单**，把这个 IP 填进去
（一行一个，可以保留本机 `113.92.92.111` 和言序 `47.107.252.81` 作为备份）。

---

## 5. 配仓库 Secrets

Settings → Secrets and variables → Actions → New repository secret：

| Secret | 说明 |
|---|---|
| `WECHAT_APPID` | 公众号 AppID（wxb9b8…） |
| `WECHAT_APPSECRET` | AppSecret（**只存这里，绝不写进任何文件**） |
| `IMAGE_API_BASE` | 图像 API 根地址，如 `https://api.siliconflow.cn/v1` |
| `IMAGE_API_KEY` | 图像 API 密钥 |
| `IMAGE_MODEL` | 如 `black-forest-labs/FLUX.1-schnell`（按平台实际可用模型填） |
| `LLM_API_BASE` / `LLM_API_KEY` / `LLM_MODEL` | 改写用的文本通道（已有则保留） |

图像通道是 OpenAI 兼容的 `/v1/images/generations`，硅基流动、OpenAI、多数中转都吃这套。
不配也能跑，只是**没有配图**——而 `draft/add` 的封面是必填的（留空报 40007），
所以图像通道建议一定配上。

---

## 6. 启停切换（避免两边各出一份）

新 workflow 文件：`.github/workflows/weekly-selfhosted.yml`（已写好，默认到点就跑）。

启用前把旧的停掉，否则同一时间会出两份稿：

- 停用 `.github/workflows/weekly.yml`（把 `schedule` 注释掉，或在 Actions 页面 Disable workflow）；
- 停用本机的周一 08:30 主任务与两条补跑巡检（WorkBuddy 自动化里暂停）。

验证方式：Actions 页面选中本 workflow → **Run workflow**（可填 `run_date`），
跑完去公众号草稿箱看有没有新稿。

---

## 7. 排错对照

| 报错 | 原因 | 处理 |
|---|---|---|
| `40164 / 61004 invalid ip` | 云主机 IP 没进白名单 | 按报错里的 IP 填进后台（**以报错 IP 为准**，别信 curl 结果） |
| `40125 invalid appsecret` | AppSecret 被重置过 | 更新 Secret `WECHAT_APPSECRET` |
| `40007 invalid media_id` | 封面没传上（图像通道没配或出图失败） | 检查 `IMAGE_*` 三个 Secret 与余额 |
| 贴图卡面是方块/豆腐块 | 没装中文字体 | `sudo apt install -y fonts-noto-cjk` |
| runner 一直不接任务 | 服务没起 | `sudo ~/actions-runner/svc.sh status`，必要时 `start` |
| job 报 `python3: command not found` | 系统缺 python | `sudo apt install -y python3 python3-pip` |

---

## 8. 现状差异提示

云端**没有言序 MCP**（凭据托管在本机客户端），所以贴图在云端走微信官方的
图片消息通道（`draft/add` 的 `article_type=newspic`，已实测可用）。
也就是说：一旦切到云主机，长图文和贴图都由 `wechat_draft_push.py` 一条命令全推，
言序那条只作为本机手工兜底。
