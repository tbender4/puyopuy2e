"""Run all local test scripts with their default ROM paths and arguments."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import sys
import time


def run(script):
    start = time.perf_counter()
    result = subprocess.run([sys.executable, script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return script.name, result, time.perf_counter() - start


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Tests require Python assertions enabled')
    start = time.perf_counter()
    # Start the three disc suites first. Each script uses its own temporary directory.
    scripts = sorted(Path(__file__).parent.glob('test_*.py'), reverse=True)
    if not scripts:
        sys.exit('No test scripts found')
    failed = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in as_completed([pool.submit(run, script) for script in scripts]):
            name, result, elapsed = future.result()
            sys.stdout.buffer.write(result.stdout)
            if result.returncode:
                failed.append(name)
            print(f'{"FAIL" if result.returncode else "PASS"} {name} ({elapsed:.1f}s)', flush=True)
    print(f'{len(scripts)} scripts in {time.perf_counter() - start:.1f}s')
    if failed:
        sys.exit('Failed: ' + ', '.join(failed))
