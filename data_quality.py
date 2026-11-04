from datetime import datetime, timezone


def validate_market_record(record):
    issues = []

    if not isinstance(record, dict):
        return False, ["Invalid record format"]

    if record.get("status") != "AVAILABLE":
        return False, ["Market data unavailable"]

    price = record.get("price")

    if price is None or price <= 0:
        issues.append("Invalid market price")

    if not record.get("source"):
        issues.append("Missing data source")

    retrieved_at = record.get("retrieved_at")

    if not retrieved_at:
        issues.append("Missing retrieval timestamp")
    else:
        try:
            timestamp = datetime.fromisoformat(
                retrieved_at.replace("Z", "+00:00")
            )

            if timestamp.tzinfo is None:
                issues.append("Timestamp has no timezone")
            elif (datetime.now(timezone.utc) - timestamp).total_seconds() > 86400:
                issues.append("Data is older than 24 hours")

        except (ValueError, TypeError):
            issues.append("Invalid timestamp")

    return len(issues) == 0, issues


def validate_market_snapshot(snapshot):
    results = {}

    for name, record in snapshot.get("market", {}).items():
        valid, issues = validate_market_record(record)

        results[name] = {
            "valid": valid,
            "issues": issues
        }

    return results
