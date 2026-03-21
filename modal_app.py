from __future__ import annotations

import modal


app = modal.App("kite-portfolio-risk-monitor")
state_volume = modal.Volume.from_name("portfolio-monitor-state", create_if_missing=True)

image = (
    modal.Image.debian_slim()
    .pip_install_from_requirements("requirements.txt")
    .add_local_dir(".", remote_path="/root/app")
)

secrets = [modal.Secret.from_name("portfolio-monitor-secrets")]


@app.function(
    image=image,
    schedule=modal.Cron("*/30 * * * *"),
    secrets=secrets,
    volumes={"/root/state": state_volume},
    timeout=300,
)
def scheduled_monitor() -> dict:
    import asyncio
    import os
    import sys

    sys.path.insert(0, "/root/app")
    os.chdir("/root/app")
    os.environ.setdefault("ALERT_DB_PATH", "/root/state/alerts.db")

    from portfolio_monitor.service import run_once

    result = asyncio.run(run_once())
    state_volume.commit()
    return result


@app.local_entrypoint()
def main() -> None:
    result = scheduled_monitor.remote()
    print(result)
