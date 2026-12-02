import os

import gradio as gr


def main() -> None:
    with gr.Blocks(title="Email Agent") as demo:
        gr.Markdown(
            "# Email Agent\n\n"
            "This is a placeholder interface. Email processing is not implemented."
        )

    demo.launch(
        server_name=os.getenv("GRADIO_SERVER_NAME", "127.0.0.1"),
        server_port=7860,
    )


if __name__ == "__main__":
    main()