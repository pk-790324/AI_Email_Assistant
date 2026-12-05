# Email Agent

Email Agent helps you draft, review, and send emails through Gmail.

## Run the application

1. Copy `.env.example` to `.env` and configure the database, Redis, AI, and Google OAuth settings.
2. Start the services from the repository root:

   ```powershell
   docker compose up --build
   ```

3. Open the Gradio UI at <http://localhost:7860>. The FastAPI documentation is available at <http://localhost:8000/docs>.

When running the frontend directly with `uv run frontend/app.py`, it binds to <http://127.0.0.1:7861> by default to avoid conflicting with the Docker-published port. Set `GRADIO_SERVER_PORT` to override it.

The UI uses `API_BASE_URL` to reach FastAPI. Docker Compose sets it to `http://backend:8000`; when running the UI outside Docker, it defaults to `http://127.0.0.1:8000`.

## Use the UI

1. Register or sign in at the top of the page.
2. In **Compose**, generate a draft with the AI writer. Continue in the same AI conversation for clarifications and edits; edits update that conversation's draft in place. Start a new conversation to create a separate draft.
3. In **Drafts**, refresh and select your draft. Edit, approve, or reject drafts that are still in `draft` status.
4. To send, select an approved draft and Gmail account, then check the confirmation box and click **Send email**. If no Gmail account is connected, the send panel offers a Google authorization link. Complete authorization, return to the UI, refresh the connected-account list, select the account, and try sending again. A sent draft cannot be sent again.
5. View sends recorded by the application in **History**.

Draft and Gmail-account listings and draft actions are scoped to the signed-in user. The UI keeps the access token in Gradio session state and does not display it.

## API routes used by the UI

| Area | Routes |
| --- | --- |
| Authentication | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Drafts | `GET /api/email/drafts`, `GET /api/email/draft/{draft_id}`, `PUT /api/email/draft/{draft_id}`, `DELETE /api/email/draft/{draft_id}` |
| Draft workflow | `POST /api/email/generate`, `POST /api/email/draft/{draft_id}/approve`, `POST /api/email/draft/{draft_id}/reject`, `POST /api/email/draft/{draft_id}/send/{gmail_account_id}` |
| Gmail | `GET /api/gmail/connect`, `GET /api/gmail/callback`, `GET /api/gmail/accounts`, `GET /api/gmail/test-connection/{gmail_account_id}` |
| History | `GET /api/email/history` |

The Google OAuth callback is opened by Google in the browser; after it reports success, return to the UI and refresh connected accounts.

`POST /api/email/generate` accepts `instruction`, `conversation_id`, and an optional `draft_id`. The first successful turn creates a draft; later turns in the same UI conversation send that draft ID and update the same draft. A clarification turn keeps the conversation ID but does not create a draft.
