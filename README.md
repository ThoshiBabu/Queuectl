# queuectl

A production-grade CLI-based background job queue system with worker processes, exponential backoff retries, Dead Letter Queue (DLQ), output logging, metrics, and web dashboard support.

## 🎥 Demo Video

**[ Watch the Complete Demo Video](https://drive.google.com/file/d/1F4VvKinXn0eNV6BhL8A1wNBy9CxoQtTV/view?usp=sharing)**

See QueueCTL in action! This video demonstrates all features including job enqueueing, worker management, dashboard monitoring, and more.

## Features

### Core Features
-  **Job Queue Management**: Enqueue, list, and manage background jobs
- **Multiple Workers**: Run multiple worker processes in parallel
-  **Automatic Retries**: Exponential backoff retry mechanism for failed jobs
-  **Dead Letter Queue**: Permanently failed jobs are moved to DLQ
-  **Persistent Storage**: SQLite database for job persistence across restarts
-  **Graceful Shutdown**: Workers finish current jobs before stopping
-  **Configuration Management**: Configurable retry count and backoff base
-  **Job Locking**: Prevents duplicate processing by multiple workers

### Advanced Features
-  **Job Timeout Handling**: Per-job timeout configuration
-  **Job Priority Queues**: Priority-based job processing (higher priority first)
-  **Scheduled/Delayed Jobs**: Schedule jobs to run at specific times
-  **Output Logging**: Capture and store stdout/stderr from job execution
-  **Metrics & Statistics**: Track execution time, success rates, and metrics
-  **Web Dashboard**: Real-time monitoring dashboard with REST API

## Installation

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)

### From Source

```bash
# Clone or download the project
cd FLm

# Install in development mode
pip install -e .

# Or install dependencies only
pip install -r requirements.txt
```

### Dependencies

- `click>=7.0` - CLI framework
- `flask>=2.0.0` - Web dashboard (optional, for dashboard feature)

## Setup Instructions

### Local Development Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd FLm
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Install the package:**
   ```bash
   pip install -e .
   ```

4. **Verify installation:**
   ```bash
   python -m queuectl --version
   ```

### Usage

After installation, you can use `queuectl` in two ways:

1. **Direct command** (if installed in PATH):
   ```bash
   queuectl --version
   ```

2. **Python module** (cross-platform, always works):
   ```bash
   python -m queuectl --version
   ```

**Note for Windows users**: When using JSON in PowerShell, you may need to escape quotes or use single quotes. Alternatively, use the Python module method which handles quotes better.

## Quick Start

### 1. Enqueue a Job

**Linux/Mac:**
```bash
queuectl enqueue '{"id":"job1","command":"echo Hello World"}'
```

**Windows (PowerShell):**
```bash
python -m queuectl enqueue '{\"id\":\"job1\",\"command\":\"echo Hello World\"}'
```

Or use the example script:
```bash
python example_usage.py
```

### 2. Start Workers

```bash
# Start 3 workers
queuectl worker start --count 3
# Or using module:
python -m queuectl worker start --count 3
```

### 3. Check Status

```bash
queuectl status
```

### 4. View Job Output

```bash
# View job output (stdout and stderr)
queuectl output job1
```

### 5. View Statistics

```bash
# View execution statistics
queuectl stats
```

### 6. Start Web Dashboard

```bash
# Start dashboard on default port 5000
queuectl dashboard

# Start on custom port
queuectl dashboard --port 8080

# Start on all interfaces
queuectl dashboard --host 0.0.0.0 --port 5000
```

Then open `http://localhost:5000` in your browser.

## CLI Commands

### Enqueue Jobs

```bash
queuectl enqueue '{"id":"job1","command":"echo hello"}'
queuectl enqueue '{"id":"job2","command":"sleep 5","priority":10,"timeout":10}'
queuectl enqueue '{"id":"job3","command":"echo delayed","run_at":"2025-11-10T10:00:00Z"}'
```

**Job JSON Format:**
- `id` (required): Unique job identifier
- `command` (required): Shell command to execute
- `max_retries` (optional): Maximum number of retries (default: 3)
- `priority` (optional): Job priority (higher number = higher priority, default: 0)
- `timeout` (optional): Job timeout in seconds (default: 3600)
- `run_at` (optional): Scheduled time (ISO format or timestamp, default: now)

### Worker Management

