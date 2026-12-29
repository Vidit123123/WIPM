"""CustomTkinter graphical interface for WIPM, neon blue theme."""
import queue
import threading

import customtkinter as ctk

import main as core
import hardware_analyzer
import model_manager

BG = "#05070f"
PANEL = "#0a0f1f"
CARD = "#0f172e"
USER_CARD = "#0b2a4a"
NEON = "#00d4ff"
NEON_HOVER = "#5ce6ff"
EDGE = "#12507a"
TEXT = "#e8f6ff"
MUTED = "#7f9bb8"


def neon_button(parent, text, command, filled=False, **options):
    """A button in the theme: solid neon, or outlined."""
    return ctk.CTkButton(
        parent, text=text, command=command,
        fg_color=NEON if filled else "transparent",
        hover_color=NEON_HOVER if filled else USER_CARD,
        text_color=BG if filled else NEON,
        border_color=NEON if filled else EDGE,
        border_width=1, corner_radius=10, **options
    )


class WIPMApp(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=BG)
        self.title("WIPM | Personal AI Assistant")
        self.geometry("1100x760")
        self.minsize(820, 560)

        self.events = queue.Queue()
        self.busy = False
        self.editing_message = None
        self.thinking = None
        self.bubble_labels = []

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.build_sidebar()
        self.build_main()
        if self.tk.call("tk", "windowingsystem") == "x11":
            self.bind_all("<Button-4>", lambda e: self.wheel(e, -1), add="+")
            self.bind_all("<Button-5>", lambda e: self.wheel(e, 1), add="+")

        self.load_chat()
        self.input.focus()
        self.after(100, self.process_events)
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    # ---------------- layout ----------------

    def build_sidebar(self):
        side = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color=PANEL)
        side.grid(row=0, column=0, sticky="nsew")
        side.grid_propagate(False)
        side.grid_columnconfigure(0, weight=1)
        side.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            side, text="⚡ WIPM", text_color=NEON,
            font=ctk.CTkFont(size=28, weight="bold")
        ).grid(row=0, column=0, padx=18, pady=(20, 14), sticky="w")

        neon_button(side, "＋  New chat", self.new_chat, filled=True, height=38).grid(
            row=1, column=0, padx=14, pady=(0, 10), sticky="ew")

        self.chat_list = ctk.CTkScrollableFrame(
            side, fg_color="transparent", label_text="Your chats",
            label_fg_color=PANEL, label_text_color=MUTED,
            scrollbar_button_color=EDGE, scrollbar_button_hover_color=NEON
        )
        self.chat_list.grid(row=2, column=0, padx=6, sticky="nsew")
        self.chat_list.grid_columnconfigure(0, weight=1)

        neon_button(side, "AI Model / Hardware", self.open_model_manager).grid(
            row=3, column=0, padx=14, pady=(8, 4), sticky="ew")

        neon_button(
            side, "Help",
            lambda: self.add_message("WIPM", core.HELP_TEXT, "system")
        ).grid(row=4, column=0, padx=14, pady=(4, 14), sticky="ew")

    def build_main(self):
        area = ctk.CTkFrame(self, corner_radius=0, fg_color=BG)
        area.grid(row=0, column=1, sticky="nsew")
        area.grid_columnconfigure(0, weight=1)
        area.grid_rowconfigure(1, weight=1)

        # Glowing line along the top
        ctk.CTkFrame(area, height=2, corner_radius=0, fg_color=NEON).grid(
            row=0, column=0, sticky="ew")

        self.chat = ctk.CTkScrollableFrame(
            area, corner_radius=0, fg_color=BG,
            scrollbar_button_color=EDGE, scrollbar_button_hover_color=NEON
        )
        self.chat.grid(row=1, column=0, sticky="nsew")
        self.chat.grid_columnconfigure(0, weight=1)
        self.chat.bind("<Configure>", self.rewrap, add="+")

        composer = ctk.CTkFrame(
            area, corner_radius=22, fg_color=CARD,
            border_width=2, border_color=NEON
        )
        composer.grid(row=2, column=0, sticky="ew", padx=40, pady=(8, 4))
        composer.grid_columnconfigure(0, weight=1)

        self.input = ctk.CTkTextbox(
            composer, height=64, wrap="word", border_width=0, fg_color=CARD,
            text_color=TEXT, font=ctk.CTkFont(size=14)
        )
        self.input.grid(row=0, column=0, padx=(18, 8), pady=8, sticky="ew")
        self.input.bind("<Return>", self.on_enter)

        self.send_button = neon_button(
            composer, "Send ➤", self.send_message, filled=True,
            width=90, height=38)
        self.send_button.grid(row=0, column=1, padx=(0, 10), pady=8)

        self.status = ctk.CTkLabel(
            area, text=self.status_text(), text_color=MUTED,
            font=ctk.CTkFont(size=11))
        self.status.grid(row=3, column=0, pady=(0, 8))

    def wheel(self, event, step):
        for frame in (self.chat, self.chat_list):
            canvas = frame._parent_canvas
            if str(event.widget).startswith(str(frame)) and canvas.yview() != (0.0, 1.0):
                canvas.yview_scroll(step * 20, "units")

    # ---------------- chats ----------------

    def refresh_chat_list(self):
        for widget in self.chat_list.winfo_children():
            widget.destroy()
        for row, chat in enumerate(core.db.list_conversations()):
            chat_id, title = chat[0], chat[1]
            active = chat_id == core.active_chat
            ctk.CTkButton(
                self.chat_list, text=title[:28], anchor="w", height=32,
                corner_radius=8,
                fg_color=USER_CARD if active else "transparent",
                hover_color=CARD,
                text_color=NEON if active else TEXT,
                command=lambda value=chat_id: self.open_chat(value)
            ).grid(row=row, column=0, sticky="ew", pady=2)

    def clear_messages(self):
        for widget in self.chat.winfo_children():
            widget.destroy()
        self.bubble_labels = []
        self.thinking = None

    def load_chat(self):
        """Show the active conversation and highlight it in the sidebar."""
        self.clear_messages()
        messages = core.db.get_messages(core.active_chat)
        for role, content, _created_at in messages:
            if role == "user":
                self.add_message("YOU", content, "user")
            else:
                self.add_message("WIPM", content, "assistant")
        if not messages:
            self.add_message(
                "WIPM",
                "Welcome! I'm WIPM, your personal AI research assistant.\n"
                "Ask me a question to begin.",
                "assistant")
        self.refresh_chat_list()

    def open_chat(self, chat_id):
        if self.busy:
            return
        self.editing_message = None
        self.input.delete("1.0", "end")
        core.command_open(chat_id)
        self.load_chat()
        self.set_status(self.status_text())

    def new_chat(self):
        if self.busy:
            return
        self.editing_message = None
        self.input.delete("1.0", "end")
        core.command_new()
        self.load_chat()
        self.set_status(self.status_text())

    def open_model_manager(self):
        if self.busy:
            self.set_status("Wait until the current response finishes.")
            return
        window = ctk.CTkToplevel(self)
        window.title("WIPM Adaptive Model Manager")
        window.geometry("600x640")
        window.transient(self)
        ctk.CTkLabel(window, text="WIPM ADAPTIVE MODEL MANAGER", text_color=NEON,
            font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w", padx=22, pady=(20, 12))
        try:
            profile = hardware_analyzer.detect_hardware()
        except Exception:
            profile = {}
        lines = [
            "RAM: " + str(profile.get("ram_total_gb", "Unknown")) + " GB total; available: " + str(profile.get("ram_available_gb", "Unknown")) + " GB",
            "CPU: " + str(profile.get("cpu", "Unknown")) + " (" + str(profile.get("logical_cores", "?")) + " logical cores)",
            "GPU: " + str(profile.get("gpu", "Unknown")) + "; VRAM: " + str(profile.get("vram_gb", "Unknown")) + " GB",
            "Free storage: " + str(profile.get("disk_free_gb", "Unknown")) + " GB",
        ]
        ctk.CTkLabel(window, text="\n".join(lines), text_color=TEXT, justify="left").pack(anchor="w", padx=22, pady=8)
        recommended, reasons = model_manager.explain_recommendation(
            profile, model_manager.installed_models())
        ctk.CTkLabel(window, text="Recommended model: " + recommended, text_color=NEON).pack(anchor="w", padx=22, pady=(12, 6))
        ctk.CTkLabel(window, text="Choose from WIPM tested Qwen2.5-Coder options. Sizes are approximate; larger models need more memory.",
            text_color=MUTED, wraplength=540, justify="left").pack(anchor="w", padx=22, pady=4)
        ctk.CTkLabel(window, text="\n".join(reasons), text_color=TEXT,
            wraplength=540, justify="left").pack(anchor="w", padx=22)
        choices = list(model_manager.MODEL_CATALOG)
        current = model_manager.selected_model()
        selected = ctk.StringVar(value=current if current in choices else recommended)
        ctk.CTkOptionMenu(window, values=choices, variable=selected, width=300).pack(anchor="w", padx=22, pady=8)
        installed_label = ctk.CTkLabel(window, text="Installed: " + (", ".join(model_manager.installed_models()) or "None detected"),
            text_color=MUTED, wraplength=540, justify="left")
        installed_label.pack(anchor="w", padx=22, pady=6)
        status = ctk.CTkLabel(window, text=("Ollama is ready." if model_manager.ollama_available() else "Ollama is not running. Install and start it first."),
            text_color=TEXT, wraplength=540, justify="left")
        status.pack(anchor="w", padx=22, pady=10)
        events = queue.Queue()
        button = neon_button(window, "Download / Use selected model", lambda: start(), filled=True, width=280, height=40)
        button.pack(anchor="w", padx=22, pady=10)
        def start():
            model = selected.get()
            if not model_manager.ollama_available():
                status.configure(text="Ollama is not running. Start it and try again.")
                return
            if model not in model_manager.installed_models() and not model_manager.model_compatible_with_disk(model, profile):
                status.configure(text="Not enough free storage for this model plus safety space. Choose a smaller model or free disk space.")
                return
            button.configure(state="disabled")
            def worker():
                try:
                    if model not in model_manager.installed_models():
                        model_manager.pull_model(model, progress=lambda value: events.put(("progress", value)))
                    model_manager.save_selected_model(model)
                    events.put(("done", model + " is ready and selected."))
                except Exception as error:
                    events.put(("error", str(error)))
            threading.Thread(target=worker, daemon=True).start()
            poll()
        def poll():
            try:
                while True:
                    kind, value = events.get_nowait()
                    status.configure(text=value)
                    if kind in ("done", "error"):
                        button.configure(state="normal")
                        installed_label.configure(text="Installed: " + (", ".join(model_manager.installed_models()) or "None detected"))
                        if kind == "done":
                            self.set_status("Model selected: " + selected.get())
            except queue.Empty:
                pass
            if window.winfo_exists() and button.cget("state") == "disabled":
                window.after(150, poll)
        ctk.CTkLabel(window, text="Hardware is checked locally and is not uploaded. Ollama must be installed separately. WIPM only downloads a model after you click the button.",
            text_color=MUTED, wraplength=540, justify="left").pack(anchor="w", padx=22, pady=(8, 18))

    # ---------------- messages ----------------

    def status_text(self):
        web = "on" if core.RESEARCH_AVAILABLE else "unavailable"
        return f"Ready  •  Web research {web}"

    def wrap_width(self):
        scaling = ctk.ScalingTracker.get_widget_scaling(self)
        return max(320, int(self.chat.winfo_width() / scaling) - 180)

    def rewrap(self, _event=None):
        width = self.wrap_width()
        # Forget labels whose bubble has been destroyed.
        self.bubble_labels = [w for w in self.bubble_labels if w.winfo_exists()]
        for label in self.bubble_labels:
            label.configure(wraplength=width)

    def make_label(self, parent, text, **options):
        label = ctk.CTkLabel(
            parent, text=text, justify="left", anchor="w",
            wraplength=self.wrap_width(), **options)
        self.bubble_labels.append(label)
        return label

    def add_message(self, sender, message, kind="assistant"):
        is_user = kind == "user"
        bubble = ctk.CTkFrame(
            self.chat, corner_radius=16,
            fg_color=USER_CARD if is_user else CARD,
            border_width=1, border_color=NEON if is_user else EDGE)
        bubble.grid(
            sticky="e" if is_user else "w", pady=(12, 2),
            padx=(90, 24) if is_user else (24, 60))

        ctk.CTkLabel(
            bubble, text=sender, text_color=NEON,
            font=ctk.CTkFont(size=11, weight="bold")
        ).pack(anchor="w", padx=16, pady=(10, 2))

        body = str(message).strip()
        if kind == "assistant" and body.startswith("ARTICLE: "):
            parts = body.split("\n", 2)
            if len(parts) > 1 and parts[1].startswith("SOURCE: "):
                self.make_label(
                    bubble, parts[0].removeprefix("ARTICLE: "),
                    text_color=TEXT, font=ctk.CTkFont(size=16, weight="bold")
                ).pack(anchor="w", padx=16)
                self.make_label(
                    bubble, "Research source · " + parts[1].removeprefix("SOURCE: "),
                    text_color=MUTED, font=ctk.CTkFont(size=10)
                ).pack(anchor="w", padx=16, pady=(0, 6))
                body = parts[2].strip() if len(parts) > 2 else ""

        # Text between ``` marks is shown as code.
        for number, part in enumerate(body.split("```")):
            code = number % 2 == 1
            part = (part.removeprefix("python") if code else part).strip("\n")
            if part.strip():
                self.make_label(
                    bubble, part, text_color="#9ff0c8" if code else TEXT,
                    font=ctk.CTkFont(family="monospace" if code else None, size=14)
                ).pack(anchor="w", padx=16, pady=(0, 6))

        actions = ctk.CTkFrame(bubble, fg_color="transparent")
        actions.pack(anchor="e", padx=10, pady=(0, 8))
        neon_button(
            actions, "Copy", lambda value=str(message): self.copy_message(value),
            width=54, height=22
        ).pack(side="left", padx=3)
        if is_user:
            neon_button(
                actions, "Edit", lambda value=str(message): self.edit_message(value),
                width=54, height=22
            ).pack(side="left", padx=3)

        self.after(50, lambda: self.chat._parent_canvas.yview_moveto(1.0))
        return bubble

    def copy_message(self, message):
        self.clipboard_clear()
        self.clipboard_append(message)
        self.set_status("Message copied to clipboard.")

    def edit_message(self, message):
        if self.busy:
            return
        self.editing_message = message
        self.input.delete("1.0", "end")
        self.input.insert("1.0", message)
        self.input.focus()
        self.set_status("Editing message: change it, then press Send.")

    def set_status(self, message):
        self.status.configure(text=message)

    # ---------------- sending ----------------

    def on_enter(self, event):
        if event.state & 0x1:  # Shift+Enter: new line
            return None
        self.send_message()
        return "break"

    def send_message(self):
        message = self.input.get("1.0", "end").strip()
        if self.busy or not message:
            return
        if message.lower() in ("/exit", "/quit", "exit", "quit"):
            self.close_app()
            return
        self.input.delete("1.0", "end")
        command = message.startswith("/")

        if message.split()[0].lower() in ("/new", "/open"):
            self.editing_message = None
            result = core.process_command(message)
            self.load_chat()
            self.set_status(result)
            return

        if command:
            self.editing_message = None
            self.add_message("YOU", message, "user")
        else:
            old, self.editing_message = self.editing_message, None
            if not (old and core.db.edit_last_user_message(
                    old, message, core.active_chat)):
                core.db.save_message("user", message, core.active_chat)
            self.load_chat()

        self.busy = True
        core.progress_callback = lambda value: self.events.put(("progress", value))
        self.send_button.configure(state="disabled")
        self.set_status("Working…" if command else "WIPM is thinking…")
        self.thinking = self.add_message("WIPM", "Thinking…", "system")
        threading.Thread(
            target=self.answer_in_background, args=(message, command), daemon=True
        ).start()

    def answer_in_background(self, message, command):
        # /solve and /app may take time, so commands run here too.
        try:
            if command:
                self.events.put(("command", str(core.process_command(message))))
            else:
                self.events.put(("answer", str(core.get_response(message))))
        except Exception as error:
            self.events.put(("error", str(error)))

    def process_events(self):
        try:
            while True:
                event, result = self.events.get_nowait()
                if event == "progress":
                    self.set_status(result)
                    continue

                if self.thinking is not None:
                    self.thinking.destroy()
                    self.thinking = None

                if event == "answer":
                    self.add_message("WIPM", result, "assistant")
                    core.db.save_message("assistant", str(result), core.active_chat)
                elif event == "command":
                    self.add_message("WIPM", result, "system")
                else:
                    self.add_message("WIPM error", result, "system")

                self.busy = False
                self.send_button.configure(state="normal")
                core.progress_callback = lambda value: None
                self.set_status(self.status_text())
                self.refresh_chat_list()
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
