#!/usr/bin/env python3
"""
Bronze Tier File System Watcher
Monitors Inbox folder and processes new files into Needs_Action workflow.
"""

import os
import sys
import time
import shutil
import signal
import logging
from datetime import datetime
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


class BronzeTierWatcher(FileSystemEventHandler):
    """Handles file system events for Bronze Tier inbox monitoring."""

    def __init__(self, inbox_path, needs_action_path, logger):
        self.inbox_path = Path(inbox_path)
        self.needs_action_path = Path(needs_action_path)
        self.logger = logger
        self.processed_files = set()

    def on_created(self, event):
        """Handle new file creation events."""
        if event.is_directory:
            return

        file_path = Path(event.src_path)

        # Skip hidden files and metadata files
        if file_path.name.startswith('.') or file_path.name.endswith('_metadata.md'):
            return

        # Skip if already processed
        if str(file_path) in self.processed_files:
            return

        try:
            self.logger.info(f"Detected new file: {file_path.name}")
            self.process_file(file_path)
            self.processed_files.add(str(file_path))

        except Exception as e:
            self.logger.error(f"Error processing {file_path.name}: {str(e)}", exc_info=True)

    def process_file(self, file_path):
        """Process and move file to Needs_Action with metadata."""
        # Wait for file to be fully written (handle partial writes)
        time.sleep(0.5)

        if not file_path.exists():
            self.logger.warning(f"File disappeared before processing: {file_path.name}")
            return

        # Check file is readable and not being written
        try:
            file_size = file_path.stat().st_size
            time.sleep(0.2)
            if file_path.stat().st_size != file_size:
                self.logger.info(f"File still being written, waiting: {file_path.name}")
                time.sleep(1)
        except Exception as e:
            self.logger.error(f"Cannot access file: {file_path.name} - {str(e)}")
            return

        # Generate unique destination filename if needed
        dest_file = self.needs_action_path / file_path.name
        counter = 1
        while dest_file.exists():
            stem = file_path.stem
            suffix = file_path.suffix
            dest_file = self.needs_action_path / f"{stem}_{counter}{suffix}"
            counter += 1

        try:
            # Copy file to Needs_Action
            shutil.copy2(file_path, dest_file)
            self.logger.info(f"Copied to Needs_Action: {dest_file.name}")

            # Create metadata file
            self.create_metadata(file_path, dest_file)

            # Remove from inbox after successful processing
            file_path.unlink()
            self.logger.info(f"Removed from Inbox: {file_path.name}")

        except PermissionError as e:
            self.logger.error(f"Permission denied: {file_path.name} - {str(e)}")
        except OSError as e:
            self.logger.error(f"OS error processing {file_path.name}: {str(e)}")
        except Exception as e:
            self.logger.error(f"Unexpected error: {file_path.name} - {str(e)}", exc_info=True)

    def create_metadata(self, original_path, dest_path):
        """Create metadata markdown file for processed file."""
        timestamp = datetime.now().isoformat()
        file_size = dest_path.stat().st_size

        metadata_content = f"""---
type: inbox_item
priority: normal
status: pending
created: {timestamp}
source: inbox
original_name: {original_path.name}
file_size: {file_size} bytes
---

## File Information

**Original Filename:** {original_path.name}
**Received:** {timestamp}
**Size:** {file_size:,} bytes
**Location:** {dest_path.name}

## Required Action

Review and process this file according to Bronze Tier protocols.

## Processing Notes

- File automatically transferred from Inbox
- Awaiting manual review and classification
"""

        metadata_file = dest_path.parent / f"{dest_path.stem}_metadata.md"
        try:
            metadata_file.write_text(metadata_content, encoding='utf-8')
            self.logger.info(f"Created metadata: {metadata_file.name}")
        except Exception as e:
            self.logger.error(f"Failed to create metadata for {dest_path.name}: {str(e)}")


class WatcherService:
    """Main watcher service with graceful shutdown handling."""

    def __init__(self, vault_path):
        self.vault_path = Path(vault_path)
        self.inbox_path = self.vault_path / "Inbox"
        self.needs_action_path = self.vault_path / "Needs_Action"
        self.logs_path = self.vault_path / "Logs"
        self.running = True
        self.observer = None

        # Setup logging
        self.setup_logging()

        # Setup signal handlers
        signal.signal(signal.SIGINT, self.shutdown_handler)
        signal.signal(signal.SIGTERM, self.shutdown_handler)

    def setup_logging(self):
        """Configure logging to file and console."""
        self.logs_path.mkdir(exist_ok=True)
        log_file = self.logs_path / "watcher.log"

        # Configure logger
        self.logger = logging.getLogger('BronzeTierWatcher')
        self.logger.setLevel(logging.INFO)

        # File handler
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)

        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter('%(levelname)s: %(message)s')
        console_handler.setFormatter(console_formatter)

        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)

    def shutdown_handler(self, signum, frame):
        """Handle shutdown signals gracefully."""
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.running = False
        if self.observer:
            self.observer.stop()

    def start(self):
        """Start the watcher service."""
        try:
            # Ensure required directories exist
            self.inbox_path.mkdir(exist_ok=True)
            self.needs_action_path.mkdir(exist_ok=True)

            self.logger.info("=" * 60)
            self.logger.info("Bronze Tier Inbox Watcher Starting")
            self.logger.info(f"Monitoring: {self.inbox_path}")
            self.logger.info(f"Target: {self.needs_action_path}")
            self.logger.info("=" * 60)

            # Create event handler and observer
            event_handler = BronzeTierWatcher(
                self.inbox_path,
                self.needs_action_path,
                self.logger
            )

            self.observer = Observer()
            self.observer.schedule(event_handler, str(self.inbox_path), recursive=False)
            self.observer.start()

            self.logger.info("Watcher active. Press Ctrl+C to stop.")

            # Main loop
            while self.running:
                time.sleep(1)

            # Cleanup
            self.observer.join(timeout=5)
            self.logger.info("Watcher stopped gracefully.")

        except KeyboardInterrupt:
            self.logger.info("Keyboard interrupt received.")
        except Exception as e:
            self.logger.error(f"Fatal error: {str(e)}", exc_info=True)
            return 1

        return 0


def main():
    """Entry point for the watcher service."""
    # Determine vault path
    script_dir = Path(__file__).parent
    vault_path = script_dir

    # Verify we're in the correct directory
    if not (vault_path / "Dashboard.md").exists():
        print("ERROR: Must run from AI_Employee_Vault directory")
        print(f"Current location: {vault_path}")
        return 1

    # Start service
    service = WatcherService(vault_path)
    return service.start()


if __name__ == "__main__":
    sys.exit(main())
