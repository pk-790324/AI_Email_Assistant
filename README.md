# Email Agent

Email Agent is a web app for drafting, reviewing, and sending email with Gmail. It uses FastAPI for the API, Gradio for the UI, Groq for AI-generated drafts, PostgreSQL for application data and LangGraph state, and Redis for Google OAuth state.

## Features

- Register and sign in with a password-protected account.
- Generate email drafts with Groq and refine drafts in the same conversation.
- Review, edit, approve, reject, and delete drafts.
- Connect Gmail using Google OAuth, then send approved drafts.
- View sent-email history.
- Keep each user's drafts, connected Gmail accounts, and send history scoped to that user.

## Quick start with Docker Compose

Docker Compose is the recommended way to run the complete app. You need Docker Desktop (or Docker Engine with the Compose plugin), Python 3.11 or newer for generating local keys, and a Groq API key to generate drafts.

1. Clone the repository and enter the project directory:

   ```sh
   git clone https://github.com/pk-790324/Email_Agent.git
   cd Email_Agent
   ```

2. Create your local environment file:

   **Windows PowerShell**

   ```powershell
   Copy-Item .env.example .env
   ```

   **macOS/Linux**

   ```sh
   cp .env.example .env
   ```

3. Generate local encryption and signing keys. This command uses only Python's standard library:

   ```sh
   python -c "import base64,secrets; print('FERNET_KEY=' + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()); print('JWT_SECRET_KEY=' + secrets.token_urlsafe(32))"
   ```

   Copy the two generated values into the matching fields in `.env`. Never use these local values in production or commit your `.env` file.

