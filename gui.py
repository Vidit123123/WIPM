"""CustomTkinter graphical interface for WIPM."""
import contextlib
import io
import queue
import threading
import customtkinter as ctk
import main as core


class WIPMApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("WIPM V-9.2")
        self.geometry("1050x700")
        self.minsize(720, 500)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.events = queue.Queue()
        self.busy = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header, text="WIPM", font=ctk.CTkFont(size=25, weight="bold")
        ).grid(row=0, column=0, padx=20, pady=(12, 0), sticky="w")
        ctk.CTkLabel(
            header, text="Your personal AI research assistant",
            text_color="gray"
        ).grid(row=1, column=0, padx=21, pady=(0, 12), sticky="w")
        self.web_button = ctk.CTkButton(
            header, text=self.web_button_text(), width=145,
            command=self.toggle_web
        )
        self.web_button.grid(row=0, column=1, rowspan=2, padx=20, pady=15)

        self.chat = ctk.CTkTextbox(
            self, wrap="word", font=ctk.CTkFont(size=14), corner_radius=10
        )
        self.chat.grid(row=1, column=0, padx=18, pady=15, sticky="nsew")
        self.chat.configure(state="disabled")

        bottom = ctk.CTkFrame(self, corner_radius=10)
        bottom.grid(row=2, column=0, padx=18, pady=(0, 12), sticky="ew")
        bottom.grid_columnconfigure(0, weight=1)
        self.input = ctk.CTkEntry(
            bottom, placeholder_text="Message WIPM...", height=42,
            font=ctk.CTkFont(size=14)
        )
        self.input.grid(row=0, column=0, padx=(10, 8), pady=10, sticky="ew")
        self.input.bind("<Return>", lambda _event: self.send_message())
        self.send_button = ctk.CTkButton(
            bottom, text="Send", width=90, height=42,
            command=self.send_message
        )
        self.send_button.grid(row=0, column=1, padx=(0, 10), pady=10)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=3, column=0, padx=18, pady=(0, 10), sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        self.status = ctk.CTkLabel(
            footer, text=self.status_text(), text_color="gray"
        )
        self.status.grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            footer, text="New Chat", width=100, command=self.new_chat
        ).grid(row=0, column=1, padx=(8, 0))
        ctk.CTkButton(
            footer, text="Help", width=70,
            command=lambda: self.show_message(core.HELP_TEXT)
        ).grid(row=0, column=2, padx=(8, 0))

        self.show_message(
            "WIPM V-9.2 is ready.\nWeb research: "
            + ("ON" if core.web_enabled else "OFF")
            + "\nType /help for available commands."
        )
        self.input.focus()
        self.after(100, self.process_events)
        self.protocol("WM_DELETE_WINDOW", self.close_app)

    def web_button_text(self):
        return "Web Research: " + ("ON" if core.web_enabled else "OFF")

    def status_text(self):
        return "Neural model: loads when needed  |  Web research: " + (
            "ON" if core.web_enabled else "OFF"
        )

    def show_message(self, message):
        self.chat.configure(state="normal")
        self.chat.insert("end", str(message).rstrip() + "\n\n")
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def toggle_web(self):
        result = core.process_command("/web")
        self.web_button.configure(text=self.web_button_text())
        self.status.configure(text=self.status_text())
        self.show_message("WIPM: " + str(result))

    def new_chat(self):
        result = core.command_new()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self.show_message("WIPM: " + result)

    def send_message(self):
        if self.busy:
            return
        message = self.input.get().strip()
        if not message:
            return
        self.input.delete(0, "end")
        self.show_message("YOU: " + message)

        command_result = core.process_command(message)
        if command_result == "EXIT":
            self.close_app()
            return
        if command_result is not None:
            self.show_message("WIPM: " + str(command_result))
            self.web_button.configure(text=self.web_button_text())
            self.status.configure(text=self.status_text())
            return

        core.db.save_message("user", message, core.active_chat)
        self.busy = True
        self.input.configure(state="disabled")
        self.send_button.configure(state="disabled")
        self.status.configure(text="WIPM is thinking...")
        threading.Thread(
            target=self.answer_in_background, args=(message,), daemon=True
        ).start()

    def answer_in_background(self, message):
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
                if logs.strip():
                    self.show_message(logs.strip())
                if event == "answer":
                    self.show_message("WIPM: " + str(result))
                    core.db.save_message("assistant", str(result), core.active_chat)
                else:
                    self.show_message("WIPM ERROR: " + result)
                self.busy = False
                self.input.configure(state="normal")
                self.send_button.configure(state="normal")
                self.status.configure(text=self.status_text())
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
