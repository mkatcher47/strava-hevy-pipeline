#!/bin/bash
# Strava Daily Sync Script

# Change to project directory
cd /home/matthew/projects/ai-coach

# Log file
LOG_FILE="/home/matthew/logs/strava-sync.log"
mkdir -p /home/matthew/logs

# Timestamp
echo "========================================" >> "$LOG_FILE"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting Strava sync..." >> "$LOG_FILE"

# Run the Python script
/home/matthew/projects/ai-coach/venv/bin/python src/strava_sync.py >> "$LOG_FILE" 2>&1

# Check exit status
if [ $? -eq 0 ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ✓ Sync completed successfully" >> "$LOG_FILE"
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ✗ Sync failed!" >> "$LOG_FILE"
fi

echo "" >> "$LOG_FILE"