4. Open `.env` and set `GROQ_API_KEY` to an API key from [Groq](https://console.groq.com/keys). The default `GROQ_MODEL` is `openai/gpt-oss-120b`.

   Gmail connection is optional. To enable it, fill in `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` as described in [Google OAuth setup](#google-oauth-setup). The `.env.example` contains a local-only PostgreSQL password; change it if you expose the database beyond your machine.

5. Build and start the services:

   ```sh
   docker compose up --build
   ```

6. Open:

   - Gradio app: <http://localhost:7860>
   - FastAPI docs: <http://localhost:8000/docs>
   - API health: <http://localhost:8000/health>
   - Database health: <http://localhost:8000/health/database>
   - Redis health: <http://localhost:8000/health/redis>

Register an app account in the UI. Draft generation requires a working Groq API key. Sending requires a connected Gmail account.

Stop the services with `Ctrl+C`. The PostgreSQL and Redis data are stored in Docker volumes and persist across restarts. To stop and remove the containers while keeping data, run `docker compose down`. To also permanently delete the database and Redis volumes, run `docker compose down -v`.

## Run without Docker for the app

This option still uses Docker for PostgreSQL and Redis. Start Docker first, then follow these steps from the repository root.

1. Copy `.env.example` to `.env`, generate the keys as above, and set `GROQ_API_KEY`.
2. Start only the database and cache:

   ```sh
   docker compose up -d postgres redis
   ```

3. Create and activate a virtual environment, then install dependencies:

   **Windows PowerShell**

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

   **macOS/Linux**

   ```sh
   python3.11 -m venv .venv
   source .venv/bin/activate
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

4. In one terminal, start the API:

   ```sh
   uvicorn app.main:app --reload
   ```

5. In another terminal, with the same virtual environment active, start the UI:

   ```sh
   python -m frontend.app
   ```

   The UI will be at <http://127.0.0.1:7861>. It connects to the API at `http://127.0.0.1:8000` by default. Set `API_BASE_URL` to change the API address.

## Google OAuth setup

To connect Gmail:

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project and enable the Gmail API.
2. Configure the OAuth consent screen. While the app is in testing mode, add your Google account as a test user.
3. Create an OAuth client ID of type **Web application**.
4. Add this exact local callback URL under **Authorized redirect URIs**:

   ```text
   http://localhost:8000/api/gmail/callback
   ```

5. Put the client ID and client secret in `.env`:

   ```dotenv
   GOOGLE_CLIENT_ID=your-client-id
   GOOGLE_CLIENT_SECRET=your-client-secret
   GOOGLE_REDIRECT_URI=http://localhost:8000/api/gmail/callback
   ```

The app requests the OpenID Connect identity, email address, and Gmail send scopes. After connecting, return to the UI and refresh the Gmail account list. For a hosted deployment, use the HTTPS callback URL of your backend both in the environment variable and in Google's authorized redirect URI list.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `GROQ_API_KEY` | Groq API key; required for generating drafts. |
| `GROQ_MODEL` | Groq model name; defaults to `openai/gpt-oss-120b`. |
| `APP_NAME` | API title and application name. |
| `APP_ENV` | Use `development` locally and `production` when using production connection URLs. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | PostgreSQL credentials and database name. Compose uses these to initialize its database. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Local API connection to PostgreSQL. Compose overrides these inside the backend container. |
| `DATABASE_URL` | Production PostgreSQL URL. Set this with `APP_ENV=production`; local development uses the `POSTGRES_*` settings. |
| `REDIS_URL` | Redis connection URL. Local development defaults to `redis://localhost:6380/0`; Compose supplies its internal Redis URL. |
| `REDIS_PORT` | Local Redis port, defaulting to `6380`. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google OAuth web client credentials; required only for Gmail connection and sending. |
| `GOOGLE_REDIRECT_URI` | OAuth callback URL. It must exactly match the URI registered in Google Cloud. |
| `FERNET_KEY` | Fernet key used to encrypt stored Gmail refresh tokens. Generate a unique key before starting the app. |
| `JWT_SECRET_KEY` | Secret used to sign login tokens. Generate a unique key before starting the app. |
| `JWT_ALGORITHM` | JWT signing algorithm; defaults to `HS256`. |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Login token lifetime in minutes; defaults to `30`. |

Keep `.env` private. Do not reuse the sample PostgreSQL password or publish your Groq, Google, JWT, or Fernet credentials. Changing `FERNET_KEY` makes previously stored Gmail refresh tokens undecryptable.

## Using the app

1. Register or sign in.
2. In **Compose**, describe the email you need. If the recipient or intent is unclear, the assistant asks for clarification. Continue in the same conversation to refine its draft.
3. In **Drafts**, select a draft to edit, approve, or reject it.
4. To send, connect Gmail if needed, select an approved draft and Gmail account, confirm the send action, and click **Send email**. A sent draft cannot be sent again.
5. Review sends recorded by the app in **History**.

## API endpoints

Interactive API documentation is available at `/docs` while the backend is running.

| Area | Routes |
| --- | --- |
| Authentication | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Drafts | `GET /api/email/drafts`, `GET /api/email/draft/{draft_id}`, `PUT /api/email/draft/{draft_id}`, `DELETE /api/email/draft/{draft_id}` |
| Draft workflow | `POST /api/email/generate`, `POST /api/email/draft/{draft_id}/approve`, `POST /api/email/draft/{draft_id}/reject`, `POST /api/email/draft/{draft_id}/send/{gmail_account_id}` |
| Gmail | `GET /api/gmail/connect`, `GET /api/gmail/callback`, `GET /api/gmail/accounts`, `GET /api/gmail/test-connection/{gmail_account_id}` |
| Send history | `GET /api/email/history` |

`POST /api/email/generate` accepts an `instruction`, an optional `conversation_id`, and an optional `draft_id`. The first successful turn saves a draft; a follow-up in the same conversation updates that draft.

## Project layout

```text
app/
  agents/       LangGraph email drafting workflow
  api/          FastAPI authentication, email, and Gmail routes
  legal/        Home, privacy, and terms pages served by the API
  schemas/      Request and response models
  services/     AI generation, auth, drafts, encryption, Gmail, and OAuth
  config.py     Environment configuration
  database.py   PostgreSQL engine, ORM session, and checkpoint URL
  main.py       FastAPI app, startup, routers, and health endpoints
  models.py     SQLAlchemy database models
  redis_client.py
frontend/
  app.py        Gradio user interface
docker-compose.yml
Dockerfile.backend
Dockerfile.frontend
.env.example   Local configuration template
pyproject.toml  Python project metadata and dependencies
requirements.txt
uv.lock
```

## Deployment notes

For a hosted deployment, configure a persistent PostgreSQL database and Redis service, and provide their connection URLs as environment variables. Set `APP_ENV=production`, `DATABASE_URL`, and `REDIS_URL`; also provide unique `FERNET_KEY` and `JWT_SECRET_KEY` values. Register the hosted HTTPS OAuth callback URL with Google. Never use the local example credentials in a public deployment.

The Gradio launch configuration currently enables Gradio's share link. Treat that link as public and use only non-sensitive demo data when sharing it.
