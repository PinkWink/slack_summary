# Development History

## Day 1 — Initial Development (2026-03-14)

### 1. Slack Channel Access Verification
- Connected to the Slack workspace via Bot Token
- Queried channel list using `conversations.list` API
- Initially found 8 channels (2 joined), then after adding bot to more channels, confirmed 25 channels (19 joined, 6 not joined)

### 2. Message Fetcher Script (`slack_fetcher.py`)
- Built a Python script to extract all messages from joined channels within a specified time range
- Key features:
  - Automatic discovery of all joined channels
  - Message extraction with pagination support
  - Thread reply inclusion via `conversations.replies`
  - User ID to real name resolution with caching
  - Attachment and reaction data included
  - Output saved as JSON with timestamp-based filenames
- Test run: Extracted 24 messages from 9 channels for 2026-03-11 00:00~12:00

### 3. Old Thread Reply Detection Fix
- **Problem:** Messages posted before the time range but with new replies within the range were being missed
- **Solution:** Added `fetch_old_threads_with_recent_replies()` function that scans messages up to 7 days before the range start, checking if `latest_reply` falls within the target range
- Added time-range filtering option to `fetch_replies()`

### 4. Summary Reporter Script (`slack_reporter.py`)
- Built a report generation and DM delivery script that imports from `slack_fetcher.py`
- Key features:
  - Slack deep links for each message (click to jump directly to the message)
  - Detection of user's reply and emoji reaction status per message
  - Classification into "unresponded" vs "responded" messages
  - Automatic DM delivery to the specified user (with long message splitting)
  - Local saving as both JSON and text report files
- Test run: 22 messages collected, 17 unresponded, 1 responded

### 5. Old Thread Reaction Check Bug Fix
- **Problem:** For older threads, only replies within the time range were checked for user response, missing responses made outside the range
- **Solution:** Fetch all replies (`all_replies`) for older threads to accurately check whether the user has responded at any point
- Both `check_user_replied()` and `check_user_reacted()` updated to use `all_replies` when available

### 6. Afternoon Report Test
- Tested 2026-03-12 12:00~23:59 range
- Result: 20 messages from 7 channels (including 5 older thread entries), 6 unresponded, 10 responded

### 7. Cron Automation Setup
- Created `slack_cron.sh` wrapper script with morning/evening modes
  - **morning**: Reports 00:00~13:00, runs at 13:01 daily
  - **evening**: Reports 13:01~23:59 (previous day), runs at 00:01 daily
- Registered in crontab for automatic execution
- Confirmed crontab survives system reboots (missed schedules during downtime are skipped)

### 8. Public Distribution Package (`git_pub/`)
- Created sanitized distribution-ready code in `git_pub/` folder
- Replaced hardcoded credentials with `config.json` configuration file
- Created `config.example.json` template for users to fill in their own credentials
- Created `README.md` with installation guide, setup instructions, and usage examples
- Created `architecture.html` with system architecture diagrams

---

## Day 2 — Report Filtering Enhancement (2026-03-16)

### 9. Report: Show Only Unresponded Messages
- **Change:** Modified `build_report()` to exclude messages the user has already responded to or reacted to
- Previously, the report showed both "unresponded" and "responded" sections with full details
- Now, responded messages are only counted (summary line: "Responded: N (excluded)"), not listed in detail
- Only unresponded messages are shown with full details (author, text preview, deep link)
- Reduces noise and focuses the report on actionable items

### 10. Documentation and Distribution Update
- Updated `history.html` with Day 2 changes
- Updated `architecture.html` to reflect the new reporting behavior
- Updated `git_pub/slack_reporter.py` to match latest source code
- Created `git_pub/history.md` (this file) — English development history
- Rewrote `git_pub/README.md` in English
