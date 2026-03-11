import os
import json
import time
import hmac
import hashlib
import requests
import logging
from google.cloud import storage


def re_token_shopee(request):

    logging.warning("🔥 SHOPEE FUNCTION STARTED 🔥")

    bucket_name = os.environ["BUCKET_NAME"]
    file_name = "token_shopee_new.json"

    partner_id = int(os.environ["SHOPEE_PARTNER_ID"])
    shop_id = int(os.environ["SHOPEE_SHOP_ID"])
    key = os.environ["SHOPEE_KEY"]
    host = os.environ["SHOPEE_HOST"]

    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(file_name)

    if not blob.exists():
        logging.warning("Shopee token file not found")
        return "Shopee token file not found", 500

    data = json.loads(blob.download_as_text())

    refresh_token = data["refresh_token"]
    expire_in = data.get("expire_in", 0)
    updated_at = data.get("updated_at", 0)

    now = int(time.time())

    # 🔥 คำนวณ expire_at
    expire_at = updated_at + expire_in

    # ✅ ถ้ายังเหลือมากกว่า 1 ชั่วโมง ไม่ต้อง refresh
    if expire_at - now > 3600:
        logging.warning("Shopee access token still valid. No refresh needed.")
        return "Shopee access token still valid. No refresh needed.", 200

    logging.warning("Access token near expiry. Refreshing...")

    ts = now
    path = "/api/v2/auth/access_token/get"

    base_string = f"{partner_id}{path}{ts}"
    sign = hmac.new(
        key.encode("utf-8"),
        base_string.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    url = (
        f"{host}{path}"
        f"?partner_id={partner_id}"
        f"&timestamp={ts}"
        f"&sign={sign}"
    )

    body = {
        "shop_id": shop_id,
        "partner_id": partner_id,
        "refresh_token": refresh_token
    }

    headers = {"Content-Type": "application/json"}

    try:
        response = requests.post(url, json=body, headers=headers, timeout=30)
        content = response.json()
    except Exception as e:
        logging.error(f"Shopee request failed: {str(e)}")
        return f"Shopee request failed: {str(e)}", 500

    if content.get("error"):
        logging.error(f"Shopee error: {content}")
        return f"Refresh failed: {content}", 500

    access_token_new = content.get("access_token")
    refresh_token_new = content.get("refresh_token")
    expire_in_new = content.get("expire_in")

    if not access_token_new or not refresh_token_new:
        logging.error(f"Invalid Shopee response: {content}")
        return f"Invalid Shopee response: {content}", 500

    new_data = {
        "access_token": access_token_new,
        "refresh_token": refresh_token_new,
        "expire_in": expire_in_new,
        "updated_at": ts
    }

    blob.upload_from_string(json.dumps(new_data))

    logging.warning("Shopee token refreshed successfully")

    return "Shopee token refreshed successfully", 200
