"""
Cron entry point — 48h funnel alert (S2-08).

Run daily via Railway cron:
  python scripts/run_funnel_alerts.py

Notifies employers whose JD intake completed >48h ago but who have not yet
run a discovery search.
"""

import asyncio
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

from employer.services.funnel_alert_service import run_48h_funnel_alerts


if __name__ == "__main__":
    count = asyncio.run(run_48h_funnel_alerts())
    print(f"funnel_alerts_sent={count}")