```bash
# Start workers
queuectl worker start --count 3

# Stop all workers gracefully
queuectl worker stop

# Run a single worker (for testing)
queuectl worker run
```

### Status and Listing

```bash
# Show queue status summary (includes stats)
queuectl status

# List jobs by state
queuectl list --state pending
queuectl list --state processing
queuectl list --state completed
queuectl list --state failed
queuectl list --state dead

# View job output
queuectl output <job_id>
```

### Statistics

```bash
# View execution statistics
queuectl stats
```

Shows:
- Jobs by state
- Execution time statistics (average, min, max)
- Success rate
- Recent metrics

### Dead Letter Queue

```bash
# List all DLQ jobs
queuectl dlq list

# Retry a job from DLQ
queuectl dlq retry job1
```

### Configuration

```bash
# Set maximum retries
queuectl config set max-retries 5

# Set backoff base (for exponential backoff: delay = base ^ attempts)
queuectl config set backoff-base 3

# Get configuration value
queuectl config get max-retries
```

### Web Dashboard

```bash
# Start dashboard
queuectl dashboard

# Start on custom port
queuectl dashboard --port 8080

# Start on all interfaces
queuectl dashboard --host 0.0.0.0 --port 5000
```

Dashboard features:
- Real-time queue status
- Job counts by state
- Execution statistics
- Recent jobs table
- Auto-refresh every 5 seconds
- REST API endpoints

## Usage Examples

### Example 1: Basic Job Execution

```bash
# Enqueue a job
queuectl enqueue '{"id":"test1","command":"echo Hello World"}'

# Start a worker
queuectl worker start --count 1

# Check status
queuectl status

# View job output
queuectl output test1

# List completed jobs
queuectl list --state completed
```

### Example 2: Failed Job with Retries

```bash
# Enqueue a job that will fail
queuectl enqueue '{"id":"fail1","command":"nonexistent-command","max_retries":3}'

# Start workers
queuectl worker start --count 1

# Wait a bit, then check status
queuectl status

# List failed jobs
queuectl list --state failed

# After max retries, check DLQ
queuectl dlq list

# Retry a job from DLQ
queuectl dlq retry fail1
```

### Example 3: Multiple Workers

```bash
# Enqueue multiple jobs
queuectl enqueue '{"id":"job1","command":"sleep 2"}'
queuectl enqueue '{"id":"job2","command":"sleep 2"}'
queuectl enqueue '{"id":"job3","command":"sleep 2"}'

# Start 3 workers
queuectl worker start --count 3

# Jobs will be processed in parallel
queuectl status
```

### Example 4: Priority Jobs

```bash
# Enqueue jobs with different priorities
queuectl enqueue '{"id":"low","command":"echo low","priority":1}'
queuectl enqueue '{"id":"high","command":"echo high","priority":10}'
queuectl enqueue '{"id":"medium","command":"echo medium","priority":5}'

# Higher priority jobs will be processed first
queuectl worker start --count 1
```

### Example 5: Scheduled Jobs

```bash
# Schedule a job for future execution
queuectl enqueue '{"id":"scheduled","command":"echo scheduled","run_at":"2025-11-10T10:00:00Z"}'

# Job will wait until scheduled time
queuectl list --state pending

# After scheduled time, job will be processed
queuectl worker start --count 1
```

### Example 6: Job with Timeout

```bash
# Enqueue a job with timeout
queuectl enqueue '{"id":"timeout_test","command":"sleep 10","timeout":2}'

# Job will timeout after 2 seconds
queuectl worker start --count 1

# Check failed jobs
queuectl list --state failed
```

### Example 7: View Statistics

```bash
# Process some jobs
queuectl enqueue '{"id":"job1","command":"echo test1"}'
queuectl enqueue '{"id":"job2","command":"echo test2"}'
queuectl worker start --count 1

# View statistics
queuectl stats
```

### Example 8: Web Dashboard

```bash
# Start dashboard
queuectl dashboard

# In browser, open http://localhost:5000
# Dashboard shows:
# - Job counts by state
# - Execution statistics
# - Recent jobs
# - Real-time updates
```

## Architecture Overview

### Job Lifecycle

Jobs go through the following states:

1. **pending**: Waiting to be picked up by a worker
2. **processing**: Currently being executed by a worker
3. **completed**: Successfully executed
4. **failed**: Failed execution, waiting for retry (with exponential backoff)
5. **dead**: Permanently failed (moved to DLQ after exhausting retries)

