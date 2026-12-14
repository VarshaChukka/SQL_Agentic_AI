"""Local protocol tests. Only generated assertions and in-memory delivery transports are used."""
import datetime
import json
import secrets
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
from fastapi import HTTPException
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from google.auth import crypt, jwt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auth import forms, providers


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    def test_normalization(self):
        self.assertEqual(forms.normalize(" User@Example.Com "), ("email","user@example.com"))
        self.assertEqual(forms.normalize("+44 20 7946 0123"), ("phone","+442079460123"))
        for invalid in ("no-at-sign", "020 7946 0123","+12", "a@"):
            with self.assertRaises(HTTPException):
                forms.normalize(invalid)

    async def test_delivery_transports(self):
        code = str(secrets.randbelow(1000000)).zfill(6)
        cfg = SimpleNamespace(smtp_host="fixture.invalid",smtp_port=465,smtp_from="app@example.org",
            smtp_user="fixture",smtp_password=secrets.token_urlsafe(),twilio_account_sid="fixture",
            twilio_auth_token=secrets.token_urlsafe(),twilio_from="+14155552671")
        mail = MagicMock()
        def sms(request):
            self.assertEqual(request.url.host,"api.twilio.com")
            self.assertTrue(code.encode() in request.content)
            return httpx.Response(201)
        client = httpx.AsyncClient(transport=httpx.MockTransport(sms))
        with patch.object(providers,"get_settings",return_value=cfg), patch.object(providers.smtplib,"SMTP_SSL",mail):
            await providers.deliver("email","recipient@example.org",code)
            msg = mail.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertTrue(code in msg.get_content())
            self.assertEqual(msg["To"],"recipient@example.org")
            with patch.object(providers.httpx,"AsyncClient",return_value=client):
                await providers.deliver("phone","+442079460123",code)

    async def test_google_signed_assertion(self):
        key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"fixture")])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().issuer_name(name).subject_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1))
                .not_valid_after(now+datetime.timedelta(hours=1)).sign(key,hashes.SHA256()))
        signer = crypt.RSASigner.from_string(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                                serialization.NoEncryption()),key_id="fixture")
        certs = {"fixture":cert.public_bytes(serialization.Encoding.PEM).decode()}
        claims = {"iss":"https://accounts.google.com","sub":"fixture","aud":"test-client",
                  "iat":int(time.time()),"exp":int(time.time())+300}
        transport = MagicMock(return_value=SimpleNamespace(status=200,data=json.dumps(certs).encode()))
        with patch.object(providers,"GoogleRequest",return_value=transport), patch.object(
                providers,"get_settings",return_value=SimpleNamespace(google_client_id="test-client")):
            result = await providers.google_claims(jwt.encode(signer,claims).decode())
            self.assertEqual(result["sub"],"fixture")
            for altered in ({"aud":"other-client"},{"iss":"https://invalid.example"},{"exp":int(time.time())-1}):
                with self.assertRaises(HTTPException):
                    await providers.google_claims(jwt.encode(signer,{**claims,**altered}).decode())
