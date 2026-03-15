#!/usr/bin/env python3
"""Slack 요약 보고서 생성 및 DM 발송 - slack_fetcher.py를 활용"""

import json
import os
import sys
import urllib.request
import urllib.parse
from datetime import datetime

from slack_fetcher import (
    load_config,
    slack_api,
    get_joined_channels,
    get_user_name,
    fetch_messages,
    fetch_old_threads_with_recent_replies,
    fetch_replies,
    process_message,
)

# config.json에서 설정 로드
_config = load_config()
WORKSPACE_DOMAIN = _config["workspace_domain"]
REPORT_USER_ID = _config["report_user_id"]
REPORT_DM_CHANNEL = _config["report_dm_channel"]


def make_slack_link(channel_id, ts):
    """메시지의 Slack 딥링크 생성"""
    ts_link = ts.replace(".", "")
    return f"https://{WORKSPACE_DOMAIN}/archives/{channel_id}/p{ts_link}"


def check_user_replied(msg):
    """지정 사용자가 스레드에 답글을 달았는지 확인 (이전 스레드는 전체 답글로 확인)"""
    replies_to_check = msg.get("all_replies", msg.get("replies", []))
    for reply in replies_to_check:
        if reply.get("user_id") == REPORT_USER_ID:
            return True
    return False


def check_user_reacted(msg):
    """지정 사용자가 이모티콘 반응을 했는지 확인 (원본 메시지 + 답글의 reactions 모두 확인)"""
    for reaction in msg.get("reactions", []):
        if REPORT_USER_ID in reaction.get("users", []):
            return True
    replies_to_check = msg.get("all_replies", msg.get("replies", []))
    for reply in replies_to_check:
        for reaction in reply.get("reactions", []):
            if REPORT_USER_ID in reaction.get("users", []):
                return True
    return False


def send_slack_message(token, channel, text):
    """Slack 메시지 전송 (긴 메시지는 분할)"""
    MAX_LEN = 3900
    chunks = []
    lines = text.split("\n")
    current = ""
    for line in lines:
        if len(current) + len(line) + 1 > MAX_LEN:
            chunks.append(current)
            current = line
        else:
            current = current + "\n" + line if current else line
    if current:
        chunks.append(current)

    for chunk in chunks:
        data = json.dumps({"channel": channel, "text": chunk, "mrkdwn": True}).encode()
        req = urllib.request.Request(
            "https://slack.com/api/chat.postMessage",
            data=data,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
        )
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read().decode())
            if not result.get("ok"):
                print(f"  메시지 전송 오류: {result.get('error')}")


def truncate(text, max_len=80):
    """텍스트를 지정 길이로 자르기"""
    text = text.replace("\n", " ").strip()
    if len(text) > max_len:
        return text[:max_len] + "..."
    return text


def build_report(all_data, token, user_cache):
    """수집된 데이터를 분석하여 보고서 생성"""
    start = all_data["fetch_info"]["start"]
    end = all_data["fetch_info"]["end"]

    not_responded_items = []  # Messages user hasn't responded to
    responded_count = 0  # Count of responded messages (excluded from report)

    for ch_name, ch_data in all_data["channels"].items():
        channel_id = ch_data["channel_id"]
        for msg in ch_data["messages"]:
            if msg.get("user_id") == REPORT_USER_ID:
                continue

            replied = check_user_replied(msg)
            reacted = check_user_reacted(msg)

            if replied or reacted:
                responded_count += 1
                continue

            link = make_slack_link(channel_id, msg["ts"])
            is_older = msg.get("is_older_thread", False)

            not_responded_items.append({
                "channel": ch_name,
                "user": msg["user_name"],
                "time": msg["time"],
                "text": msg["text"],
                "link": link,
                "is_older_thread": is_older,
                "reply_count": len(msg.get("replies", [])),
            })

    # Build report (only unresponded messages)
    report_lines = []
    report_lines.append(f":clipboard: *Slack 요약 보고서*")
    report_lines.append(f"*기간:* {start} ~ {end}")
    report_lines.append(f"*채널:* {len(all_data['channels'])}개 | *총 메시지:* {all_data['fetch_info']['total_messages']}건")
    report_lines.append(f"*응답 완료:* {responded_count}건 (제외됨) | *미응답:* {len(not_responded_items)}건")
    report_lines.append("")

    if not_responded_items:
        report_lines.append("=" * 40)
        report_lines.append(f":rotating_light: *미응답 메시지 ({len(not_responded_items)}건)* - 답글/이모지 반응 없음")
        report_lines.append("=" * 40)

        by_channel = {}
        for item in not_responded_items:
            by_channel.setdefault(item["channel"], []).append(item)

        for ch_name, items in by_channel.items():
            report_lines.append(f"\n:pushpin: *#{ch_name}* ({len(items)}건)")
            for item in items:
                older_tag = " [이전글 스레드]" if item["is_older_thread"] else ""
                report_lines.append(
                    f"  > *{item['user']}* ({item['time']}){older_tag}\n"
                    f"  > {truncate(item['text'])}\n"
                    f"  > <{item['link']}|:link: 바로가기>"
                )
    else:
        report_lines.append("  모든 메시지에 응답 완료! :tada:")

    return "\n".join(report_lines)


