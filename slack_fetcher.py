#!/usr/bin/env python3
"""Slack 채널 메시지 추출기 - 지정된 시간 범위의 모든 채널 대화를 JSON으로 저장"""

import json
import os
import sys
import urllib.request
import urllib.parse
from datetime import datetime


def load_config(config_path="config.json"):
    """설정 파일 로드"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(script_dir, config_path)
    with open(path, "r") as f:
        return json.load(f)


def load_token(config=None):
    """설정에서 Slack Bot Token 로드"""
    if config:
        return config["slack_token"]
    return load_config()["slack_token"]


def slack_api(endpoint, token, params=None):
    url = f"https://slack.com/api/{endpoint}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode())
    if not data.get("ok"):
        print(f"  API 오류 ({endpoint}): {data.get('error')}")
    return data


def get_joined_channels(token):
    """봇이 참여중인 모든 채널 목록 조회"""
    channels = []
    cursor = None
    while True:
        params = {"types": "public_channel,private_channel", "limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_api("conversations.list", token, params)
        if not data.get("ok"):
            break
        for ch in data.get("channels", []):
            if ch.get("is_member"):
                channels.append({"id": ch["id"], "name": ch["name"], "is_private": ch.get("is_private", False)})
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return channels


def get_user_name(token, user_id, user_cache):
    """사용자 ID를 이름으로 변환 (캐시 사용)"""
    if user_id in user_cache:
        return user_cache[user_id]
    data = slack_api("users.info", token, {"user": user_id})
    if data.get("ok"):
        user = data["user"]
        name = user.get("real_name") or user.get("name") or user_id
        user_cache[user_id] = name
        return name
    user_cache[user_id] = user_id
    return user_id


def fetch_messages(token, channel_id, oldest_ts, latest_ts):
    """특정 채널의 시간 범위 내 메시지 조회 (페이지네이션 포함)"""
    messages = []
    cursor = None
    while True:
        params = {
            "channel": channel_id,
            "oldest": oldest_ts,
            "latest": latest_ts,
            "limit": 200,
            "inclusive": "true",
        }
        if cursor:
            params["cursor"] = cursor
        data = slack_api("conversations.history", token, params)
        if not data.get("ok"):
            break
        messages.extend(data.get("messages", []))
        if not data.get("has_more"):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    messages.sort(key=lambda m: float(m.get("ts", 0)))
    return messages


def fetch_old_threads_with_recent_replies(token, channel_id, oldest_ts, latest_ts):
    """시간 범위 이전에 작성된 원본 메시지 중, 범위 내에 답글이 달린 스레드를 찾는다.

    전략: 범위 시작 기준 최근 7일간의 메시지를 조회하여,
    latest_reply가 범위 내에 있는 스레드를 찾는다.
    """
    oldest_f = float(oldest_ts)
    latest_f = float(latest_ts)
    search_oldest = str(oldest_f - 7 * 86400)

    old_threads = []
    cursor = None
    while True:
        params = {
            "channel": channel_id,
            "oldest": search_oldest,
            "latest": oldest_ts,
            "limit": 200,
        }
        if cursor:
            params["cursor"] = cursor
        data = slack_api("conversations.history", token, params)
        if not data.get("ok"):
            break
        for msg in data.get("messages", []):
            latest_reply = msg.get("latest_reply")
            if msg.get("reply_count", 0) > 0 and latest_reply:
                reply_ts = float(latest_reply)
                if reply_ts >= oldest_f and reply_ts <= latest_f:
                    old_threads.append(msg)
        if not data.get("has_more"):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return old_threads


def fetch_replies(token, channel_id, thread_ts, oldest_ts=None, latest_ts=None):
    """스레드 답글 조회. oldest_ts/latest_ts가 주어지면 해당 범위의 답글만 반환."""
    replies = []
    cursor = None
    while True:
        params = {"channel": channel_id, "ts": thread_ts, "limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_api("conversations.replies", token, params)
        if not data.get("ok"):
            break
        for msg in data.get("messages", []):
            if msg.get("ts") == thread_ts:
                continue
            if oldest_ts and latest_ts:
                msg_ts = float(msg.get("ts", 0))
                if msg_ts < float(oldest_ts) or msg_ts > float(latest_ts):
                    continue
            replies.append(msg)
        if not data.get("has_more"):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return replies


def process_message(msg, token, user_cache):
    """메시지를 정리된 딕셔너리로 변환"""
    ts_raw = msg.get("ts", "0")
    ts = float(ts_raw)
    dt = datetime.fromtimestamp(ts)
    user_id = msg.get("user", msg.get("bot_id", "unknown"))
    result = {
        "ts": ts_raw,
        "time": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "user_id": user_id,
        "user_name": get_user_name(token, user_id, user_cache),
        "text": msg.get("text", ""),
    }
    if msg.get("reactions"):
        result["reactions"] = [
            {"name": r["name"], "users": r.get("users", []), "count": r.get("count", 0)}
            for r in msg["reactions"]
        ]
    if msg.get("files"):
        result["files"] = [{"name": f.get("name", ""), "url": f.get("url_private", "")} for f in msg["files"]]
    if msg.get("attachments"):
        result["attachments"] = [{"title": a.get("title", ""), "text": a.get("text", "")} for a in msg["attachments"]]
    return result


def main():
    if len(sys.argv) != 3:
        print("사용법: python3 slack_fetcher.py <시작시간> <종료시간>")
        print("예시:   python3 slack_fetcher.py '2026-03-11 09:00' '2026-03-11 12:00'")
        sys.exit(1)

    start_str = sys.argv[1]
    end_str = sys.argv[2]

    start_dt = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(end_str, "%Y-%m-%d %H:%M")
    oldest_ts = str(start_dt.timestamp())
    latest_ts = str(end_dt.timestamp())

    print(f"조회 범위: {start_str} ~ {end_str}")

    config = load_config()
    token = config["slack_token"]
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
            replies = fetch_replies(token, ch_id, msg["ts"], oldest_ts, latest_ts)
            if replies:
                pm = process_message(msg, token, user_cache)
                pm["is_older_thread"] = True
                pm["replies"] = [process_message(r, token, user_cache) for r in replies]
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

    print(f"\n총 {total_messages}건 메시지 저장 완료: {filename}")


if __name__ == "__main__":
    main()
