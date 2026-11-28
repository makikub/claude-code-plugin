#!/bin/bash
# セッション開始時に日時情報を出力（JST）

export TZ="Asia/Tokyo"

DATE=$(date "+%Y-%m-%d")
DAY_EN=$(LANG=C date "+%A")
DAY_JP=$(LANG=C date "+%A" | sed 's/Monday/月曜日/;s/Tuesday/火曜日/;s/Wednesday/水曜日/;s/Thursday/木曜日/;s/Friday/金曜日/;s/Saturday/土曜日/;s/Sunday/日曜日/')
TIME=$(date "+%H:%M")

cat <<EOF
[Session DateTime - JST]
Date: ${DATE} (${DAY_JP}/${DAY_EN})
Time: ${TIME}
EOF

