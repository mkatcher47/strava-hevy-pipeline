# Use Python 3.11 slim image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    cron \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (for better caching)
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Create data directory
RUN mkdir -p /app/data

# Make scripts executable
RUN chmod +x *.py

# Set up cron for nightly Strava data collection
RUN echo "0 2 * * * cd /app && python strava.py >> /app/data/cron.log 2>&1" | crontab -

# Start cron and keep container running
CMD ["sh", "-c", "cron && tail -f /dev/null"]
