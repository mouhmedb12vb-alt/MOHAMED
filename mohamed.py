import threading
import time
import tkinter as tk
import requests


class SmoothInstantTranslator:

    def __init__(self, root):
        self.root = root
        self.root.title("مترجم سلس")
        self.root.geometry("330x185")
        self.root.configure(bg="#111827")
        self.root.resizable(False, False)

        self.instant_mode = False
        self.last_text = ""
        self.popup = None
        self.popup_timer = None

        self._build_ui()

    def _build_ui(self):
        # العنوان
        tk.Label(
            self.root,
            text="الترجمة الفورية السلسة",
            font=("Arial", 14, "bold"),
            bg="#111827",
            fg="#f9fafb",
        ).pack(pady=(14, 6))

        # خيار / زر الترجمة الفورية الرئيسي
        self.instant_btn = tk.Button(
            self.root,
            text="▶ تفعيل الترجمة الفورية",
            font=("Arial", 11, "bold"),
            bg="#2563eb",
            fg="white",
            activebackground="#1d4ed8",
            activeforeground="white",
            relief=tk.FLAT,
            padx=16,
            pady=8,
            cursor="hand2",
            command=self.toggle_instant_mode,
        )
        self.instant_btn.pack(pady=6)

        # شريط اللغة والحالة
        bottom = tk.Frame(self.root, bg="#111827")
        bottom.pack(pady=4)

        tk.Label(
            bottom,
            text="إلى:",
            font=("Arial", 10, "bold"),
            bg="#111827",
            fg="#d1d5db",
        ).pack(side=tk.RIGHT, padx=(0, 4))

        self.lang_var = tk.StringVar(value="ar")
        menu = tk.OptionMenu(
            bottom, self.lang_var, "ar", "en", "fr", "es", "de"
        )
        menu.config(
            bg="#1f2937",
            fg="#f9fafb",
            activebackground="#374151",
            activeforeground="#ffffff",
            highlightthickness=0,
            relief=tk.FLAT,
            width=5,
        )
        menu.pack(side=tk.RIGHT)

        self.status_lbl = tk.Label(
            self.root,
            text="الوضع: متوقف — حدد الكلمة ثم انسخها أو شغّل النطق",
            font=("Arial", 8),
            bg="#111827",
            fg="#9ca3af",
        )
        self.status_lbl.pack(pady=(6, 0))

    def toggle_instant_mode(self):
        if not self.instant_mode:
            try:
                self.last_text = self.root.clipboard_get().strip()
            except tk.TclError:
                self.last_text = ""

            self.instant_mode = True
            self.instant_btn.config(
                text="■ إيقاف الترجمة الفورية", bg="#dc2626"
            )
            self.status_lbl.config(
                text="الوضع: نشط — أي كلمة تحددها وتنسخها تُترجم فوراً",
                fg="#34d399",
            )
            threading.Thread(target=self._watch_loop, daemon=True).start()
        else:
            self.instant_mode = False
            self.instant_btn.config(
                text="▶ تفعيل الترجمة الفورية", bg="#2563eb"
            )
            self.status_lbl.config(
                text="الوضع: متوقف", fg="#9ca3af"
            )

    def _watch_loop(self):
        while self.instant_mode:
            try:
                raw = self.root.clipboard_get()
                if isinstance(raw, str):
                    text = " ".join(raw.split()).strip()
                    if text and text != self.last_text and len(text) <= 400:
                        self.last_text = text
                        target = self.lang_var.get()
                        threading.Thread(
                            target=self._translate_async,
                            args=(text, target),
                            daemon=True,
                        ).start()
            except tk.TclError:
                pass
            time.sleep(0.15)

    def _translate_async(self, text, target):
        try:
            url = "https://translate.googleapis.com/translate_a/single"
            params = {
                "client": "gtx",
                "sl": "auto",
                "tl": target,
                "dt": "t",
                "q": text,
            }
            resp = requests.get(url, params=params, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            translated = "".join(part[0] for part in data[0] if part[0])
            self.root.after(0, self._show_smooth_popup, text, translated)
        except Exception:
            self.root.after(
                0,
                lambda: self.status_lbl.config(
                    text="تعذر الاتصال بخدمة الترجمة", fg="#f87171"
                ),
            )

    def _show_smooth_popup(self, original, translated):
        if self.popup and self.popup.winfo_exists():
            self.popup.destroy()
        if self.popup_timer:
            self.root.after_cancel(self.popup_timer)

        win = tk.Toplevel(self.root)
        self.popup = win
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#1e293b", highlightbackground="#38bdf8", highlightthickness=1)

        # وضع النافذة في أسفل يمين الشاشة دون إزعاج
        win.update_idletasks()
        w, h = 320, 110
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        x = sw - w - 24
        y = sh - h - 64
        win.geometry(f"{w}x{h}+{x}+{y}")

        tk.Label(
            win,
            text=original,
            font=("Arial", 9),
            bg="#1e293b",
            fg="#94a3b8",
            wraplength=295,
            justify="right",
        ).pack(anchor="e", padx=12, pady=(10, 2))

        tk.Label(
            win,
            text=translated,
            font=("Arial", 12, "bold"),
            bg="#1e293b",
            fg="#38bdf8",
            wraplength=295,
            justify="right",
        ).pack(anchor="e", padx=12)

        # إغلاق تلقائي بعد 6 ثوانٍ للحفاظ على السلاسة
        self.popup_timer = self.root.after(6000, self._close_popup)

    def _close_popup(self):
        if self.popup and self.popup.winfo_exists():
            self.popup.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SmoothInstantTranslator(root)
    root.mainloop()
