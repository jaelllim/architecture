"""A shared Blob counter limits demo model calls across cold starts and instances."""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo


class UsageLimit(RuntimeError):
    pass


def advance(state, today, daily=30, monthly=300):
    day = today.isoformat()
    month = day[:7]
    if state.get("month") != month:
        state = {"month": month, "total": 0, "days": {}}
    else:
        state = {"month": month, "total": state["total"], "days": dict(state["days"])}
    if state["total"] >= monthly or state["days"].get(day, 0) >= daily:
        raise UsageLimit("과제 시연용 AI 이용 한도에 도달했습니다. 잠시 후 또는 다음 날 다시 이용해 주세요.")
    state["total"] += 1
    state["days"][day] = state["days"].get(day, 0) + 1
    return state


def consume():
    from azure.core import MatchConditions
    from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError, ResourceModifiedError
    from azure.storage.blob import BlobServiceClient
    connection = os.environ.get("DEMO_USAGE_STORAGE") or os.environ.get("AzureWebJobsStorage")
    if not connection:
        raise UsageLimit("이용량 제한 설정을 확인 중입니다. 잠시 후 다시 이용해 주세요.")
    with BlobServiceClient.from_connection_string(connection) as service:
        container = service.get_container_client("demo-usage")
        try:
            container.create_container()
        except ResourceExistsError:
            pass
        blob = container.get_blob_client("counter.json")
        for _ in range(8):
            try:
                download = blob.download_blob()
                state = json.loads(download.readall())
                etag = download.properties.etag
            except ResourceNotFoundError:
                state, etag = {}, None
            updated = advance(state, datetime.now(ZoneInfo("Asia/Seoul")).date(),
                              int(os.getenv("DEMO_DAILY_LIMIT", "30")), int(os.getenv("DEMO_MONTHLY_LIMIT", "300")))
            try:
                data = json.dumps(updated).encode()
                if etag:
                    blob.upload_blob(data, overwrite=True, etag=etag, match_condition=MatchConditions.IfNotModified)
                else:
                    blob.upload_blob(data, overwrite=False)
                return
            except (ResourceModifiedError, ResourceExistsError):
                continue
    raise UsageLimit("요청이 몰리고 있습니다. 잠시 후 다시 이용해 주세요.")
