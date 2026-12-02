"""Sample AWS Lambda worker handler deployed via AWS SAM."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle API Gateway HTTP requests and buffered SQS batch records."""
    start = time.perf_counter()

    if "Records" in event:
        processed = len(event["Records"])
        # Simulate lightweight processing
        time.sleep(0.05)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return {
            "statusCode": 200,
            "processedRecords": processed,
            "elapsedMs": round(elapsed_ms, 2),
        }

    body = event.get("body") or "{}"
    time.sleep(0.05)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(
            {
                "status": "processed",
                "environment": os.getenv("ENV_NAME", "dev"),
                "elapsedMs": round(elapsed_ms, 2),
                "payloadLength": len(body),
            }
        ),
    }
