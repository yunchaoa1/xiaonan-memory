"""Re-pair the personal WeChat (weixin) channel via Tencent iLink QR login.

Usage: python weixin_qr_relogin.py
Prints the QR liteapp URL (qrcode_img_content) and polls until scanned/confirmed.
On success, saves the new account record and updates D:/Hermes/.env keys.
"""
import asyncio
import sys

sys.path.insert(0, r"D:/Hermes/plugins")
from weixin import adapter  # noqa: E402

HERMES_HOME = "D:/Hermes"


def main() -> None:
    creds = asyncio.run(adapter.qr_login(HERMES_HOME, timeout_seconds=600))
    if not creds:
        print("LOGIN_FAILED")
        return
    print("LOGIN_OK account_id=%s user_id=%s" % (creds.get("account_id"), creds.get("user_id")))
    print("TOKEN_LEN=%d" % len(creds.get("token") or ""))
    # save creds to a stash file so the parent step can update .env + restart gateway
    import json, os
    stash = os.path.join(HERMES_HOME, "cache", "scratch", "weixin_relogin_creds.json")
    with open(stash, "w", encoding="utf-8") as f:
        json.dump(creds, f)
    print("STASH=" + stash)


if __name__ == "__main__":
    main()
