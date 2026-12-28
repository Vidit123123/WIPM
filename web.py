"""WIPM as a local website:  python3 web.py  then open http://127.0.0.1:5000"""
import json
import queue
import threading
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_file

import Code_writer
import hardware_analyzer
import localcoder
import main as core
import model_manager
import writter

app = Flask(__name__)
busy = threading.Lock()  # one job at a time: WIPM has one active chat
PAGE = Path(__file__).parent / "templates" / "index.html"


@app.before_request
def only_this_computer():
    # Stops other websites from driving WIPM (it can read local files).
    if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
        abort(403)
    if request.method == "POST" and request.headers.get("X-WIPM") != "1":
        abort(403)


def stream(job):
    """Run job(emit) in a thread and send its events as JSON lines."""
    if not busy.acquire(blocking=False):
        abort(409)
    events = queue.Queue()

    def work():
        try:
            job(events.put)
        except Exception as error:
            events.put({"done": f"Error: {error}"})
        finally:
            busy.release()
            events.put(None)

    threading.Thread(target=work, daemon=True).start()
    return Response((json.dumps(e) + "\n" for e in iter(events.get, None)),
                    mimetype="application/x-ndjson")


@app.get("/")
def home():
    return send_file(PAGE)


@app.get("/api/state")
def state():
    return jsonify(
        active=core.active_chat,
        chats=[{"id": c[0], "title": c[1]} for c in core.db.list_conversations()],
        messages=[{"role": r, "text": t}
                  for r, t, _ in core.db.get_messages(core.active_chat)])


@app.post("/api/open")
def open_chat():
    if not busy.acquire(blocking=False):
        abort(409)
    try:
        chat = request.get_json().get("id")
        core.command_open(chat) if chat else core.command_new()
    finally:
        busy.release()
    return state()


@app.post("/api/delete")
def delete_chat():
    if not busy.acquire(blocking=False):
        abort(409)
    try:
        core.db.delete_conversation(core.active_chat)
        core.active_chat = core.db.active_conversation_id
    finally:
        busy.release()
    return state()


@app.post("/api/send")
def send():
    data = request.get_json()
    message, old = data.get("message", "").strip(), data.get("edit")
    if not message:
        abort(400)

    def job(emit):
        if message.startswith("/"):
            result = core.process_command(message)
            emit({"done": "Close the terminal to stop WIPM." if result == "EXIT"
                  else str(result), "command": True})
            return
        chat = core.active_chat
        if not (old and core.db.edit_last_user_message(old, message, chat)):
            core.db.save_message("user", message, chat)
        localcoder.listener.send = lambda token: emit({"token": token})
        if data.get("code"):  # "Code" switch: write, test, repair
            answer = Code_writer.write(message, lambda t: emit({"token": t}))
        elif data.get("write"):  # "Write" switch: independent writer (no AI API)
            answer = writter.write(message)
        elif data.get("web"):  # "Web" switch: go straight to the search
            answer = core.web_answer(message) or "No web results found."
        else:
            answer = str(core.get_response(message))
        core.db.save_message("assistant", answer, chat)
        emit({"done": answer})

    return stream(job)


@app.get("/api/model")
def model_info():
    profile = hardware_analyzer.detect_hardware()
    best, reasons = model_manager.explain_recommendation(
        profile, model_manager.installed_models())
    return jsonify(best=best, reasons=reasons,
                   current=model_manager.selected_model(),
                   models=list(model_manager.MODEL_CATALOG),
                   ollama=model_manager.ollama_available())


@app.post("/api/model")
def use_model():
    model = request.get_json().get("model")
    if model not in model_manager.MODEL_CATALOG:
        abort(400)

    def job(emit):
        if model not in model_manager.installed_models():
            profile = hardware_analyzer.detect_hardware()
            if not model_manager.model_compatible_with_disk(model, profile):
                raise RuntimeError("Not enough free disk space.")
            model_manager.pull_model(model, lambda s: emit({"status": s}))
        model_manager.save_selected_model(model)
        emit({"done": f"{model} is ready and selected."})

    return stream(job)


if __name__ == "__main__":
    print("Open http://127.0.0.1:5000  (Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=5000, threaded=True)