```
pending → processing → completed
                ↓
             failed → (retry with backoff) → dead (DLQ)
```

### Data Persistence

- **Storage**: SQLite database with WAL (Write-Ahead Logging) mode for better concurrency
- **Database File**: `queue.db` (created automatically in current directory)
- **Persistence**: All job data persists across restarts
- **Transactions**: All database operations use transactions for atomicity
- **Locking**: Atomic updates prevent race conditions and duplicate processing

### Worker Logic

- **Process-based**: Each worker runs in a separate process
- **Job Selection**: Workers select jobs based on priority, scheduled time, and creation time
- **Execution**: Jobs are executed using `subprocess.run()` with timeout support
- **Output Capture**: stdout and stderr are captured and stored
- **Metrics**: Execution time and metrics are recorded for each job
- **Graceful Shutdown**: Workers finish current jobs before stopping (SIGTERM/SIGINT)

### Components

#### Storage (`storage.py`)
- SQLite-based persistent job storage
- Transaction-based locking to prevent race conditions
- Job state management
- Metrics recording and statistics
- Configuration management

#### Worker (`worker.py`)
- Worker process implementation
- Job execution with timeout support
- Output capture (stdout/stderr)
- Execution time tracking
- Signal handling for graceful shutdown

#### WorkerManager (`worker_manager.py`)
- Multi-worker process management
- Process lifecycle management
- PID tracking and process monitoring
- Cross-platform process management (Windows/Linux/Mac)

#### ConfigManager (`config.py`)
- Configuration management
- Persistent configuration storage
- Configuration validation

#### CLI (`cli.py`)
- Command-line interface using Click
- User-friendly commands and help text
- Error handling and validation
- JSON parsing and validation

#### Dashboard (`dashboard.py`)
- Flask-based web dashboard
- Real-time monitoring
- REST API endpoints
- Auto-refresh functionality

### Database Schema

#### Jobs Table:
```sql
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    command TEXT NOT NULL,
    state TEXT NOT NULL,
    attempts INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    next_run REAL,
    run_at REAL,
    priority INTEGER DEFAULT 0,
    timeout INTEGER DEFAULT 3600,
    error_message TEXT,
    stdout TEXT,
    stderr TEXT,
    execution_time REAL,
    started_at REAL,
    completed_at REAL
);
```

#### Config Table:
```sql
CREATE TABLE config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
```

#### Metrics Table:
```sql
CREATE TABLE metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    timestamp REAL NOT NULL,
    job_id TEXT,
    UNIQUE(metric_name, timestamp, job_id)
);
```

### Retry Mechanism

Failed jobs are automatically retried with exponential backoff:

- **Delay Calculation**: `delay = base ^ attempts` seconds
- **Default Backoff Base**: 2
- **Example**: 
  - Attempt 1: 2^1 = 2 seconds
  - Attempt 2: 2^2 = 4 seconds
  - Attempt 3: 2^3 = 8 seconds

Jobs are moved to the Dead Letter Queue after `max_retries` attempts.

### Job Selection Logic

Jobs are selected in the following order:
1. State = 'pending'
2. `next_run <= now` (ready for retry if failed)
3. `run_at <= now` (scheduled time has passed)
4. **Priority DESC** (higher priority first)
5. `run_at ASC` (earlier scheduled time first)
6. `created_at ASC` (FIFO for same priority)

### Concurrency Control

- **Atomic Updates**: Jobs are claimed atomically using `UPDATE ... WHERE state='pending'`
- **Transaction Isolation**: SQLite WAL mode provides better concurrency
- **Retry Loop**: Workers retry job selection if another worker claimed the job
- **Lock-free**: No explicit locking needed due to atomic updates

## Assumptions & Trade-offs

### Design Decisions

1. **SQLite Database**
   - **Decision**: Use SQLite for persistent storage
   - **Rationale**: Simple, embedded, no separate server needed
   - **Trade-off**: Limited to single-machine deployment (SQLite limitation)
   - **Future**: Could migrate to PostgreSQL/MySQL for distributed deployment

2. **Process-based Workers**
   - **Decision**: Use separate processes for workers
   - **Rationale**: Better isolation, crash resilience, true parallelism
   - **Trade-off**: Higher memory footprint compared to threads
   - **Future**: Could add thread-based workers for lighter weight

