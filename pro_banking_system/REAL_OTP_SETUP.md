# OTP Setup

This project now uses a hard-coded OTP so login works without Twilio or any SMS provider.

## OTP Value

The default OTP is:

```text
123456
```

You can change it in `.env`:

```env
HARDCODED_OTP=123456
```

## Login Flow

1. Register with name, email, phone number, and password.
2. Go to `/login`.
3. Enter the registered phone number.
4. On the OTP page, enter the project OTP.
5. The dashboard opens after the OTP matches.

## Run

```powershell
python run_server.py
```

Open:

```text
http://127.0.0.1:8082/login
```
