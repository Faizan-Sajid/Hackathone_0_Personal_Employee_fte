# Inbox Watcher - Quick Start

## Installation

```bash
pip install -r requirements.txt
```

## Usage

Start the watcher from the vault directory:

```bash
python inbox_watcher.py
```

The watcher will:
- Monitor the `Inbox/` folder continuously
- Automatically process new files into `Needs_Action/`
- Create metadata files for tracking
- Log all activity to `Logs/watcher.log`

## Stopping the Watcher

Press `Ctrl+C` for graceful shutdown.

## How It Works

1. Drop any file into `Inbox/`
2. Watcher detects the new file
3. File is copied to `Needs_Action/`
4. Metadata markdown file is created
5. Original file is removed from `Inbox/`

## Bronze Tier Compliance

✓ Local operations only
✓ No external APIs
✓ No network calls
✓ Full audit logging
✓ Exception handling
✓ Graceful shutdown

## Logs

All activity is logged to: `Logs/watcher.log`
