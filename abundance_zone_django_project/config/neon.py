import json
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.db import connection


def postgres_status():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {"configured": bool(settings.NEON_DATABASE_URL), "connected": True}
    except Exception as exc:
        return {"configured": bool(settings.NEON_DATABASE_URL), "connected": False, "error": str(exc)}


def object_storage_status():
    endpoint = settings.NEON_OBJECT_STORAGE_ENDPOINT
    if not endpoint:
        return {"configured": False, "connected": False}
    try:
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        result = client.list_buckets()
        return {"configured": True, "connected": True, "bucket_count": len(result.get("Buckets", []))}
    except (BotoCoreError, ClientError) as exc:
        return {"configured": True, "connected": False, "error": str(exc)}


def function_status():
    suffix = settings.NEON_FUNCTION_HOST_SUFFIX
    if not suffix:
        return {"configured": False, "reachable": False}
    url = f"https://{settings.NEON_BRANCH_ID}-hello{suffix}/"
    try:
        with urlopen(Request(url), timeout=15) as response:
            body = response.read().decode("utf-8", "replace")
            return {"configured": True, "reachable": True, "status": response.status, "body": body}
    except Exception as exc:
        return {"configured": True, "reachable": False, "error": str(exc)}


def realtime_status():
    url = settings.NEON_REALTIME_URL
    secret_configured = bool(settings.NEON_REALTIME_SECRET)
    return {
        "configured": bool(url) and secret_configured,
        "live_query_protocol": bool(url) and secret_configured,
        "raw_websocket_probe": "not used; requires Neon Realtime SDK/live SQL protocol",
        "url_configured": bool(url),
        "secret_configured": secret_configured,
    }


def neon_status():
    return {
        "branch": settings.NEON_BRANCH,
        "branch_id": settings.NEON_BRANCH_ID,
        "postgres": postgres_status(),
        "object_storage": object_storage_status(),
        "functions": function_status(),
        "ai_gateway": {"configured": False, "reason": "disabled because no prepaid credits were purchased"},
        "realtime": realtime_status(),
    }
