# Slack Auto Reporter

Automatically collects messages from all joined Slack channels and sends a summary report via DM — highlighting only the messages you haven't responded to.

> Designed for always-on environments like Raspberry Pi, running on cron with zero external dependencies (Python standard library only).

---

## Features

- Collects messages from **all joined channels** within a specified time range
- Detects **new replies on older threads** (scans up to 7 days back)
- Resolves user IDs to **real names** (with caching)
- Checks each message for your **reply or emoji reaction**
- **Reports only unresponded messages** — responded ones are summarized as a count
- Includes **deep links** to each message (click to jump directly in Slack)
- **Auto-delivers via Slack DM** (long messages are split automatically)
- Saves locally as JSON + text report files

---

## Architecture

```
+--------------+
|   crontab    |  Runs daily at 13:01 / 00:01
+------+-------+
       |
+------v-------+     +---------------+
|slack_cron.sh |---->| config.json   |
+------+-------+     +---------------+
       |
+------v-----------+
|slack_reporter.py |  Report generation & DM delivery
+------+-----------+
       | import
+------v-----------+     +-----------+
|slack_fetcher.py  |<--->| Slack API |
+------+-----------+     +-----------+
       |
+------+---+  +---------+  +----------+
| JSON file|  |Report txt|  | Slack DM |
+----------+  +----------+  +----------+
```

---

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/slack-auto-reporter.git
cd slack-auto-reporter
```

### 2. Create a Slack Bot and Get Token

1. Go to [Slack API](https://api.slack.com/apps) and create a new app
2. Under **OAuth & Permissions**, add these Bot Token Scopes:
   - `channels:history` — Read public channel messages
   - `channels:read` — List public channels
   - `groups:history` — Read private channel messages
   - `groups:read` — List private channels
   - `chat:write` — Send DM messages
   - `reactions:read` — Read emoji reactions
   - `users:read` — Look up user info
3. Install the app to your workspace
4. Copy the **Bot User OAuth Token** (`xoxb-...`)

### 3. Create the Configuration File

```bash
cp config.example.json config.json
```

Edit `config.json` with your own information:

```json
{
    "slack_token": "xoxb-YOUR-BOT-TOKEN-HERE",
    "workspace_domain": "your-workspace.slack.com",
    "report_user_id": "UXXXXXXXXXX",
    "report_dm_channel": "DXXXXXXXXXX",
    "script_dir": "/home/your-user/slack-auto-reporter"
}
```

#### How to Find These Values

| Field | How to Find |
|-------|-------------|
| `slack_token` | Slack App Settings > OAuth & Permissions > Bot User OAuth Token |
| `workspace_domain` | Your Slack workspace URL (e.g., `myteam.slack.com`) |
| `report_user_id` | In Slack, click your profile > three-dot menu > "Copy member ID" |
| `report_dm_channel` | Use the command below |

```bash
# Find your DM channel ID (replace YOUR_USER_ID and YOUR_TOKEN)
curl -s "https://slack.com/api/conversations.open" \
  -H "Authorization: Bearer xoxb-YOUR-TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"users":"YOUR_USER_ID"}' | python3 -m json.tool
```

### 4. Invite the Bot to Channels

Invite the bot to every channel you want to monitor:
- In each channel, type `/invite @your-bot-name`

### 5. Test Run

```bash
# Test message collection only
python3 slack_fetcher.py '2026-03-11 09:00' '2026-03-11 18:00'

# Test report generation + DM delivery
python3 slack_reporter.py '2026-03-11 09:00' '2026-03-11 18:00'
```

### 6. Set Up Cron for Automatic Execution

```bash
# Grant execute permission
chmod +x slack_cron.sh

# Edit crontab
crontab -e
```

Add these two lines (update the path to match your installation):

```cron
# Morning report (00:00~13:00) — runs at 13:01
1 13 * * * /home/your-user/slack-auto-reporter/slack_cron.sh morning

# Evening report (13:01~23:59) — runs at 00:01 next day
1 0 * * * /home/your-user/slack-auto-reporter/slack_cron.sh evening
```

---

## Usage

### Manual Execution

```bash
# Collect messages for a specific time range (saves JSON)
python3 slack_fetcher.py '2026-03-11 09:00' '2026-03-11 18:00'

# Generate report + send DM
python3 slack_reporter.py '2026-03-11 09:00' '2026-03-11 18:00'
```

### Automatic Execution

Once cron is configured, reports are automatically delivered via DM twice a day.

### Check Logs

```bash
tail -f slack_cron.log
```

---

## Report Example

```
:clipboard: Slack Summary Report
Period: 2026-03-12 00:00 ~ 2026-03-12 13:00
Channels: 6 | Total messages: 22
Responded: 10 (excluded) | Unresponded: 5

========================================
:rotating_light: Unresponded Messages (5) - No reply/emoji reaction
========================================

:pushpin: #project-channel (2)
  > John Doe (09:30:15)
  > Please submit the report by Friday...
  > Link: click to open in Slack

:pushpin: #general (3)
  > Jane Smith (10:15:22)
  > Meeting time changed to 3pm...
  > Link: click to open in Slack
```

---

## File Structure

```
slack-auto-reporter/
├── slack_fetcher.py       # Message collection engine
├── slack_reporter.py      # Report generation & DM delivery
├── slack_cron.sh          # Cron wrapper script
├── config.example.json    # Configuration template
├── config.json            # Actual config (git-ignored)
├── .gitignore
├── history.md             # Development history
└── README.md
```

---

## Requirements

- Python 3.6+
- No external libraries needed (standard library only)
- Slack Bot Token (with required Bot Token Scopes)
- Linux/macOS (for cron scheduling)

---

## License

MIT
