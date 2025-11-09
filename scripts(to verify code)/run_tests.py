#!/usr/bin/env python3
"""Run comprehensive tests for queuectl with detailed output."""

import json
import time
import subprocess
import sys
import os
from pathlib import Path


def cleanup():
    """Cleanup test artifacts."""
    import gc
    import shutil
    
    # Stop all workers first
    queuectl_cmd = ['python', '-m', 'queuectl']
    run_cmd(queuectl_cmd + ['worker', 'stop'], timeout=10)
    time.sleep(2)  # Wait for workers to fully stop
    
    gc.collect()  # Force garbage collection to close any open file handles
    time.sleep(0.5)  # Brief pause to ensure files are released
    
    files_to_remove = ['queue.db', 'queue.db-wal', 'queue.db-shm', 'workers.pid', 'workers.stop']
    for file in files_to_remove:
        if Path(file).exists():
            try:
                # On Windows, might need multiple attempts
                for attempt in range(5):
                    try:
                        Path(file).unlink()
                        break
                    except (PermissionError, OSError) as e:
                        if attempt < 4:
                            time.sleep(0.2)
                        else:
                            # Last attempt - try to force delete
                            try:
                                if sys.platform == 'win32':
                                    # On Windows, try to remove read-only flag
                                    os.chmod(file, 0o777)
                                Path(file).unlink()
                            except Exception:
                                pass
            except Exception:
                pass
    
    # Double check - if database still exists, try to delete the directory contents
    # (This is a last resort)
    time.sleep(0.5)


