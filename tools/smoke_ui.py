"""Windows desktop smoke test; no model downloads or runtime installation."""
from pathlib import Path
import json
import sys
import tempfile
import tkinter as tk
from unittest.mock import patch

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/windows"))
from litert_manager.ui import App
from litert_manager.core import OFFICIAL_LINKS


def main():
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    result = {}
    with tempfile.TemporaryDirectory() as temp, patch("litert_manager.core.data_dir", return_value=Path(temp)):
        root = tk.Tk()
        app = App(root)
        root.attributes("-topmost", True)
        root.lift()
        def stage_one():
            try:
                app.api_key.set("sk-ui-test")
                app.save()
                result["api_key_saved_masked"] = json.loads(app.settings_path.read_text(encoding="utf-8"))["api_key"] == "sk-ui-test" and app.key_entry.cget("show") == "*"
                app.copy_api_key()
                result["api_key_copied"] = root.clipboard_get() == "sk-ui-test"
                app.host.set("0.0.0.0")
                app.port.set("9380")
                result["api_address_updates"] = "127.0.0.1:9380/v1" in app.api_label.get()
                app.host.set("127.0.0.1")
                app.port.set("9379")
                app.save()
                with patch("litert_manager.ui.messagebox.showerror") as error, patch("litert_manager.ui.webbrowser.open") as browser:
                    app.open_models()
                    import time
                    deadline = time.monotonic() + 3
                    while app.engine.events.empty() and time.monotonic() < deadline:
                        time.sleep(.01)
                    # Drain pending log messages and the worker result on the UI thread.
                    while not error.called and time.monotonic() < deadline:
                        app.poll()
                        time.sleep(.01)
                    result["stopped_models_explained"] = error.called and "서버 시작" in error.call_args.args[1] and not browser.called
                app.engine.api_url = "http://127.0.0.1:9379/v1"
                app.show_models({"data": [{"id": "ui-test-model"}]})
                dialogs = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
                result["models_dialog"] = any("ui-test-model" in child.get("1.0", "end") for dialog in dialogs for child in dialog.winfo_children() if isinstance(child, tk.Text))
                for dialog in dialogs:
                    dialog.destroy()
                result["settings_saved"] = app.settings_path.is_file()
                result["tray_checkbox_visible"] = bool(app.tray_checkbox.winfo_viewable())
                result["tray_default_unchecked"] = app.keep_tray.get() is False
                app.port.set("invalid")
                result["tray_unchecked_saved"] = json.loads(app.settings_path.read_text(encoding="utf-8"))["tray"] is False
                with patch.object(app, "quit") as quit_app, patch.object(app, "hide") as hide_app:
                    root.tk.call("eval", root.protocol("WM_DELETE_WINDOW"))
                    result["unchecked_close_quits"] = quit_app.call_count == 1 and hide_app.call_count == 0
                app.tray_checkbox.invoke()
                saved = json.loads(app.settings_path.read_text(encoding="utf-8"))
                result["tray_checked_saved"] = saved["tray"] is True and saved["port"] == "9379"
                app.port.set("9379")
                guide = app.tabs.nametowidget(app.tabs.tabs()[2])
                text = next(w for w in guide.winfo_children() if isinstance(w, tk.Text))
                result["guide_loaded"] = "GPU 테스트" in text.get("1.0", "end")
                def descendants(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from descendants(child)
                buttons = [w for w in descendants(root) if w.winfo_class() == "TButton" and w.cget("text") == "열기 ↗"]
                setup = app.tabs.nametowidget(app.tabs.tabs()[1])
                result["links_in_setup_only"] = all(w in list(descendants(setup)) for w in buttons)
                result["live_cpu_ram_graphs"] = all(key in app.metric_cards and len(app.metric_cards[key][4]) >= 2 for key in ("CPU", "RAM"))
                with patch("litert_manager.ui.webbrowser.open") as browser:
                    for button in buttons:
                        button.invoke()
                    result["six_official_links"] = [c.args[0] for c in browser.call_args_list] == [url for _, url in OFFICIAL_LINKS]
                app.engine.log("UI 로그 파일 보기 검증")
                app.refresh_log()
                result["log_view_loaded"] = "UI 로그 파일 보기 검증" in app.log_view.get("1.0", "end")
                root.update_idletasks()
                bbox = (root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + root.winfo_width(), root.winfo_rooty() + root.winfo_height())
                ImageGrab.grab(bbox=bbox).save(artifacts / "windows-ui.png")
                if "--skip-tray" in sys.argv:
                    app.tabs.select(1)
                    root.after(300, stage_three)
                else:
                    root.tk.call("eval", root.protocol("WM_DELETE_WINDOW"))
                    root.after(2200, stage_two)
            except Exception as e:
                result["error"] = str(e)
                app.quit()
        def stage_two():
            if not (app.tray and app.tray.visible):
                print(app.engine.log_path.read_text(encoding="utf-8"))
            result["tray_visible"] = bool(app.tray and app.tray.visible)
            result["hidden"] = root.state() == "withdrawn"
            app.show()
            root.update_idletasks()
            result["restored"] = root.state() == "normal"
            app.tabs.select(1)
            root.after(300, stage_three)
        def stage_three():
            root.update_idletasks()
            bbox = (root.winfo_rootx(), root.winfo_rooty(), root.winfo_rootx() + root.winfo_width(), root.winfo_rooty() + root.winfo_height())
            ImageGrab.grab(bbox=bbox).save(artifacts / "windows-install-ui.png")
            app.tray_checkbox.invoke()
            app.on_close()
        root.after(7500, stage_one)
        root.mainloop()
    (artifacts / "ui-smoke.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result)
    if not all(result.values()) or "error" in result:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
