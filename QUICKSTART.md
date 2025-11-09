# Quick Start Guide

## Installation

```bash
# Install the package
pip install -e .

# Or just install dependencies
pip install -r requirements.txt
```

## Basic Usage

### 1. Enqueue a Job

```bash
queuectl enqueue '{"id":"job1","command":"echo Hello World"}'
```

### 2. Start Workers

```bash
# Start 1 worker
queuectl worker start --count 1

# Or start 3 workers for parallel processing
queuectl worker start --count 3
```

### 3. Check Status

```bash
queuectl status
```

### 4. List Jobs

```bash
# List pending jobs
queuectl list --state pending

# List completed jobs
queuectl list --state completed

# List dead jobs (DLQ)
queuectl list --state dead
```

### 5. Stop Workers

```bash
queuectl worker stop
```

## Testing

Run the test script to validate functionality:

```bash
python test_queue.py
```

## Example Workflow

```bash
# 1. Enqueue some jobs
queuectl enqueue '{"id":"job1","command":"echo Hello"}'
queuectl enqueue '{"id":"job2","command":"echo World"}'
queuectl enqueue '{"id":"job3","command":"sleep 2"}'

# 2. Start workers
queuectl worker start --count 2

# 3. Wait a bit, then check status
queuectl status

# 4. List completed jobs
queuectl list --state completed

# 5. Stop workers when done
queuectl worker stop
```

## Configuration

```bash
# Set max retries
queuectl config set max-retries 5

# Set backoff base (for exponential backoff)
queuectl config set backoff-base 3

# Get config value
queuectl config get max-retries
```

## Dead Letter Queue

```bash
# List all dead jobs
queuectl dlq list

# Retry a job from DLQ
queuectl dlq retry job1
```

## Troubleshooting

### Workers not starting
- Make sure you've installed the package: `pip install -e .`
- Check if `queuectl` command is available: `queuectl --version`

### Jobs stuck in processing
- This can happen if a worker was killed while processing
- You can manually reset the job state in the database or restart workers

### Database locked errors
- SQLite uses WAL mode for better concurrency
- If issues persist, stop all workers and restart


