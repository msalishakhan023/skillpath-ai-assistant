
import json
from monitoring.logs import log_event
from monitoring.drift import drift_report

# 1. Demonstrate privacy-safe logging
print("\n===== PRIVACY-SAFE LOGGING =====")

record = log_event(
    "user_request",
    status="success",
    email="student@example.com",
    phone="+1 202-555-0147",
    api_token="sk-abcdefgh123456"
)

print(json.dumps(record, indent=2))

# 2. Demonstrate data drift detection
print("\n===== DATA DRIFT REPORT =====")

reference_data = [10, 12, 11, 13, 14, 15, 12, 11, 13, 14]
current_data = [20, 22, 21, 23, 24, 25, 22, 21, 23, 24]

report = drift_report(
    "response_length",
    reference_data,
    current_data
)

print(json.dumps(report, indent=2))
