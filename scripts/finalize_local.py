# -*- coding: utf-8 -*-
"""
本机收尾：把云端产物搬回本地项目，并生成言序 payload。

云端做到「成稿 + HTML + 图卡」，推送因公众号接口限制必须回本机（言序凭据只在客户端、
微信官方接口又要 IP 白名单）。本机跑完这一步后，产物就落在本地项目的
output/<日期>/ 与 wechat_payload/<日期>/，剩下的「发布图床 → 建稿 → 推草稿」
由我在会话里用言序连接器完成。

用法（在本机执行）：
  python scripts/finalize_local.py \
      --cloud  <云端产物解压目录>          # 里面有 output/ 和 drafts/
      --date   2026-10-05 \
      --local-root "C:\\...\\人民日报日报"
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

BASE_URL_DEFAULT = "https://goo-wechat-assets.app.workbuddy.host"


def copy_dir(src, dst):
    if not os.path.isdir(src):
        return 0
    os.makedirs(dst, exist_ok=True)
    n = 0
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(target, exist_ok=True)
        for f in files:
            shutil.copy2(os.path.join(root, f), os.path.join(target, f))
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", required=True, help="云端产物根目录（含 output/ 与 drafts/）")
    ap.add_argument("--date", required=True)
    ap.add_argument("--local-root", required=True, help="本地人民日报项目根目录")
    ap.add_argument("--base-url", default=BASE_URL_DEFAULT)
    ap.add_argument("--skip-payload", action="store_true")
    args = ap.parse_args()

    cloud, local, date = args.cloud, args.local_root, args.date
    if not os.path.isdir(local):
        print("本地项目目录不存在：%s" % local)
        return 1

    # 1) 搬产物
    n1 = copy_dir(os.path.join(cloud, "output", date),
                  os.path.join(local, "output", date))
    print("复制 output/%s：%s 个文件" % (date, n1))
    n2 = 0
    for name in ("%s.json" % date, "%s-stickers.json" % date):
        p = os.path.join(cloud, "drafts", name)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(local, "drafts", name))
            n2 += 1
    print("复制 drafts：%s 个文件" % n2)
    if not n1 and not n2:
        print("!! 云端目录里没有该日期的产物，检查 --cloud 与 --date")
        return 1

    # 2) 看 manifest，缺图要提醒
    mf = os.path.join(cloud, "output", date, "manifest.json")
    needs_images = True
    if os.path.exists(mf):
        m = json.load(open(mf, encoding="utf-8"))
        needs_images = bool(m.get("needs_images"))
        print("云端清单：长图文 %s 篇 / 贴图 %s 篇 / 图 %s 张"
              % (m.get("articles"), m.get("stickers"), m.get("images")))
        for d in m.get("degraded") or []:
            print("  - 待处理：" + d)
    if needs_images:
        print("\n!! 云端没有配图（未配 IMAGE_API_*）。长图文配图与贴图封面需要本机补：")
        print("   由我在会话里用 ImageGen 出图，再跑 compress_images.py，最后重跑本脚本。")

    if args.skip_payload:
        return 0

    # 3) 出言序 payload（用本地项目的脚本，路径解析才对）
    site = os.path.join(local, "wechat_site")
    os.makedirs(site, exist_ok=True)
    base = "%s/%s" % (args.base_url.rstrip("/"), date)
    made = []
    for mode, name in (("article", "%s.json" % date),
                       ("stickers", "%s-stickers.json" % date)):
        drafts = os.path.join(local, "drafts", name)
        if not os.path.exists(drafts):
            continue
        cmd = [sys.executable, os.path.join(local, "scripts", "build_yanxu_payload.py"),
               "--drafts", drafts, "--mode", mode,
               "--base-url", base, "--stage-dir", site,
               "--out", os.path.join(local, "wechat_payload", date)]
        p = subprocess.run(cmd, cwd=local, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
        print("\n[%s] exit=%s" % (mode, p.returncode))
        print("\n".join(out.splitlines()[-8:]))
        if p.returncode == 0:
            made.append(mode)

    print("\n完成。接下来（由我在会话里做）：")
    print("  1) 发布 %s 到公网图床" % site)
    print("  2) 抽查图片 200 后，用言序 create_article + publish_article 推草稿箱")
    print("  3) 草稿只进不群发；封面必须用文章自己的图")
    return 0


if __name__ == "__main__":
    sys.exit(main())
