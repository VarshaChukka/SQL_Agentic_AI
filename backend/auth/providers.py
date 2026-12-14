import asyncio
import smtplib
import ssl
from email.message import EmailMessage

import httpx
from fastapi import HTTPException
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token

from config import get_settings


def available(kind):
    cfg = get_settings()
    if kind == "email":
        return bool(cfg.smtp_host and cfg.smtp_from)
    return bool(cfg.twilio_account_sid and cfg.twilio_auth_token and cfg.twilio_from)


async def email_message(destination, subject, body):
    cfg = get_settings()
    def send():
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = cfg.smtp_from, destination, subject
        message.set_content(body)
        with smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=ssl.create_default_context(), timeout=10) as smtp:
            if cfg.smtp_user:
                smtp.login(cfg.smtp_user, cfg.smtp_password)
            smtp.send_message(message)
    await asyncio.to_thread(send)


async def deliver(kind, destination, code):
    cfg = get_settings()
    body = f"Your SQL Agent verification code is {code}. It expires in 10 minutes."
    if kind == "email":
        await email_message(destination,"SQL Agent verification",body)
    else:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{cfg.twilio_account_sid}/Messages.json"
        async with httpx.AsyncClient(timeout=10) as client:
            result = await client.post(url, auth=(cfg.twilio_account_sid,cfg.twilio_auth_token),
                data={"From":cfg.twilio_from,"To":destination,"Body":body})
            result.raise_for_status()


async def google_claims(credential):
    try:
        return await asyncio.to_thread(id_token.verify_oauth2_token, credential, GoogleRequest(),
                                       get_settings().google_client_id)
    except Exception:
        raise HTTPException(401, "Google verification failed.") from None
