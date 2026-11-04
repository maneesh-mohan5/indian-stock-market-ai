import json
from datetime import datetime
from zoneinfo import ZoneInfo

from master_brain import run_master_brain
from storage import save_records


IST = ZoneInfo("Asia/Kolkata")


def main():
    print("Starting Indian Stock Market AI...")

    report = run_master_brain()

    print(json.dumps(report, indent=2, default=str))

    record = {
        "module": "market_watcher",
        "status": report["status"],
        "executed_at": datetime.now(IST).isoformat(),
        "result": json.dumps(report, default=str)
    }

    success, message = save_records(
        "automation_runs",
        [record]
    )

    print("Database:", message)

    if not success:
        raise RuntimeError(message)

    print("Market intelligence run completed.")


if __name__ == "__main__":
    main()
