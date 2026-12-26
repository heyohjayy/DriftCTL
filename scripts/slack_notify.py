"""Send one offline test or live lab message. The delivery job needs only the standard library."""

import http.client
import json
import os
import re
import sys
from collections.abc import Mapping


class DeliveryError(Exception):
    """A safe message for the workflow log."""


def lab_message(env: Mapping[str, str], run_url: str, links: list[str]) -> tuple[str, str]:
    """Use only validated counts and GitHub links. Never accept free text from the lab."""
    context = "Live AWS lab | Ireland (eu-west-1)"
    run_number = env.get("GITHUB_RUN_NUMBER", "")
    if re.fullmatch(r"[1-9][0-9]*", run_number):
        context += f" | Run #{run_number}"
    if env["MONITOR_RESULT"] == "failure":
        return "⚠️ DriftCTL | AWS LAB RUN FAILED", (
            f"{context}\nOpen the failed step in GitHub before using any results."
        )
    if env["MONITOR_RESULT"] != "success":
        raise DeliveryError("Unexpected lab job result.")

    live = env["LIVE_COUNT"]
    findings = env["FINDING_COUNT"]
    artifact = env.get("ARTIFACT_ID", "")
    if live not in ("0", "1", "2") or not re.fullmatch(r"0|[1-9][0-9]{0,5}", findings):
        raise DeliveryError("Invalid AWS lab counts.")
    detail = f"{context}\nExpected: 2 | Live: {live} | Findings: {findings}"
    if env["LAB_RESULT"] == "clean" and live == "2" and findings == "0":
        if not re.fullmatch(r"[1-9][0-9]*", artifact):
            raise DeliveryError("Missing clean lab evidence.")
        links.insert(0, f"<{run_url}/artifacts/{artifact}|Download report and audit log>")
        return "🟢 DriftCTL | AWS lab clean", f"{detail}\nNo drift detected."
    if env["LAB_RESULT"] == "drift" and findings != "0" and not artifact:
        return "⚠️ DriftCTL | AWS LAB DRIFT DETECTED", (
            f"{detail}\nReview the lab changes. DriftCTL did not modify AWS."
        )
    raise DeliveryError("Inconsistent AWS lab result.")


def build_payload(env: Mapping[str, str]) -> dict:
    repository = env["GITHUB_REPOSITORY"]
    run_id = env["GITHUB_RUN_ID"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository) or not run_id.isdecimal():
        raise DeliveryError("Invalid workflow run details.")
    run_url = f"https://github.com/{repository}/actions/runs/{run_id}"
    links = [f"<{run_url}|View workflow run>"]
    source = env.get("NOTIFICATION_SOURCE", "offline")
    if source == "aws-lab":
        title, detail = lab_message(env, run_url, links)
    elif source != "offline":
        raise DeliveryError("Unknown notification source.")
    elif env["MONITOR_RESULT"] == "failure":
        # Failed runs must never present partial evidence as a valid scan.
        if env.get("SCAN_OUTCOME") == "failure":
            title = "⚠️ DriftCTL | SCAN FAILED"
            detail = "The scan or evidence check failed. Investigate the run before using any results."
            if env.get("SCENARIO") == "failure":
                detail = "Intentional test with invalid inventory. " + detail
        else:
            title = "⚠️ DriftCTL | WORKFLOW FAILED"
            detail = "The workflow failed outside the scan. Open the run to find the failed step."
            if env.get("SCAN_OUTCOME") == "success" and env.get("EVIDENCE_OUTCOME") != "success":
                detail = ("The scan completed, but GitHub could not verify the report and audit log. "
                          "Review the upload, download, and comparison steps.")
        detail = "Environment: Offline validation\n" + detail
    elif env["MONITOR_RESULT"] == "success":
        artifact_id = env.get("ARTIFACT_ID", "")
        if env.get("SCAN_OUTCOME") != "success" or not artifact_id.isdecimal():
            raise DeliveryError("Missing verified scan evidence. Check the monitor job.")
        preview = json.loads(env["PREVIEW_JSON"])
        if not isinstance(preview, str) or "\n" not in preview:
            raise DeliveryError("Invalid notification preview.")
        title, detail = preview.split("\n", 1)
        links.insert(0, f"<{run_url}/artifacts/{artifact_id}|Download report and audit log>")
    else:
        raise DeliveryError("Unexpected monitor result.")

    # Keep inventory text out of Slack markup, mentions and links.
    if source == "offline":
        title = f"Test | {title}"
    sections = detail.split("\n\n")
    if len(title) > 150 or len(sections) > 48 or any(not part or len(part) > 3000 for part in sections):
        raise DeliveryError("Notification text does not fit the Slack message. Review the run summary.")
    blocks = [{"type": "header", "text": {"type": "plain_text", "text": title}}]
    for part in sections:
        blocks.append({"type": "section", "text": {"type": "plain_text", "text": part}})
    blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": "   |   ".join(links)}})
    return {
        "text": title,
        "mrkdwn": False,
        "unfurl_links": False,
        "unfurl_media": False,
        "blocks": blocks,
    }


def send(webhook: str, payload: dict) -> None:
    if not webhook:
        raise DeliveryError("Set SLACK_WEBHOOK_URL in the slack-notifications environment.")
    match = re.fullmatch(r"https://hooks\.slack\.com(/services/[\w-]+/[\w-]+/[\w-]+)", webhook, re.ASCII)
    if not match:
        raise DeliveryError("Invalid SLACK_WEBHOOK_URL. Use the Slack incoming webhook URL.")

    # Use a fixed host, no redirects, and no retries after an uncertain delivery.
    connection = http.client.HTTPSConnection("hooks.slack.com", timeout=10)
    try:
        connection.request("POST", match[1], json.dumps(payload).encode("utf-8"),
                           {"Content-Type": "application/json; charset=utf-8"})
        response = connection.getresponse()
        if response.status != 200 or response.read(64).strip() != b"ok":
            raise DeliveryError(f"Slack did not confirm delivery (HTTP {response.status}). Check the webhook and channel.")
    finally:
        connection.close()


def main() -> int:
    try:
        payload = build_payload(os.environ)
        send(os.getenv("SLACK_WEBHOOK_URL", ""), payload)
    except DeliveryError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (KeyError, ValueError):
        print("The monitor did not provide a valid notification. Check the run summary.", file=sys.stderr)
        return 1
    except (OSError, http.client.HTTPException):
        # Exception details can include the secret path or a response from Slack.
        print("Slack delivery is unconfirmed. Check the channel before retrying.", file=sys.stderr)
        return 1
    origin = "live AWS lab" if os.getenv("NOTIFICATION_SOURCE") == "aws-lab" else "offline test"
    print(f"Slack confirmed delivery of the {origin} notification.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