3. **Exponential Backoff**
   - **Decision**: Use exponential backoff for retries
   - **Rationale**: Reduces load on failing systems, standard practice
   - **Trade-off**: Failed jobs take longer to retry
   - **Future**: Could add configurable backoff strategies

4. **Output Logging**
   - **Decision**: Store stdout/stderr in database
   - **Rationale**: Easy to query and view, no external log files
   - **Trade-off**: Database size grows with output, limited to 10KB per stream
   - **Future**: Could add log rotation or external log storage

5. **Web Dashboard**
   - **Decision**: Use Flask for web dashboard
   - **Rationale**: Simple, lightweight, easy to extend
   - **Trade-off**: Basic UI, no authentication
   - **Future**: Could add authentication, more advanced UI, WebSocket updates

6. **Job Timeout**
   - **Decision**: Per-job timeout configuration
   - **Rationale**: Flexible, allows different timeouts for different job types
   - **Trade-off**: Requires explicit configuration
   - **Future**: Could add default timeouts based on job type

7. **Priority Queues**
   - **Decision**: Integer-based priority system
   - **Rationale**: Simple, flexible, easy to understand
   - **Trade-off**: No priority classes or dynamic priority adjustment
   - **Future**: Could add priority classes or dynamic priority

8. **Scheduled Jobs**
   - **Decision**: Support scheduled/delayed jobs via `run_at`
   - **Rationale**: Flexible, supports both immediate and scheduled execution
   - **Trade-off**: No cron-like scheduling, no recurring jobs
   - **Future**: Could add cron-like scheduling, recurring jobs

### Simplifications

1. **No Authentication**: Dashboard and API have no authentication
2. **No Job Dependencies**: Jobs cannot depend on other jobs
3. **No Job Workflows**: No support for complex job workflows
4. **No Distributed Workers**: Workers must run on the same machine
5. **No Job Cancellation**: Jobs cannot be cancelled once started
6. **No Job Pausing**: Jobs cannot be paused/resumed
7. **No Job Notifications**: No notifications for job completion/failure
8. **No Job Tags/Labels**: Jobs cannot be tagged or labeled

### Limitations

1. **Single Machine**: SQLite limits deployment to single machine
2. **No High Availability**: No replication or failover support
3. **No Load Balancing**: No automatic load balancing across workers
4. **No Job Queues**: All jobs in single queue (no separate queues)
5. **No Job Priorities Beyond Integer**: No priority classes or dynamic priority
6. **No Job Scheduling Beyond `run_at`**: No cron-like scheduling
7. **No Job Dependencies**: Jobs cannot depend on other jobs
8. **No Job Workflows**: No support for complex job workflows

## Testing Instructions

### Quick Test

```bash
# Run the comprehensive test suite
python run_tests.py
```

This tests:
1. Basic job completion
2. Failed job retries with backoff
3. Multiple workers processing jobs
4. Invalid commands failing gracefully
5. Job data persistence across restarts

### Test New Features

```bash
# Test output logging, metrics, and dashboard
python test_all_new_features.py

# Test timeout, priority, and scheduled jobs
python test_new_features_simple.py
```

### Manual Testing

#### Test 1: Basic Job Execution
```bash
# Enqueue a job
python -m queuectl enqueue '{"id":"test1","command":"echo Hello"}'

# Start worker
python -m queuectl worker start --count 1

# Wait 2 seconds
sleep 2

# Stop worker
python -m queuectl worker stop

# Check status
python -m queuectl status

# View output
python -m queuectl output test1
```

#### Test 2: Failed Job with Retries
```bash
# Enqueue a failing job
python -m queuectl enqueue '{"id":"fail1","command":"nonexistent-cmd","max_retries":2}'

# Start worker
python -m queuectl worker start --count 1

# Wait 10 seconds
sleep 10

# Stop worker
python -m queuectl worker stop

# Check DLQ
python -m queuectl dlq list
```

#### Test 3: Priority Jobs
```bash
# Enqueue jobs with different priorities
python -m queuectl enqueue '{"id":"low","command":"echo low","priority":1}'
python -m queuectl enqueue '{"id":"high","command":"echo high","priority":10}'

# Start worker
python -m queuectl worker start --count 1

# Wait 2 seconds
sleep 2

# Stop worker
python -m queuectl worker stop

# Check that high priority job was processed first
python -m queuectl list --state completed
```