def run_cmd(cmd_list, timeout=30):
    """Run a command and return exit code, stdout, stderr."""
    try:
        result = subprocess.run(
            cmd_list,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return 1, "", "Command timed out"
    except Exception as e:
        return 1, "", str(e)


def test_1_basic_job_completion():
    """Test 1: Basic job completes successfully."""
    print("\n" + "="*60)
    print("TEST 1: Basic job completion")
    print("="*60)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    # Stop any running workers first
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    time.sleep(1)
    cleanup()
    time.sleep(1)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    
    # Enqueue a job
    print("\n1.1 Enqueuing job...")
    job_json = json.dumps({"id": "test1", "command": "echo Hello World"})
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['enqueue', job_json])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Job enqueued: {stdout.strip()}")
    
    # Start a worker
    print("\n1.2 Starting worker...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['worker', 'start', '--count', '1'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Worker started: {stdout.strip()}")
    
    # Wait for job to complete
    print("\n1.3 Waiting for job to complete (3 seconds)...")
    time.sleep(3)
    
    # Check status
    print("\n1.4 Checking status...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['status'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    print(f"   Status:\n{stdout}")
    
    # Check if job is completed
    print("\n1.5 Checking completed jobs...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['list', '--state', 'completed'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    if 'test1' in stdout:
        print(f"   OK: Job found in completed state")
        print(f"   Job data: {stdout.strip()}")
    else:
        print(f"   FAILED: Job not found in completed state")
        print(f"   Output: {stdout}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    # Stop workers
    print("\n1.6 Stopping workers...")
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    print("   OK: Workers stopped")
    
    print("\nTEST 1 PASSED: Basic job completion")
    return True


def test_2_failed_job_retry():
    """Test 2: Failed job retries with backoff and moves to DLQ."""
    print("\n" + "="*60)
    print("TEST 2: Failed job retry and DLQ")
    print("="*60)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    # Stop any running workers first
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    time.sleep(1)
    cleanup()
    time.sleep(1)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    
    # Enqueue a job that will fail
    print("\n2.1 Enqueuing failing job...")
    job_json = json.dumps({"id": "fail1", "command": "nonexistent-command-12345", "max_retries": 3})
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['enqueue', job_json])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Job enqueued: {stdout.strip()}")
    
    # Start a worker
    print("\n2.2 Starting worker...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['worker', 'start', '--count', '1'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Worker started: {stdout.strip()}")
    
    # Wait for retries (with backoff: 2, 4, 8 seconds = ~14 seconds + processing time)
    print("\n2.3 Waiting for retries to complete (25 seconds for backoff)...")
    for i in range(5):
        time.sleep(5)
        exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['status'])
        if exit_code == 0:
            print(f"   Status at {i*5}s: {stdout.strip()}")
    
    # Check DLQ
    print("\n2.4 Checking Dead Letter Queue...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['dlq', 'list'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    if 'fail1' in stdout:
        print(f"   OK: Job found in DLQ")
        print(f"   DLQ job data: {stdout.strip()}")
    else:
        print(f"   FAILED: Job not found in DLQ")
        # Check status
        exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['status'])
        print(f"   Current status: {stdout}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    # Stop workers
    print("\n2.5 Stopping workers...")
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    print("   OK: Workers stopped")
    
    print("\nTEST 2 PASSED: Failed job moved to DLQ after retries")
    return True


def test_3_multiple_workers():
    """Test 3: Multiple workers process jobs without overlap."""
    print("\n" + "="*60)
    print("TEST 3: Multiple workers processing")
    print("="*60)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    # Stop any running workers first
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    time.sleep(1)
    cleanup()
    time.sleep(1)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    
    # Enqueue multiple jobs
    print("\n3.1 Enqueuing 5 jobs...")
    for i in range(5):
        job_json = json.dumps({"id": f"multi{i}", "command": "echo 'Job " + str(i) + "'"})
        exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['enqueue', job_json])
        if exit_code != 0:
            print(f"   FAILED to enqueue job {i}: {stderr}")
            return False
        print(f"   OK: Job {i} enqueued")
    
    # Start 3 workers
    print("\n3.2 Starting 3 workers...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['worker', 'start', '--count', '3'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   ✅ Workers started: {stdout.strip()}")
    
    # Wait for jobs to complete
    print("\n3.3 Waiting for jobs to complete (6 seconds)...")
    time.sleep(6)
    
    # Check status
    print("\n3.4 Checking status...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['status'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    print(f"   Status:\n{stdout}")
    
    # Check completed jobs
    print("\n3.5 Checking completed jobs...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['list', '--state', 'completed'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    completed_count = stdout.count('"id"')
    print(f"   Found {completed_count} completed jobs")
    
    if completed_count >= 5:
        print(f"   OK: All {completed_count} jobs completed successfully")
    else:
        print(f"   FAILED: Only {completed_count} jobs completed (expected 5)")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    # Stop workers
    print("\n3.6 Stopping workers...")
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    print("   OK: Workers stopped")
    
    print("\nTEST 3 PASSED: Multiple workers processed jobs")
    return True


def test_4_invalid_command():
    """Test 4: Invalid commands fail gracefully."""
    print("\n" + "="*60)
    print("TEST 4: Invalid command handling")
    print("="*60)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    # Stop any running workers first
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    time.sleep(1)
    cleanup()
    time.sleep(1)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    
    # Enqueue a job with invalid command
    print("\n4.1 Enqueuing job with invalid command...")
    job_json = json.dumps({"id": "invalid1", "command": "invalid-command-xyz-123", "max_retries": 2})
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['enqueue', job_json])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Job enqueued: {stdout.strip()}")
    
    # Start a worker
    print("\n4.2 Starting worker...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['worker', 'start', '--count', '1'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Worker started: {stdout.strip()}")
    
    # Wait a bit
    print("\n4.3 Waiting for job processing (5 seconds)...")
    time.sleep(5)
    
    # Check that job is NOT in completed state
    print("\n4.4 Checking that job is NOT completed...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['list', '--state', 'completed'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    if 'invalid1' not in stdout:
        print(f"   OK: Job correctly not in completed state")
        
        # Check what state it's in
        exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['status'])
        print(f"   Current status: {stdout}")
    else:
        print(f"   FAILED: Invalid command was marked as completed (should fail)")
        run_cmd(queuectl_cmd + ['worker', 'stop'])
        return False
    
    # Stop workers
    print("\n4.5 Stopping workers...")
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    print("   OK: Workers stopped")
    
    print("\nTEST 4 PASSED: Invalid command handled gracefully")
    return True


def test_5_persistence():
    """Test 5: Job data persists across restarts."""
    print("\n" + "="*60)
    print("TEST 5: Job persistence")
    print("="*60)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    # Stop any running workers first
    run_cmd(queuectl_cmd + ['worker', 'stop'])
    time.sleep(1)
    cleanup()
    time.sleep(1)
    
    queuectl_cmd = ['python', '-m', 'queuectl']
    
    # Enqueue a job
    print("\n5.1 Enqueuing job...")
    job_json = json.dumps({"id": "persist1", "command": "echo 'Persistent'"})
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['enqueue', job_json])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    print(f"   OK: Job enqueued: {stdout.strip()}")
    
    # Check that job exists (without starting worker)
    print("\n5.2 Checking job exists in database...")
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['list', '--state', 'pending'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    
    if 'persist1' not in stdout:
        print(f"   FAILED: Job not found after enqueue")
        return False
    print(f"   OK: Job found: {stdout.strip()}")
    
    # Simulate restart by checking again (database should persist)
    print("\n5.3 Simulating restart - checking database again...")
    time.sleep(1)
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['list', '--state', 'pending'])
    if exit_code != 0:
        print(f"   FAILED: {stderr}")
        return False
    
    if 'persist1' in stdout:
        print(f"   OK: Job data persisted across 'restart'")
        print(f"   Job data: {stdout.strip()}")
    else:
        print(f"   FAILED: Job data lost after 'restart'")
        return False
    
    print("\nTEST 5 PASSED: Job data persisted")
    return True


def main():
    """Run all tests."""
    print("="*60)
    print("queuectl Comprehensive Test Suite")
    print("="*60)
    
    # Check if queuectl is available
    queuectl_cmd = ['python', '-m', 'queuectl']
    exit_code, stdout, stderr = run_cmd(queuectl_cmd + ['--version'])
    if exit_code != 0:
        print("ERROR: queuectl command not found. Please install first:")
        print("   pip install -e .")
        sys.exit(1)
    
    print(f"OK: queuectl found: {stdout.strip()}")
    
    tests = [
        ("Basic job completion", test_1_basic_job_completion),
        ("Failed job retry and DLQ", test_2_failed_job_retry),
        ("Multiple workers", test_3_multiple_workers),
        ("Invalid command handling", test_4_invalid_command),
        ("Job persistence", test_5_persistence),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
            # Clean up after each test
            queuectl_cmd = ['python', '-m', 'queuectl']
            run_cmd(queuectl_cmd + ['worker', 'stop'])
            time.sleep(2)  # Brief pause between tests
        except Exception as e:
            print(f"\nERROR: Test '{name}' failed with exception: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
            # Clean up on error too
            queuectl_cmd = ['python', '-m', 'queuectl']
            run_cmd(queuectl_cmd + ['worker', 'stop'])
            time.sleep(1)
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "PASSED" if result else "FAILED"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\nSUCCESS: All tests passed!")
        cleanup()
        sys.exit(0)
    else:
        print(f"\nFAILED: {total - passed} test(s) failed")
        cleanup()
        sys.exit(1)


if __name__ == '__main__':
    main()

