"""Paystack client — strictly typed over Paystack's official REST contract.

Paystack publishes no official Python SDK (their official libraries are for
other runtimes); the REST API IS the official interface. This client covers
exactly the official endpoints the Savings Engine uses, always over verified
TLS, reading credentials live from system_settings (spec §2.2/§7) — never
from env files. Webhooks are verified with Paystack's documented
HMAC-SHA512 scheme against the admin-configured webhook secret.
"""
import hashlib
import hmac
import uuid

import httpx

from .settings_service import get_secret

LIVE_BASE = "https://api.paystack.co"
TEST_BASE = "https://api.paystack.co"  # same host; keys determine the mode


class PaystackError(Exception):
    pass


class PaystackClient:
    def __init__(self, secret_key: str | None = None, base_url: str | None = None):
        self.secret_key = secret_key or get_secret("paystack_secret_key", "")
        self.base_url = base_url or TEST_BASE
        if not self.secret_key:
            raise PaystackError("Paystack is not configured: paystack_secret_key is empty")

    # ------------------------------------------------------------- core
    def _request(self, method: str, path: str, *, json_body=None, params=None) -> dict:
        with httpx.Client(timeout=20) as client:
            resp = client.request(
                method,
                f"{self.base_url}{path}",
                json=json_body,
                params=params,
                headers={
                    "Authorization": f"Bearer {self.secret_key}",
                    "Content-Type": "application/json",
                },
            )
        try:
            data = resp.json()
        except ValueError:
            raise PaystackError(f"Paystack returned non-JSON {resp.status_code}") from None
        if resp.status_code >= 400 or not data.get("status", False):
            message = data.get("message", f"HTTP {resp.status_code}")
            raise PaystackError(f"Paystack {path}: {message}")
        return data.get("data", {})

    # ------------------------------------------------------ collections
    def transaction_initialize(
        self,
        *,
        email: str,
        amount_pesewas: int,
        reference: str | None = None,
        currency: str = "GHS",
        callback_url: str | None = None,
        metadata: dict | None = None,
        channels: list[str] | None = None,
        subaccount: str | None = None,
    ) -> dict:
        body: dict = {"email": email, "amount": amount_pesewas, "currency": currency}
        if reference:
            body["reference"] = reference
        if callback_url:
            body["callback_url"] = callback_url
        if metadata:
            body["metadata"] = metadata
        if channels:
            body["channels"] = channels  # e.g. ["mobile_money", "card"]
        if subaccount:
            body["subaccount"] = subaccount
        return self._request("POST", "/transaction/initialize", json_body=body)

    def transaction_verify(self, reference: str) -> dict:
        return self._request("GET", f"/transaction/verify/{reference}")

    def charge_authorization(
        self,
        *,
        email: str,
        authorization_code: str,
        amount_pesewas: int,
        reference: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        body = {
            "email": email,
            "amount": amount_pesewas,
            "authorization_code": authorization_code,
        }
        if reference:
            body["reference"] = reference
        if metadata:
            body["metadata"] = metadata
        return self._request("POST", "/transaction/charge_authorization", json_body=body)

    # -------------------------------------------------------- transfers
    def transfer_recipient_create(
        self, *, name: str, account_number: str, bank_code: str, type_: str = "mobile_money"
    ) -> dict:
        """For Mobile Money payouts: type 'mobile_money', bank_code = operator code
        (e.g. MTN Ghana 'MTN'), account_number = the phone number."""
        return self._request(
            "POST",
            "/transferrecipient",
            json_body={
                "type": type_,
                "name": name,
                "account_number": account_number,
                "bank_code": bank_code,
                "currency": "GHS",
            },
        )

    def transfer_initiate(
        self,
        *,
        amount_pesewas: int,
        recipient_code: str,
        reason: str,
        reference: str | None = None,
    ) -> dict:
        body = {"amount": amount_pesewas, "recipient": recipient_code, "reason": reason}
        if reference:
            body["reference"] = reference
        return self._request("POST", "/transfer", json_body=body)

    def balance(self) -> list[dict]:
        return self._request("GET", "/balance")

    # -------------------------------------------------------- webhooks
    @staticmethod
    def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
        """Paystack: x-paystack-signature = HMAC-SHA512(webhook_secret, raw body)."""
        secret = get_secret("paystack_webhook_secret", "")
        if not secret or not signature:
            return False
        expected = hmac.new(secret.encode(), raw_body, hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected, signature)


def new_reference(prefix: str = "riqtit") -> str:
    return f"{prefix}_{uuid.uuid4().hex}"