#### Test 4: Scheduled Jobs
```bash
# Schedule a job for 5 seconds in the future
python -m queuectl enqueue '{"id":"scheduled","command":"echo scheduled","run_at":"2025-01-01T12:00:00Z"}'

# Start worker
python -m queuectl worker start --count 1

# Wait for scheduled time
sleep 6

# Stop worker
python -m queuectl worker stop

# Check that job was processed
python -m queuectl list --state completed
```

#### Test 5: Job Timeout
```bash
# Enqueue a job with short timeout
python -m queuectl enqueue '{"id":"timeout","command":"sleep 10","timeout":2}'

# Start worker
python -m queuectl worker start --count 1

# Wait 3 seconds
sleep 3

# Stop worker
python -m queuectl worker stop

# Check that job timed out
python -m queuectl list --state failed
```

#### Test 6: Web Dashboard
```bash
# Start dashboard
python -m queuectl dashboard

# In another terminal, enqueue some jobs
python -m queuectl enqueue '{"id":"job1","command":"echo test1"}'
python -m queuectl enqueue '{"id":"job2","command":"echo test2"}'

# Start worker
python -m queuectl worker start --count 1

# Open http://localhost:5000 in browser
# Dashboard should show jobs and stats
```

### Test Scripts

- `run_tests.py` - Comprehensive test suite for core functionality
- `test_all_new_features.py` - Test output logging, metrics, and dashboard
- `test_new_features_simple.py` - Test timeout, priority, and scheduled jobs
- `test_queue.py` - Original test script
- `verify_all_features.py` - Feature verification script

## Project Structure

```
queuectl/
├── __init__.py          # Package initialization
├── __main__.py          # Module entry point
├── storage.py           # Job storage and database operations
├── worker.py            # Worker process implementation
├── worker_manager.py    # Worker process management
├── config.py            # Configuration management
├── cli.py               # CLI interface
└── dashboard.py         # Web dashboard

setup.py                  # Installation script
requirements.txt          # Python dependencies
README.md                 # This file
QUICKSTART.md             # Quick start guide
run_tests.py             # Comprehensive test suite
test_queue.py            # Original test script
example_usage.py         # Example usage script
```

## Code Quality

### Modularity
- **Clear separation of concerns**: Each module has a single responsibility
- **Storage layer**: Handles all database operations
- **Worker layer**: Handles job execution
- **CLI layer**: Handles user interface
- **Dashboard layer**: Handles web interface

### Maintainability
- **Well-documented**: All functions have docstrings
- **Type hints**: Functions have type hints where appropriate
- **Error handling**: Comprehensive error handling throughout
- **Consistent style**: Code follows PEP 8 style guide
- **Modular design**: Easy to extend and modify

### User-Friendly CLI
- **Clear commands**: Commands are intuitive and well-named
- **Help text**: All commands have comprehensive help text
- **Error messages**: Clear, actionable error messages
- **Examples**: Examples provided in help text and documentation
- **Cross-platform**: Works on Windows, Linux, and Mac

## API Endpoints (Dashboard)

### REST API

- `GET /` - Dashboard HTML page
- `GET /api/status` - Queue status and stats (JSON)
- `GET /api/jobs` - List all jobs (JSON)
- `GET /api/jobs?state=pending` - Filter jobs by state
- `GET /api/jobs/<job_id>` - Get job details with output (JSON)
- `GET /api/metrics` - Get metrics and stats (JSON)

### Example API Usage

```bash
# Get status
curl http://localhost:5000/api/status

# Get jobs
curl http://localhost:5000/api/jobs

# Get job details
curl http://localhost:5000/api/jobs/job1

# Get metrics
curl http://localhost:5000/api/metrics
```

## Future Improvements

- **Distributed Workers**: Support for distributed worker deployment
- **Job Dependencies**: Support for job dependencies and workflows
- **Job Scheduling**: Cron-like scheduling and recurring jobs
- **Authentication**: Authentication for dashboard and API
- **Job Cancellation**: Ability to cancel running jobs
- **Job Pausing**: Ability to pause/resume jobs
- **Job Notifications**: Notifications for job completion/failure
- **Job Tags/Labels**: Tag and label jobs for organization
- **Load Balancing**: Automatic load balancing across workers
- **High Availability**: Replication and failover support
- **Advanced Monitoring**: More advanced monitoring and alerting
- **Job Queues**: Support for multiple job queues
- **Priority Classes**: Priority classes and dynamic priority adjustment

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Support

For issues, questions, or contributions, please open an issue on the GitHub repository.
