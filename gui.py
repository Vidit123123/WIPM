"""CustomTkinter graphical interface for WIPM."""
import queue
import threading
import customtkinter as ctk
import main as core


class WIPMApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("WIPM | Personal AI Assistant")
        self.geometry("1100x760")
        self.minsize(760, 560)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.events = queue.Queue()
        self.busy = False
        self.message_rows = 0
        self.editing_message = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header
        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.grid(row=0, column=0, padx=22, pady=13, sticky="w")
        ctk.CTkLabel(
            brand, text="WIPM", font=ctk.CTkFont(size=27, weight="bold")
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand, text="Personal AI research assistant",
            font=ctk.CTkFont(size=12), text_color=("gray65", "gray65")
        ).pack(anchor="w")

        self.web_status = ctk.CTkLabel(
            header,
            text="● WEB RESEARCH ON" if core.RESEARCH_AVAILABLE
            else "● WEB RESEARCH UNAVAILABLE",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#168a55", "#55d69a") if core.RESEARCH_AVAILABLE
            else ("#b7791f", "#f0b35a")
        )
        self.web_status.grid(row=0, column=1, padx=22, pady=18)

        # Conversation area
        self.chat = ctk.CTkScrollableFrame(
            self, corner_radius=0, fg_color=("gray95", "#17191f")
        )
        self.chat.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        self.chat.grid_columnconfigure(0, weight=1)
        self.chat.grid_columnconfigure(1, weight=1)

        # Composer
        composer = ctk.CTkFrame(self, corner_radius=0)
        composer.grid(row=2, column=0, sticky="ew")
        composer.grid_columnconfigure(0, weight=1)

        self.input = ctk.CTkEntry(
            composer, placeholder_text="Ask WIPM anything...",
            height=46, font=ctk.CTkFont(size=14)
        )
        self.input.grid(row=0, column=0, padx=(18, 9), pady=(13, 8), sticky="ew")
        self.input.bind("<Return>", lambda _event: self.send_message())

        self.send_button = ctk.CTkButton(
            composer, text="Send  ➤", width=105, height=46,
            command=self.send_message
        )
        self.send_button.grid(row=0, column=1, padx=(0, 18), pady=(13, 8))

        controls = ctk.CTkFrame(composer, fg_color="transparent")
        controls.grid(row=1, column=0, columnspan=2, padx=18, pady=(0, 10), sticky="ew")
        controls.grid_columnconfigure(0, weight=1)

        self.status = ctk.CTkLabel(
            controls, text=self.status_text(), anchor="w",
            font=ctk.CTkFont(size=11), text_color=("gray45", "gray65")
        )
        self.status.grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            controls, text="＋ New chat", width=105, height=28,
            command=self.new_chat
        ).grid(row=0, column=1, padx=(6, 0))
        ctk.CTkButton(
            controls, text="Help", width=65, height=28,
            command=lambda: self.add_message("WIPM", core.HELP_TEXT, "system")
        ).grid(row=0, column=2, padx=(6, 0))

        self.add_message(
            "WIPM",
            "Welcome! I'm WIPM, your personal AI research assistant.\n"
            "Ask a question. Web research is always enabled for factual queries.",
            "assistant"
        )
        self.input.focus()
        self.after(100, self.process_events)
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def status_text(self):
        return "Ready  •  Web research always ON  •  Neural model used as fallback"

    def add_message(self, sender, message, kind="assistant"):
        row = ctk.CTkFrame(self.chat, fg_color="transparent")
        row.grid(
            row=self.message_rows, column=0, columnspan=2,
            sticky="ew", padx=18, pady=(12, 2)
        )
        row.grid_columnconfigure(0, weight=1)
        row.grid_columnconfigure(1, weight=1)

        is_user = kind == "user"
        bubble = ctk.CTkFrame(
            row,
            corner_radius=14,
            fg_color=("#dcecff", "#203b5b") if is_user
            else ("white", "#242832") if kind == "assistant"
            else ("#eeeeee", "#30343d")
        )
        bubble.grid(
            row=0, column=1 if is_user else 0,
            sticky="e" if is_user else "w",
            padx=(70, 0) if is_user else (0, 70)
        )

        ctk.CTkLabel(
            bubble, text=sender,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#2563a6", "#8dbfff") if is_user
            else ("#333333", "#aebbd0")
        ).pack(anchor="w", padx=14, pady=(10, 2))

        display_text = str(message).strip()
        research_title = None
        research_source = None

        if kind == "assistant" and display_text.startswith("ARTICLE: "):
            parts = display_text.split("\\n", 2)
            research_title = parts[0].removeprefix("ARTICLE: ").strip()
            if len(parts) > 1 and parts[1].startswith("SOURCE: "):
                research_source = parts[1].removeprefix("SOURCE: ").strip()
                display_text = parts[2].strip() if len(parts) > 2 else ""

        if research_title:
            ctk.CTkLabel(
                bubble, text=research_title,
                font=ctk.CTkFont(size=16, weight="bold"),
                text_color=("#172033", "#f0f2f6"),
                justify="left", anchor="w", wraplength=760
            ).pack(anchor="w", padx=14, pady=(8, 1))
            if research_source:
                ctk.CTkLabel(
                    bubble, text=f"Research source · {research_source}",
                    font=ctk.CTkFont(size=10),
                    text_color=("#55718f", "#8fa8c7")
                ).pack(anchor="w", padx=14, pady=(0, 7))

        ctk.CTkLabel(
            bubble, text=display_text,
            justify="left", anchor="w", wraplength=760,
            font=ctk.CTkFont(size=14),
            text_color=("#172033", "#f0f2f6")
        ).pack(anchor="w", padx=14, pady=(0, 8))

        actions = ctk.CTkFrame(bubble, fg_color="transparent")
        actions.pack(anchor="e", padx=8, pady=(0, 7))
        ctk.CTkButton(
            actions, text="Copy", width=54, height=24,
            corner_radius=7, command=lambda value=str(message): self.copy_message(value)
        ).pack(side="left", padx=3)

        if is_user:
            ctk.CTkButton(
                actions, text="Edit", width=54, height=24,
                corner_radius=7,
                command=lambda value=str(message): self.edit_message(value)
            ).pack(side="left", padx=3)

        self.message_rows += 1
        self.after(50, lambda: self.chat._parent_canvas.yview_moveto(1.0))

    def copy_message(self, message):
        self.clipboard_clear()
        self.clipboard_append(message)
        self.set_status("Message copied to clipboard.")

    def edit_message(self, message):
        if self.busy:
            return
        self.editing_message = message
        self.input.delete(0, "end")
        self.input.insert(0, message)
        self.input.focus()
        self.set_status("Editing message — change it, then press Send.")

    def set_status(self, message):
        self.status.configure(text=message)

    def new_chat(self):
        result = core.command_new()
        for widget in self.chat.winfo_children():
            widget.destroy()
        self.message_rows = 0
        self.add_message("WIPM", result, "system")
        self.set_status(self.status_text())

    def send_message(self):
        if self.busy:
            return
        message = self.input.get().strip()
        if not message:
            return

        self.input.delete(0, "end")
        self.add_message("YOU", message, "user")

        command_result = core.process_command(message)
        if command_result == "EXIT":
            self.close_app()
            return
        if command_result is not None:
            self.add_message("WIPM", command_result, "system")
            self.set_status(self.status_text())
            return

        if self.editing_message is not None:
            old_message = self.editing_message
            if not core.db.edit_last_user_message(
                old_message, message, core.active_chat
            ):
                self.add_message("WIPM", "Couldn't find that message to edit.", "system")
                self.editing_message = None
                return
            self.editing_message = None
            for widget in self.chat.winfo_children():
                widget.destroy()
            self.message_rows = 0
            for role, content, _created_at in core.db.get_messages(core.active_chat):
                self.add_message("YOU" if role == "user" else "WIPM", content,
                                 "user" if role == "user" else "assistant")
        else:
            core.db.save_message("user", message, core.active_chat)

        self.busy = True
        self.input.configure(state="disabled")
        self.send_button.configure(state="disabled")
        self.set_status("WIPM is thinking…")
        self.add_message("WIPM", "Thinking…", "system")
        self.thinking_row = self.message_rows - 1

        threading.Thread(
            target=self.answer_in_background, args=(message,), daemon=True
        ).start()

    def answer_in_background(self, message):
        import contextlib
        import io

        captured = io.StringIO()
        try:
            with contextlib.redirect_stdout(captured):
                answer = core.get_response(message)
            self.events.put(("answer", answer, captured.getvalue()))
        except Exception as error:
            self.events.put(("error", str(error), captured.getvalue()))

    def process_events(self):
        try:
            while True:
                event, result, logs = self.events.get_nowait()

                # Keep technical research logs out of the conversation.
                # Show a concise progress/status line instead.
                log_lines = [line.strip() for line in logs.splitlines() if line.strip()]
                if log_lines:
                    latest = log_lines[-1]
                    if "Researching question" in logs:
                        self.set_status("Searching knowledge sources…")
                    elif "Extracted topic" in logs:
                        topic_line = next(
                            (line for line in log_lines if "Extracted topic:" in line),
                            latest
                        )
                        self.set_status(topic_line.replace("[WIPM]", "").strip())
                    else:
                        self.set_status(latest.replace("[WIPM]", "").strip())

                # Remove the temporary thinking message.
                if hasattr(self, "thinking_row"):
                    children = self.chat.winfo_children()
                    if self.thinking_row < len(children):
                        children[self.thinking_row].destroy()
                    del self.thinking_row

                if event == "answer":
                    self.add_message("WIPM", result, "assistant")
                    core.db.save_message("assistant", str(result), core.active_chat)
                else:
                    self.add_message("WIPM error", result, "system")

                self.busy = False
                self.input.configure(state="normal")
                self.send_button.configure(state="normal")
                self.set_status(self.status_text())
                self.input.focus()
        except queue.Empty:
            pass
        self.after(100, self.process_events)

    def close_app(self):
        try:
            core.db.close()
        finally:
            self.destroy()


def launch():
    WIPMApp().mainloop()


if __name__ == "__main__":
    launch()
