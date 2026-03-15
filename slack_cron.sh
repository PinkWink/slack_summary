#!/bin/bash
# Slack 자동 보고 크론 스크립트
# 사용법: slack_cron.sh morning | evening

# === 이 경로를 자신의 설치 경로로 변경하세요 ===
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

case "$1" in
    morning)
        # 오전 보고: 당일 00:00 ~ 13:00
        START=$(date +"%Y-%m-%d 00:00")
        END=$(date +"%Y-%m-%d 13:00")
        ;;
    evening)
        # 오후 보고: 전날 13:01 ~ 23:59
        START=$(date -d "yesterday" +"%Y-%m-%d 13:01")
        END=$(date -d "yesterday" +"%Y-%m-%d 23:59")
        ;;
    *)
        echo "사용법: $0 morning|evening"
        exit 1
        ;;
esac

echo "[$(date)] $1 보고 시작: $START ~ $END" >> "$SCRIPT_DIR/slack_cron.log"
/usr/bin/python3 "$SCRIPT_DIR/slack_reporter.py" "$START" "$END" >> "$SCRIPT_DIR/slack_cron.log" 2>&1
echo "[$(date)] $1 보고 완료" >> "$SCRIPT_DIR/slack_cron.log"
echo "---" >> "$SCRIPT_DIR/slack_cron.log"
