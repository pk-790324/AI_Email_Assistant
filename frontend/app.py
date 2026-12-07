import html
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import gradio as gr


# ============================================================
# CONFIGURATION
# ============================================================

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

REQUEST_TIMEOUT = 30

UI_CSS = """
.gradio-container {
    max-width: 1440px !important;
    margin: auto !important;
    background: #f5f7fb !important;
}

.app-shell {
    max-width: 1240px;
    margin: auto;
    padding: 24px 20px 48px;
}

.app-header {
    background: white;
    border: 1px solid #e5eaf2;
    border-radius: 18px;
    padding: 18px 24px;
    margin-bottom: 24px;
}

.brand-title {
    font-size: 25px !important;
    font-weight: 800 !important;
    letter-spacing: -1px;
    color: #172033;
}

.brand-subtitle {
    color: #64748b;
    font-size: 13px;
}

.hero-card {
    background: linear-gradient(120deg, #eef2ff, #f8faff);
    border: 1px solid #dfe5ff;
    border-radius: 18px;
    padding: 24px;
    margin-bottom: 20px;
}

.hero-card h2 {
    color: #252b55;
    margin-top: 0;
}

.section-card {
    background: white;
    border: 1px solid #e5eaf2;
    border-radius: 16px;
    padding: 20px;
}

.auth-card {
    max-width: 850px;
    margin: 55px auto;
    background: white;
    border: 1px solid #e5eaf2;
    border-radius: 22px;
    padding: 30px;
    box-shadow: 0 12px 35px rgba(15, 23, 42, 0.05);
}

.primary-action button {
    background: #4f46e5 !important;
    color: white !important;
    border: none !important;
}

.primary-action button:hover {
    background: #4338ca !important;
}

.oauth-link {
    display: inline-block;
    padding: 12px 20px;
    border-radius: 10px;
    background: #4f46e5;
    color: white !important;
    text-decoration: none;
    font-weight: 650;
}

.oauth-link:hover {
    background: #4338ca;
}

footer {
    display: none !important;
}

@media (max-width: 768px) {
    .app-shell {
        padding: 12px 8px 28px;
    }

    .app-header {
        padding: 14px;
    }

    .auth-card {
        margin: 15px auto;
        padding: 18px;
    }
}
"""


# ============================================================
# API CLIENT
# ============================================================

class APIError(RuntimeError):
    pass


