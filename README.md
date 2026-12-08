# IntraSocial — LAN-Based Internal Social Media Platform

IntraSocial is a Python-based internal social network designed for teams sharing a Local Area Network (LAN). It provides a responsive Streamlit web interface backed by an async FastAPI REST API, SQLite (WAL mode), JWT authentication, and genuine End-to-End Encrypted (E2EE) private messaging.

## Features

- **User Accounts & Editable Profiles**: Argon2id password hashing, JWT Bearer sessions, customizable display name, department, status, bio, and avatar color.
- **Social Feed**: Create, edit, and delete posts (strictly enforced to post authors), toggle likes, add/delete comments, filter by category, and search posts.
- **Generator-Powered Batch Feed**: Posts are yielded in bounded batches (`iter_feed_batches`) using cursor pagination instead of loading the entire database into memory.
- **E2EE Private Messaging**: Messages are encrypted using **X25519** ephemeral key agreement + **HKDF-SHA256** + **AES-256-GCM** with authenticated AAD (`cryptography`). Neither the database nor the REST API ever receives plaintext message bodies.
- **People Directory**: Search colleagues by name, username, or department and jump directly to their posts or an encrypted chat.
- **Near-Real-Time Updates**: Live chat threads and feed update indicators refresh automatically via Streamlit fragments.

## Windows Setup (Command Prompt)

```cmd
cd /d c:\Users\asus\OneDrive\Social
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and set a strong random `JWT_SECRET_KEY`.

### Optional: Enable HTTPS for LAN Deployment

```cmd
python scripts\generate_certs.py
```

Then update `.env`:
```ini
TLS_ENABLED=true
API_BASE_URL=https://127.0.0.1:8000
```

## Running the Application

### Option A: One-Click Combined Launcher
Double-click `start_intrasocial.bat` (or run it from CMD) to start both FastAPI and Streamlit minimized and display your LAN URL. To stop both servers cleanly, run `stop_intrasocial.bat`.

### Option B: Auto-Start When Signing In to Windows
Run once from Command Prompt (or double-click):
```cmd
scripts\install_autostart.bat
```
This registers `IntraSocialAutoStart` in Windows Task Scheduler so IntraSocial launches automatically whenever you sign in after a reboot. To remove auto-start later, run `scripts\uninstall_autostart.bat`.

### Option C: Manual Start (Two CMD Windows)

**Terminal 1 — Start FastAPI Backend:**
```cmd
cd /d c:\Users\asus\OneDrive\Social
venv\Scripts\activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
*(Or simply run `run_api.bat`)*

**Terminal 2 — Start Streamlit Frontend:**
```cmd
cd /d c:\Users\asus\OneDrive\Social
venv\Scripts\activate
streamlit run frontend\streamlit_app.py --server.address 0.0.0.0 --server.port 8501
```
*(Or simply run `run_ui.bat`)*

**Find Shareable LAN URLs:**
```cmd
python scripts\network_info.py
```

### Windows Firewall (For Other Devices on the Same LAN)

If other laptops or phones on the same Wi-Fi/LAN cannot reach port `8501`, allow Python/port `8501` through Windows Defender Firewall (Admin CMD):
```cmd
netsh advfirewall firewall add rule name="IntraSocial UI" dir=in action=allow protocol=TCP localport=8501
```
*(Clients only need access to port `8501` because the Streamlit server talks to FastAPI locally on port `8000`. Open port `8000` only if external LAN scripts will call the REST API directly.)*

## Running Tests

```cmd
cd /d c:\Users\asus\OneDrive\Social
venv\Scripts\activate
pytest -v
```

## Security Architecture & LAN Limitations

- **Password & Key Security**: Passwords are hashed with **Argon2id**. Each user also receives an **X25519** keypair whose private key is wrapped with **AES-256-GCM** using a key derived from their password via Argon2id.
- **E2EE Messaging**: Each message generates a fresh 256-bit random DEK and ephemeral X25519 keypair, wrapping the DEK separately for both recipient and sender. Tampering with ciphertext or metadata causes AES-GCM tag verification to fail.
- **Known LAN / Streamlit Limitations**:
  1. **Host-Trusted Active Session**: Because Streamlit renders UI logic in Python on the host machine, the host server's RAM temporarily holds the user's unlocked X25519 key while that user is signed in.
  2. **Self-Signed Certificate Warning**: On a private LAN without a domain/CA, browsers warn once on self-signed HTTPS certificates.
  3. **HTTP Risk**: Without `TLS_ENABLED=true`, LAN traffic is unencrypted on the local network segment.
  4. **No Password-Recovery Decryption**: If a user forgets their password, E2EE ensures old messages cannot be decrypted without the original password.
