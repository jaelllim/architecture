"""Week 2 environment verification API for ERICA Campus Guide."""
import json
import logging
import os

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def response(status, data):
    return {"statusCode": status,
            "headers": {"Content-Type": "application/json; charset=utf-8",
                        "Cache-Control": "no-store"},
            "body": json.dumps(data, ensure_ascii=False)}


def lambda_handler(event, context):
    method = event.get("httpMethod", "")
    path = event.get("path", "")
    request_id = getattr(context, "aws_request_id", "local-test")
    logger.info(json.dumps({"requestId": request_id, "method": method, "path": path}))
    if method != "GET":
        return response(405, {"error": "GET 메서드만 지원합니다"})
    if path == "/health":
        return response(200, {"status": "ok", "service": "ERICA Campus Guide",
                              "stage": "week2-environment-check", "ragEnabled": False,
                              "message": "기본 API 실행 확인 완료", "requestId": request_id})
    if path == "/documents":
        bucket = os.environ.get("DOCUMENT_BUCKET")
        if not bucket:
            return response(503, {"error": "문서 저장소가 설정되지 않았습니다"})
        try:
            import boto3
            result = boto3.client("s3").list_objects_v2(Bucket=bucket, Prefix="documents/", MaxKeys=20)
            objects = result.get("Contents", [])
            docs = [{"key": item["Key"], "bytes": item["Size"]}
                    for item in objects if not item["Key"].endswith("/")]
            return response(200, {"documents": docs, "count": len(docs),
                                  "truncated": result.get("IsTruncated", False)})
        except Exception:
            logger.exception("Document storage check failed")
            return response(503, {"error": "문서 저장소 연결을 확인해 주세요", "requestId": request_id})
    return response(404, {"error": "지원하지 않는 경로입니다"})
