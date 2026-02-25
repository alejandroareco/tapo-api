import json
import os
import boto3

s3 = boto3.client("s3")

BUCKET = os.environ.get("BUCKET_NAME", "tapo-archive")
URL_EXPIRATION = 900  # 15 min


def lambda_handler(event, context):

    raw_path = event.get("rawPath")
    path_params = event.get("pathParameters") or {}
    query_params = event.get("queryStringParameters") or {}

    # ===============================
    # 1️⃣ GET /cameras
    # ===============================
    if raw_path == "/cameras":

        response = s3.list_objects_v2(
            Bucket=BUCKET,
            Prefix="tapo-cam/",
            Delimiter="/"
        )

        cameras = [
            prefix["Prefix"].split("/")[1]
            for prefix in response.get("CommonPrefixes", [])
        ]

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "application/json"
            },
            "body": json.dumps(cameras)
        }

    # ===============================
    # 2️⃣ GET /cameras/{camera}/recordings
    # ===============================
    camera = path_params.get("camera")

    if not camera:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "Camera not specified"})
        }

    limit = int(query_params.get("limit", 10))
    next_token = query_params.get("nextToken")

    prefix = f"tapo-cam/{camera}/"

    list_kwargs = {
        "Bucket": BUCKET,
        "Prefix": prefix,
        "MaxKeys": limit
    }

    if next_token:
        list_kwargs["ContinuationToken"] = next_token

    response = s3.list_objects_v2(**list_kwargs)

    items = []

    for obj in response.get("Contents", []):
        key = obj["Key"]

        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": BUCKET, "Key": key},
            ExpiresIn=URL_EXPIRATION
        )

        items.append({
            "key": key,
            "size": obj["Size"],
            "lastModified": obj["LastModified"].isoformat(),
            "url": url
        })

    # 🔥 Ordenar por fecha descendente
    items.sort(key=lambda x: x["lastModified"], reverse=True)

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json"
        },
        "body": json.dumps({
            "items": items,
            "nextToken": response.get("NextContinuationToken")
        })
    }