def main():
    if len(sys.argv) != 3:
        print("사용법: python3 slack_reporter.py <시작시간> <종료시간>")
        print("예시:   python3 slack_reporter.py '2026-03-12 00:00' '2026-03-12 12:00'")
        sys.exit(1)

    start_str = sys.argv[1]
    end_str = sys.argv[2]

    start_dt = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(end_str, "%Y-%m-%d %H:%M")
    oldest_ts = str(start_dt.timestamp())
    latest_ts = str(end_dt.timestamp())

    print(f"조회 범위: {start_str} ~ {end_str}")

    token = _config["slack_token"]
    user_cache = {}

    channels = get_joined_channels(token)
    print(f"참여중인 채널: {len(channels)}개")

    all_data = {
        "fetch_info": {
            "start": start_str,
            "end": end_str,
            "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_channels": len(channels),
        },
        "channels": {},
    }

    total_messages = 0

    for ch in channels:
        ch_name = ch["name"]
        ch_id = ch["id"]
        print(f"  [{ch_name}] 조회중...", end=" ", flush=True)

        messages = fetch_messages(token, ch_id, oldest_ts, latest_ts)

        processed = []
        for msg in messages:
            pm = process_message(msg, token, user_cache)
            if msg.get("reply_count", 0) > 0:
                replies = fetch_replies(token, ch_id, msg["ts"])
                pm["replies"] = [process_message(r, token, user_cache) for r in replies]
            processed.append(pm)

        old_threads = fetch_old_threads_with_recent_replies(token, ch_id, oldest_ts, latest_ts)
        old_thread_count = 0
        for msg in old_threads:
            replies_in_range = fetch_replies(token, ch_id, msg["ts"], oldest_ts, latest_ts)
            if replies_in_range:
                pm = process_message(msg, token, user_cache)
                pm["is_older_thread"] = True
                pm["replies"] = [process_message(r, token, user_cache) for r in replies_in_range]
                all_replies = fetch_replies(token, ch_id, msg["ts"])
                pm["all_replies"] = [process_message(r, token, user_cache) for r in all_replies]
                processed.append(pm)
                old_thread_count += 1

        if not processed:
            print("메시지 없음")
            continue

        processed.sort(key=lambda m: m["time"])

        all_data["channels"][ch_name] = {
            "channel_id": ch_id,
            "is_private": ch["is_private"],
            "message_count": len(processed),
            "messages": processed,
        }
        total_messages += len(processed)
        suffix = f" (이전글 스레드 {old_thread_count}건 포함)" if old_thread_count else ""
        print(f"{len(processed)}건{suffix}")

    all_data["fetch_info"]["total_messages"] = total_messages

    fname_start = start_dt.strftime("%Y%m%d_%H%M")
    fname_end = end_dt.strftime("%Y%m%d_%H%M")
    filename = f"slack_{fname_start}_to_{fname_end}.json"
    script_dir = os.path.dirname(os.path.abspath(__file__))
    filepath = os.path.join(script_dir, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
    print(f"\nJSON 저장: {filename}")

    print("\n보고서 생성중...")
    report = build_report(all_data, token, user_cache)

    print("DM 발송중...")
    send_slack_message(token, REPORT_DM_CHANNEL, report)
    print("발송 완료!")

    report_file = f"report_{fname_start}_to_{fname_end}.txt"
    report_path = os.path.join(script_dir, report_file)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"보고서 저장: {report_file}")


if __name__ == "__main__":
    main()
