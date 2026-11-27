def create_dry_run_tracking_result(job: dict) -> dict:
    return {
        "status": "Pending",
        "message": (
            f"Dry-run only: {job.get('title', 'This job')} was added to your application tracker. "
            "No application was submitted."
        ),
    }
