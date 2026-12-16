
import time
import threading
import platform
import os

from fastapi import FastAPI

app = FastAPI(title="TachyonPulse")


@app.get("/")
def home():
    return {"message": "Welcome to TachyonPulse"}


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "TachyonPulse"
    }


def monitor_system():
    print("=" * 45)
    print("       TACHYONPULSE SYSTEM MONITOR")
    print("=" * 45)

    print("Operating System:", platform.system())
    print("Processor:", platform.processor())
    print("CPU Cores:", os.cpu_count())

    start_time = time.time()

    def worker(task_id):
        print(f"Thread {task_id} started")
        time.sleep(2)
        print(f"Thread {task_id} completed")

    threads = []

    for i in range(1, 4):
        thread = threading.Thread(target=worker, args=(i,))
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    end_time = time.time()

    print("-" * 45)
    print("Total execution time:", round(end_time - start_time, 2), "seconds")
    print("All tasks completed successfully!")
    print("=" * 45)


if __name__ == "__main__":
    monitor_system()