def api_request(
    path: str,
    method: str = "GET",
    token: str | None = None,
    payload: dict | None = None
) -> dict | list:

    headers = {"Accept": "application/json"}
    data = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(
        f"{API_BASE_URL}{path}",
        data=data,
        headers=headers,
        method=method
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            response_body = response.read()

    except HTTPError as error:
        response_body = error.read()

        try:
            error_payload = json.loads(response_body)
            detail = error_payload.get("detail", error_payload)

        except (json.JSONDecodeError, AttributeError):
            detail = response_body.decode(
                "utf-8",
                errors="replace"
            )

        if isinstance(detail, (dict, list)):
            detail = json.dumps(detail, ensure_ascii=False)

        raise APIError(
            f"API error {error.code}: {detail}"
        ) from None

    except (TimeoutError, URLError) as error:
        reason = getattr(error, "reason", error)

        raise APIError(
            f"Could not reach API at {API_BASE_URL}: {reason}"
        ) from None

    if not response_body:
        return {}

    try:
        return json.loads(response_body)

    except json.JSONDecodeError:
        raise APIError(
            "The API returned an invalid JSON response."
        ) from None


def require_token(token: str | None) -> str:
    if not token:
        raise APIError("Sign in before using this feature.")

    return token


# ============================================================
# AUTHENTICATION
# ============================================================

def register_user(
    full_name: str,
    email: str,
    password: str
):

    try:
        user = api_request(
            "/api/auth/register",
            method="POST",
            payload={
                "full_name": full_name,
                "email": email,
                "password": password
            }
        )

        return (
            f"Account created for {user['email']}. "
            "Please sign in.",
            gr.update(value="")
        )

    except APIError as error:
        return str(error), gr.update()


def login_user(email: str, password: str):

    try:
        response = api_request(
            "/api/auth/login",
            method="POST",
            payload={
                "email": email,
                "password": password
            }
        )

        token = response["access_token"]

        user = api_request(
            "/api/auth/me",
            token=token
        )

        message = (
            f"Signed in as **{user['full_name']}** "
            f"({user['email']})."
        )

        return (
            token,
            user,
            message,
            gr.update(visible=False),
            gr.update(visible=False),
            message,
            gr.update(value="")
        )

    except (APIError, KeyError) as error:

        return (
            "",
            None,
            str(error),
            gr.update(visible=True),
            gr.update(visible=False),
            "",
            gr.update()
        )


def logout_user():

    return (
        "",
        None,
        "Signed out.",
        gr.update(visible=True),
        gr.update(visible=False),
        "",
        gr.update(value=""),
        gr.update(value=""),
        gr.update(value=""),
        gr.update(value=""),
        gr.update(value="")
    )


def application_visibility(token: str | None):
    return gr.update(visible=bool(token))


# ============================================================
# CLEAR USER SESSION DATA
# ============================================================

def clear_service_view():

    empty_accounts = gr.update(
        choices=[],
        value=None
    )

    return (
        "",             # conversation_state
        [],             # chatbot
        "",             # chat_message_input
        None,           # current_draft_state
        "",             # generation_status
        "",             # generated_draft_id
        gr.update(choices=[], value=None),  # draft_selector
        [],             # draft_table
        "",             # draft_list_status
        "",             # edit_recipient
        "",             # edit_subject
        "",             # edit_body
        "professional", # edit_tone
        "",             # draft_status
        "",             # draft_status_state
        "",             # draft_action_status
        empty_accounts, # send_account
        False,          # send_confirmation
        "",             # send_status
        "",             # send_connect_link
        "",             # oauth_link
        "",             # accounts_status
        [],             # accounts_table
        empty_accounts, # connection_test_account
        "",             # connection_status
        [],             # history_output
        "",             # history_status
    )


# ============================================================
# DRAFT MANAGEMENT
# ============================================================

def draft_table_data(drafts: list[dict]):

    rows = [
        [
            draft["id"],
            draft["status"],
            draft["recipient"],
            draft["subject"],
            draft["tone"]
        ]
        for draft in drafts
    ]

    choices = [
        (
            f"#{draft['id']} · {draft['status']} · "
            f"{draft['subject']}",
            draft["id"]
        )
        for draft in drafts
    ]

    return rows, choices


def refresh_drafts(token: str | None):

    try:
        drafts = api_request(
            "/api/email/drafts",
            token=require_token(token)
        )

        rows, choices = draft_table_data(drafts)

        return (
            gr.update(choices=choices, value=None),
            rows,
            f"Loaded {len(drafts)} draft(s)."
        )

    except APIError as error:

        return (
            gr.update(choices=[], value=None),
            [],
            str(error)
        )


def load_draft(
    draft_id: int | None,
    token: str | None
):

    if draft_id is None:
        return (
            "", "", "", "professional",
            "Select a draft to view it.", ""
        )

    try:
        draft = api_request(
            f"/api/email/draft/{int(draft_id)}",
            token=require_token(token)
        )

        message = (
            f"Draft #{draft['id']} · "
            f"Status: **{draft['status']}**"
        )

        return (
            draft["recipient"],
            draft["subject"],
            draft["body"],
            draft["tone"],
            message,
            draft["status"]
        )

    except (APIError, ValueError) as error:

        return (
            "", "", "", "professional",
            str(error), ""
        )


def save_draft(
    draft_id: int | None,
    recipient: str,
    subject: str,
    body: str,
    tone: str,
    token: str | None
):

    if draft_id is None:
        return "Select a draft first.", ""

    try:
        draft = api_request(
            f"/api/email/draft/{int(draft_id)}",
            method="PUT",
            token=require_token(token),
            payload={
                "recipient": recipient,
                "subject": subject,
                "body": body,
                "tone": tone
            }
        )

        return (
            f"Saved draft #{draft['id']}.",
            draft["status"]
        )

    except (APIError, ValueError) as error:
        return str(error), ""


def update_draft_status(
    draft_id: int | None,
    token: str | None,
    action: str
):

    if draft_id is None:
        return "Select a draft first.", ""

    try:
        response = api_request(
            f"/api/email/draft/{int(draft_id)}/{action}",
            method="POST",
            token=require_token(token)
        )

        return (
            response.get("message", "Draft updated."),
            response.get("status", "")
        )

    except (APIError, ValueError) as error:
        return str(error), ""


def approve_draft(
    draft_id: int | None,
    token: str | None
):
    return update_draft_status(
        draft_id,
        token,
        "approve"
    )


def reject_draft(
    draft_id: int | None,
    token: str | None
):
    return update_draft_status(
        draft_id,
        token,
        "reject"
    )


def delete_draft(
    draft_id: int | None,
    token: str | None
):

    if draft_id is None:
        return "Select a draft first."

    try:
        response = api_request(
            f"/api/email/draft/{int(draft_id)}",
            method="DELETE",
            token=require_token(token)
        )

        return response.get(
            "message",
            "Draft deleted."
        )

    except (APIError, ValueError) as error:
        return str(error)





# ============================================================
# AI EMAIL GENERATION
# ============================================================

def draft_chat_message(
    draft: dict,
    updated: bool = False
) -> str:

    recipient = html.escape(
        str(draft.get("recipient", ""))
    )

    subject = html.escape(
        str(draft.get("subject", ""))
    )

    body = html.escape(
        str(draft.get("body", ""))
    )

    tone = html.escape(
        str(draft.get("tone", ""))
    )

    action = "updated" if updated else "saved"

    return (
        f"**Draft #{draft['id']} {action}**\n\n"
        f"**To:** {recipient}\n\n"
        f"**Subject:** {subject}\n\n"
        f"<pre>{body}</pre>\n\n"
        f"**Tone:** {tone}"
    )


def send_generation_message(
    message: str,
    history: list[dict] | None,
    conversation_id: str | None,
    current_draft: dict | None,
    token: str | None
):

    chat_history = list(history or [])

    if not message or not message.strip():

        return (
            chat_history,
            "",
            conversation_id or "",
            current_draft,
            str(current_draft["id"]) if current_draft else "",
            "Enter a message to continue."
        )

    user_message = message.strip()

    chat_history.append({
        "role": "user",
        "content": user_message
    })

    instruction = user_message

    if current_draft:

        instruction = (
            "Revise the current email draft according to "
            "the latest request. Preserve information that "
            "the user did not ask to change.\n\n"

            f"Current draft recipient: "
            f"{current_draft.get('recipient', '')}\n"

            f"Current draft subject: "
            f"{current_draft.get('subject', '')}\n"

            f"Current draft tone: "
            f"{current_draft.get('tone', '')}\n"

            f"Current draft body:\n"
            f"{current_draft.get('body', '')}\n\n"

            f"Latest requested edit:\n{user_message}"
        )

    payload: dict[str, str | int] = {
        "instruction": instruction
    }

    if conversation_id:
        payload["conversation_id"] = conversation_id

    if current_draft:
        payload["draft_id"] = current_draft["id"]

    try:
        response = api_request(
            "/api/email/generate",
            method="POST",
            token=require_token(token),
            payload=payload
        )

    except APIError as error:

        chat_history.append({
            "role": "assistant",
            "content": str(error)
        })

        return (
            chat_history,
            "",
            conversation_id or "",
            current_draft,
            str(current_draft["id"]) if current_draft else "",
            str(error)
        )

    next_conversation_id = (
        response.get("conversation_id")
        or conversation_id
        or ""
    )

    if response.get("status") == "needs_clarification":

        missing = response.get(
            "missing_information",
            []
        )

        assistant_message = response.get(
            "message",
            "I need a little more information."
        )

        if missing:
            assistant_message += (
                "\n\nPlease provide: "
                + ", ".join(missing)
            )

        chat_history.append({
            "role": "assistant",
            "content": assistant_message
        })

        return (
            chat_history,
            "",
            next_conversation_id,
            current_draft,
            str(current_draft["id"]) if current_draft else "",
            assistant_message
        )

    draft = response.get("draft")

    if not draft:

        assistant_message = response.get(
            "message",
            "The API did not return a draft."
        )

        chat_history.append({
            "role": "assistant",
            "content": assistant_message
        })

        return (
            chat_history,
            "",
            next_conversation_id,
            current_draft,
            str(current_draft["id"]) if current_draft else "",
            assistant_message
        )

    chat_history.append({
        "role": "assistant",
        "content": draft_chat_message(
            draft,
            updated=response.get("status") == "draft_updated"
        )
    })

    return (
        chat_history,
        "",
        next_conversation_id,
        draft,
        str(draft["id"]),
        response.get("message", "Draft saved.")
    )


def start_new_conversation():

    return (
        [],
        "",
        "",
        None,
        "",
        "New conversation started. Existing drafts are unchanged."
    )


# ============================================================
# GMAIL INTEGRATION
# ============================================================

def refresh_gmail_accounts(token: str | None):

    try:
        accounts = api_request(
            "/api/gmail/accounts",
            token=require_token(token)
        )

        choices = [
            (
                f"{account['email_address']} "
                f"(ID {account['id']})",
                account["id"]
            )
            for account in accounts
        ]

        message = (
            f"Loaded {len(accounts)} connected Gmail account(s)."
            if accounts
            else "No Gmail accounts connected yet."
        )
        account_rows = [
            [account["id"], account["email_address"]]
            for account in accounts
        ]

        update = gr.update(
            choices=choices,
            value=None
        )

        return update, update, message, account_rows, ""

    except APIError as error:

        empty = gr.update(
            choices=[],
            value=None
        )

        return empty, empty, str(error), [], ""


def google_authorization_link(
    token: str | None,
    label: str = "Continue with Google"
) -> str:
    response = api_request(
        "/api/gmail/connect",
        token=require_token(token)
    )

    if not isinstance(response, dict):
        raise APIError("The API did not return a Google authorization URL.")

    authorization_url = response.get("authorization_url")

    if not isinstance(authorization_url, str) or not authorization_url:
        raise APIError("The API did not return a Google authorization URL.")

    return (
        '<a class="oauth-link" target="_blank" '
        'rel="noopener noreferrer" '
        f'href="{html.escape(authorization_url, quote=True)}">'
        f'{html.escape(label)}</a>'
    )


def connect_gmail(token: str | None):

    try:
        return google_authorization_link(token)

    except APIError as error:
        return str(error)


def test_gmail_connection(
    account_id: int | None,
    token: str | None
) -> str:

    if account_id is None:
        return "Select a connected Gmail account."

    try:
        response = api_request(
            f"/api/gmail/test-connection/{int(account_id)}",
            token=require_token(token)
        )

        return response.get(
            "message",
            "Gmail connection is ready."
        )

    except (APIError, ValueError) as error:
        return str(error)


def send_draft(
    draft_id: int | None,
    account_id: int | None,
    confirmed: bool,
    token: str | None
):

    if draft_id is None:
        return "Select a draft first.", False, ""

    if account_id is None:
        try:
            accounts = api_request(
                "/api/gmail/accounts",
                token=require_token(token)
            )

            if not isinstance(accounts, list):
                raise APIError("Could not load connected Gmail accounts.")

            if accounts:
                return "Select a connected Gmail account first.", False, ""

            authorization_link = google_authorization_link(token)

            return (
                "No Gmail account is connected. Connect one with Google, "
                "then return here, refresh your accounts, and try sending "
                "again.",
                False,
                authorization_link
            )

        except APIError as error:
            return str(error), False, ""

    if not confirmed:
        return (
            "Confirm the send checkbox before sending.",
            False,
            ""
        )

    try:
        response = api_request(
            f"/api/email/draft/{int(draft_id)}"
            f"/send/{int(account_id)}",
            method="POST",
            token=require_token(token)
        )

        return (
            f"{response.get('message', 'Email sent.')}"
            f" Draft #{response.get('draft_id')} "
            f"is now {response.get('status')}.",
            False,
            ""
        )

    except (APIError, ValueError) as error:
        return str(error), False, ""


# ============================================================
# EMAIL HISTORY
# ============================================================

def refresh_history(token: str | None):

    try:
        return api_request(
            "/api/email/history",
            token=require_token(token)
        )

    except APIError as error:
        return {"error": str(error)}


def refresh_history_view(token: str | None):

    response = refresh_history(token)

    if "error" in response:
        return [], response["error"]

    emails = response.get("emails", [])

    rows = [
        [
            email.get("id"),
            email.get("sent_at"),
            email.get("recipient"),
            email.get("subject"),
            email.get("status"),
            email.get("gmail_message_id")
        ]
        for email in emails
    ]

    return (
        rows,
        f"Showing {len(rows)} sent email(s)."
    )


# ============================================================
# GRADIO USER INTERFACE
# ============================================================

def build_ui() -> gr.Blocks:

    with gr.Blocks(title="AI Email Assistant") as demo:

        # --------------------------------
        # Application state
        # --------------------------------

        token_state = gr.State("")
        profile_state = gr.State(None)

        conversation_state = gr.State("")
        current_draft_state = gr.State(None)

        # =================================
        # AUTHENTICATION PAGE
        # =================================

        with gr.Column(
            visible=True,
            elem_id="auth-page",
            elem_classes=["auth-card"]
        ) as auth_page:

            gr.Markdown(
                """
                # ✉️ AI Email Assistant

                ### Your intelligent email workspace

                Create professional emails, manage drafts,
                and send approved emails directly through Gmail.
                """
            )

            auth_status = gr.Markdown(
                "Welcome! Sign in to continue."
            )

            with gr.Tabs():

                # Sign in
                with gr.Tab("Sign in"):

                    login_email = gr.Textbox(
                        label="Email address",
                        placeholder="you@example.com",
                        type="email"
                    )

                    login_password = gr.Textbox(
                        label="Password",
                        type="password"
                    )

                    login_button = gr.Button(
                        "Sign in",
                        variant="primary",
                        elem_classes=["primary-action"]
                    )

                # Registration
                with gr.Tab("Create account"):

                    register_name = gr.Textbox(
                        label="Full name",
                        placeholder="Your name"
                    )

                    register_email = gr.Textbox(
                        label="Email address",
                        placeholder="you@example.com",
                        type="email"
                    )

                    register_password = gr.Textbox(
                        label="Password",
                        type="password"
                    )

                    register_button = gr.Button(
                        "Create account",
                        variant="primary",
                        elem_classes=["primary-action"]
                    )

                    register_status = gr.Markdown()

        # =================================
        # MAIN APPLICATION
        # =================================

        with gr.Column(
            visible=False,
            elem_classes=["app-shell"]
        ) as application:

            # Application header
            with gr.Row(
                elem_classes=["app-header"],
                equal_height=True
            ):

                with gr.Column(scale=5):

                    gr.Markdown(
                        """
                        <div class="brand-title">
                            ✉️ AI Email Assistant
                        </div>
                        <div class="brand-subtitle">
                            AI-powered email management workspace
                        </div>
                        """
                    )

                with gr.Column(scale=3):
                    session_status = gr.Markdown(
                        "Not signed in."
                    )

                with gr.Column(scale=1, min_width=100):
                    logout_button = gr.Button("Sign out")

            # Welcome section
            gr.Markdown(
                """
                <div class="hero-card">
                    <h2>Welcome to your email workspace 👋</h2>
                    <p>
                        Draft smarter with AI, review your messages,
                        connect Gmail, and track sent emails
                        from one place.
                    </p>
                </div>
                """
            )

            # =================================
            # WORKSPACE TABS
            # =================================

            with gr.Tabs():

                # ---------------------------------
                # COMPOSE TAB
                # ---------------------------------

                with gr.Tab("✍️ Compose"):

                    gr.Markdown("## Create an email")

                    gr.Markdown(
                        "Describe what you want to communicate. "
                        "The AI assistant will prepare a draft for review."
                    )

                    with gr.Row():

                        # AI writer
                        with gr.Column(
                            scale=1,
                            elem_classes=["section-card"]
                        ):

                            gr.Markdown("### 🤖 AI email writer")

                            chatbot = gr.Chatbot(
                                label="Conversation",
                                height=430
                            )

                            chat_message_input = gr.Textbox(
                                label="Your instruction",
                                placeholder=(
                                    "Example: Write a professional "
                                    "internship application email..."
                                ),
                                lines=3
                            )

                            with gr.Row():

                                send_message_button = gr.Button(
                                    "Generate / Revise",
                                    variant="primary",
                                    elem_classes=["primary-action"]
                                )

                                new_conversation_button = gr.Button(
                                    "New conversation"
                                )

                            generation_status = gr.Markdown()

                            generated_draft_id = gr.Textbox(
                                label="Current draft ID",
                                interactive=False
                            )

                # ---------------------------------
                # DRAFTS TAB
                # ---------------------------------

                with gr.Tab("📂 Drafts"):

                    gr.Markdown("## Draft management")

                    gr.Markdown(
                        "Select a draft to review, edit, approve, "
                        "reject, or send."
                    )

                    with gr.Row():

                        with gr.Column(
                            scale=4,
                            elem_classes=["section-card"]
                        ):

                            gr.Markdown("### Your drafts")

                            refresh_drafts_button = gr.Button(
                                "↻ Refresh drafts"
                            )

                            draft_list_status = gr.Markdown()

                            draft_table = gr.Dataframe(
                                headers=[
                                    "ID",
                                    "Status",
                                    "Recipient",
                                    "Subject",
                                    "Tone"
                                ],
                                datatype=[
                                    "number",
                                    "str",
                                    "str",
                                    "str",
                                    "str"
                                ],
                                interactive=False,
                                wrap=True,
                                label="Draft list"
                            )

                            draft_selector = gr.Dropdown(
                                choices=[],
                                label="Choose a draft",
                                type="value"
                            )

                            draft_status = gr.Markdown()

                        with gr.Column(
                            scale=6,
                            elem_classes=["section-card"]
                        ):

                            gr.Markdown("### Edit selected draft")

                            draft_status_state = gr.State("")

                            edit_recipient = gr.Textbox(
                                label="Recipient"
                            )

                            edit_subject = gr.Textbox(
                                label="Subject"
                            )

                            edit_body = gr.Textbox(
                                label="Email body",
                                lines=10
                            )

                            edit_tone = gr.Dropdown(
                                choices=[
                                    "professional",
                                    "friendly",
                                    "formal",
                                    "casual",
                                    "persuasive"
                                ],
                                value="professional",
                                label="Tone"
                            )

                            with gr.Row():

                                save_button = gr.Button(
                                    "Save changes"
                                )

                                approve_button = gr.Button(
                                    "Approve",
                                    variant="primary",
                                    elem_classes=["primary-action"]
                                )

                                reject_button = gr.Button(
                                    "Reject",
                                    variant="stop"
                                )

                            delete_button = gr.Button(
                                "Delete draft",
                                variant="stop"
                            )

                            draft_action_status = gr.Markdown()

                    # Sending section
                    with gr.Accordion(
                        "🚀 Send an approved email",
                        open=False
                    ):

                        gr.Markdown(
                            """
                            **Before sending:** Review the recipient,
                            subject, and body. This action sends
                            a real email.
                            """
                        )

                        send_account = gr.Dropdown(
                            choices=[],
                            label="Send from Gmail account",
                            type="value"
                        )

                        send_confirmation = gr.Checkbox(
                            label=(
                                "I have reviewed this email "
                                "and confirm sending."
                            )
                        )

                        send_button = gr.Button(
                            "Send approved email",
                            variant="primary",
                            elem_classes=["primary-action"]
                        )

                        send_status = gr.Markdown()
                        send_connect_link = gr.HTML()

                # ---------------------------------
                # GMAIL TAB
                # ---------------------------------

                with gr.Tab("📧 Gmail"):

                    gr.Markdown("## Gmail integration")

                    gr.Markdown(
                        "Connect your Google account to send "
                        "approved emails through the Gmail API."
                    )

                    with gr.Row():

                        with gr.Column(
                            scale=1,
                            elem_classes=["section-card"]
                        ):

                            gr.Markdown("### Connect Gmail")

                            connect_button = gr.Button(
                                "Connect Google account",
                                variant="primary",
                                elem_classes=["primary-action"]
                            )

                            oauth_link = gr.HTML()

                            gr.Markdown(
                                "After Google authorization, return "
                                "here and refresh your account list."
                            )

                        with gr.Column(
                            scale=1,
                            elem_classes=["section-card"]
                        ):

                            gr.Markdown("### Connected accounts")

                            refresh_accounts_button = gr.Button(
                                "Refresh accounts"
                            )

                            accounts_status = gr.Markdown()

                            accounts_table = gr.Dataframe(
                                headers=["Account ID", "Email address"],
                                datatype=["number", "str"],
                                interactive=False,
                                label="Connected Gmail accounts"
                            )

                    with gr.Column(elem_classes=["section-card"]):

                        gr.Markdown("### Test Gmail connection")

                        connection_test_account = gr.Dropdown(
                            choices=[],
                            label="Select Gmail account",
                            type="value"
                        )

                        test_connection_button = gr.Button(
                            "Test connection"
                        )

                        connection_status = gr.Markdown()

                # ---------------------------------
                # HISTORY TAB
                # ---------------------------------

                with gr.Tab("🕘 History"):

                    gr.Markdown("## Sent email history")

                    gr.Markdown(
                        "Review emails successfully recorded "
                        "as sent by your application."
                    )

                    refresh_history_button = gr.Button(
                        "↻ Refresh history"
                    )

                    history_status = gr.Markdown()

                    history_output = gr.Dataframe(
                        headers=[
                            "ID",
                            "Sent at",
                            "Recipient",
                            "Subject",
                            "Status",
                            "Gmail message ID"
                        ],
                        datatype=[
                            "number",
                            "str",
                            "str",
                            "str",
                            "str",
                            "str"
                        ],
                        interactive=False,
                        wrap=True,
                        label="Email history"
                    )

        # =================================
        # AUTHENTICATION EVENTS
        # =================================

        login_button.click(
            login_user,
            inputs=[
                login_email,
                login_password
            ],
            outputs=[
                token_state,
                profile_state,
                auth_status,
                auth_page,
                application,
                session_status,
                login_password
            ]
        ).then(
            clear_service_view,
            outputs=[
                conversation_state,
                chatbot,
                chat_message_input,
                current_draft_state,
                generation_status,
                generated_draft_id,
                draft_selector,
                draft_table,
                draft_list_status,
                edit_recipient,
                edit_subject,
                edit_body,
                edit_tone,
                draft_status,
                draft_status_state,
                draft_action_status,
                send_account,
                send_confirmation,
                send_status,
                send_connect_link,
                oauth_link,
                accounts_status,
                accounts_table,
                connection_test_account,
                connection_status,
                history_output,
                history_status
            ]
        ).then(
            refresh_gmail_accounts,
            inputs=[token_state],
            outputs=[
                send_account,
                connection_test_account,
                accounts_status,
                accounts_table,
                send_connect_link
            ]
        ).then(
            application_visibility,
            inputs=[token_state],
            outputs=[application]
        )

        register_button.click(
            register_user,
            inputs=[
                register_name,
                register_email,
                register_password
            ],
            outputs=[
                register_status,
                register_password
            ]
        )

        logout_button.click(
            logout_user,
            outputs=[
                token_state,
                profile_state,
                auth_status,
                auth_page,
                application,
                session_status,
                login_email,
                login_password,
                register_name,
                register_email,
                register_password
            ]
        ).then(
            clear_service_view,
            outputs=[
                conversation_state,
                chatbot,
                chat_message_input,
                current_draft_state,
                generation_status,
                generated_draft_id,
                draft_selector,
                draft_table,
                draft_list_status,
                edit_recipient,
                edit_subject,
                edit_body,
                edit_tone,
                draft_status,
                draft_status_state,
                draft_action_status,
                send_account,
                send_confirmation,
                send_status,
                send_connect_link,
                oauth_link,
                accounts_status,
                accounts_table,
                connection_test_account,
                connection_status,
                history_output,
                history_status
            ]
        )

        # =================================
        # AI COMPOSE EVENTS
        # =================================

        generation_inputs = [
            chat_message_input,
            chatbot,
            conversation_state,
            current_draft_state,
            token_state
        ]

        generation_outputs = [
            chatbot,
            chat_message_input,
            conversation_state,
            current_draft_state,
            generated_draft_id,
            generation_status
        ]

        send_message_button.click(
            send_generation_message,
            inputs=generation_inputs,
            outputs=generation_outputs
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        chat_message_input.submit(
            send_generation_message,
            inputs=generation_inputs,
            outputs=generation_outputs
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        new_conversation_button.click(
            start_new_conversation,
            outputs=[
                chatbot,
                chat_message_input,
                conversation_state,
                current_draft_state,
                generated_draft_id,
                generation_status
            ]
        )

        # =================================
        # DRAFT EVENTS
        # =================================

        refresh_drafts_button.click(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        draft_selector.change(
            load_draft,
            inputs=[
                draft_selector,
                token_state
            ],
            outputs=[
                edit_recipient,
                edit_subject,
                edit_body,
                edit_tone,
                draft_status,
                draft_status_state
            ]
        )

        save_button.click(
            save_draft,
            inputs=[
                draft_selector,
                edit_recipient,
                edit_subject,
                edit_body,
                edit_tone,
                token_state
            ],
            outputs=[
                draft_action_status,
                draft_status_state
            ]
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        approve_button.click(
            approve_draft,
            inputs=[
                draft_selector,
                token_state
            ],
            outputs=[
                draft_action_status,
                draft_status_state
            ]
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        reject_button.click(
            reject_draft,
            inputs=[
                draft_selector,
                token_state
            ],
            outputs=[
                draft_action_status,
                draft_status_state
            ]
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        delete_button.click(
            delete_draft,
            inputs=[
                draft_selector,
                token_state
            ],
            outputs=[draft_action_status]
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        )

        send_button.click(
            send_draft,
            inputs=[
                draft_selector,
                send_account,
                send_confirmation,
                token_state
            ],
            outputs=[
                send_status,
                send_confirmation,
                send_connect_link
            ]
        ).then(
            refresh_drafts,
            inputs=[token_state],
            outputs=[
                draft_selector,
                draft_table,
                draft_list_status
            ]
        ).then(
            refresh_history_view,
            inputs=[token_state],
            outputs=[
                history_output,
                history_status
            ]
        )

        # =================================
        # GMAIL EVENTS
        # =================================

        connect_button.click(
            connect_gmail,
            inputs=[token_state],
            outputs=[oauth_link]
        )

        refresh_accounts_button.click(
            refresh_gmail_accounts,
            inputs=[token_state],
            outputs=[
                send_account,
                connection_test_account,
                accounts_status,
                accounts_table,
                send_connect_link
            ]
        )

        test_connection_button.click(
            test_gmail_connection,
            inputs=[
                connection_test_account,
                token_state
            ],
            outputs=[connection_status]
        )

        # =================================
        # HISTORY EVENTS
        # =================================

        refresh_history_button.click(
            refresh_history_view,
            inputs=[token_state],
            outputs=[
                history_output,
                history_status
            ]
        )

    return demo


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

def main():

    demo = build_ui()

    demo.launch(
        server_name=os.getenv(
            "GRADIO_SERVER_NAME",
            "127.0.0.1"
        ),
        server_port=int(
            os.getenv("GRADIO_SERVER_PORT", "7861")
        ),
        theme=gr.themes.Soft(),
        css=UI_CSS,
        share=True
    )


if __name__ == "__main__":
    main()
