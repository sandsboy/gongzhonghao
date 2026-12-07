#!/usr/bin/env bash
# 上传 2026-10-17 贴图图卡到言序（ticket 一次性，一个 ticket 一张图）
# 输入：_tickets_2026-10-17.txt，每行 "图卡序号|ticket"（序号为 _cardlist 的 0 基索引）
# 输出：成功按 "<stickers key>|<url>" 与 "<本地路径>|<url>" 两行追加到 _uploads_2026-10-17.jsonl
set -u
export PATH="/usr/bin:/bin:/mingw64/bin:/c/Windows/System32:/c/Windows:$PATH"
cd "C:/Users/Administrator/WorkBuddy/rmrb-picker-cloud" || exit 1
PY="C:/Users/Administrator/.workbuddy/binaries/python/versions/3.13.12/python.exe"
OUT="_uploads_2026-10-17.jsonl"
LIST="_cardlist_2026-10-17.json"
TICKETS="_tickets_2026-10-17.txt"

if ! command -v curl >/dev/null 2>&1; then
  echo "ERROR: curl 不在 PATH 中"; exit 2
fi

OK=0; FAILED=""
while IFS='|' read -r IDX T; do
  [ -z "${T:-}" ] && continue
  INFO=$("$PY" -c "import json;it=json.load(open('$LIST',encoding='utf-8'))[$IDX];print(it['key']);print(it['path'])")
  KEY=$(printf '%s\n' "$INFO" | sed -n 1p)
  PP=$(printf '%s\n' "$INFO" | sed -n 2p)
  R=$(curl -s -m 60 -F "file=@$PP" "https://toolsvip.cn/api/once/upload?ticket=$T")
  U=$(printf '%s' "$R" | "$PY" -c "import sys,json
try:
    print((json.load(sys.stdin).get('data') or {}).get('url') or '')
except Exception:
    print('')")
  if [ -n "$U" ]; then
    printf '%s|%s\n%s|%s\n' "$KEY" "$U" "$PP" "$U" >> "$OUT"
    OK=$((OK+1)); echo "OK   [$IDX] $KEY"
  else
    FAILED="$FAILED $IDX"; echo "FAIL [$IDX] $KEY -> $R"
  fi
done < "$TICKETS"
: > "$TICKETS"
echo "=== 本批成功 $OK 张；失败序号：${FAILED:-无} ==="

"$PY" - <<'PYEOF'
import json
items=json.load(open('_cardlist_2026-10-17.json',encoding='utf-8'))
done=set()
for line in open('_uploads_2026-10-17.jsonl',encoding='utf-8'):
    k=line.split('|',1)[0].strip()
    if k.startswith('stickers/'):
        done.add(k)
rem=[it['key'] for it in items if it['key'] not in done]
print('=== 图卡进度：已完成 %d / %d，剩余 %d ===' % (len(done), len(items), len(rem)))
if rem:
    print('剩余前 5：', rem[:5])
PYEOF
