"""
لعبة: اهرب من المدرب!  (Kivy - تعمل على أندرويد وسطح المكتب)

- المس الشاشة للقفز.
- المدرب يرمي أدوات رياضية: كل إصابة تُنقص وزنك.
- الطعام يزيد وزنك.
- إذا نحفت كثيراً أو سمنت كثيراً تخسر. حافظ على التوازن وأطول مسافة ممكنة!

للنص العربي: ضع ملف خط عربي باسم arabic.ttf بجانب هذا الملف
(مثل Cairo أو Noto Naskh Arabic من Google Fonts).
بدونه تظهر النصوص بالإنجليزية.
"""
import math
import os
import random

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (Color, Ellipse, Line, PopMatrix, PushMatrix,
                           Rectangle, Rotate)
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.widget import Widget

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAVE_AR = True
except Exception:
    HAVE_AR = False

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "arabic.ttf")
USE_AR = HAVE_AR and os.path.exists(FONT)


def T(ar, en):
    """يرجع النص العربي المشكّل إن توفر الخط والمكتبات، وإلا الإنجليزي."""
    if USE_AR:
        return "\n".join(
            get_display(arabic_reshaper.reshape(line)) for line in ar.split("\n")
        )
    return en


# ---------------- ثوابت اللعبة (الوحدات: 1 وحدة = 1% من ارتفاع الشاشة) ----
GY = 18.0            # مستوى الأرض
GRAVITY = 200.0
MIN_W, MAX_W, START_W = 55.0, 150.0, 100.0
HIT_LOSS = 3.5       # النقص عند إصابة بأداة
FOOD_GAIN = 2.5      # الزيادة عند أكل الطعام
CLOUDS = [(20, 80, 1.0), (80, 88, 0.8), (140, 76, 1.2), (200, 86, 0.9)]


# ---------------- دوال رسم مساعدة ----------------
def rect(u, x, y, w, h):
    Rectangle(pos=(x * u, y * u), size=(w * u, h * u))


def oval(u, x, y, w, h):
    Ellipse(pos=(x * u, y * u), size=(w * u, h * u))


def circ(u, cx, cy, r):
    Ellipse(pos=((cx - r) * u, (cy - r) * u), size=(2 * r * u, 2 * r * u))


class Game(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        font = FONT if USE_AR else "Roboto"

        def mk(size, halign):
            lb = Label(font_name=font, font_size=size, halign=halign,
                       valign="middle", color=(1, 1, 1, 1),
                       outline_width=2, outline_color=(0, 0, 0, 1))
            self.add_widget(lb)
            return lb

        self.lb_weight = mk("20sp", "left")
        self.lb_score = mk("20sp", "right")
        self.lb_msg = mk("22sp", "center")

        self.state = "start"   # start / play / over
        self.over_t = 0.0
        self.scroll = 0.0
        self.reason = ""
        self.reset()

        self.bind(size=self.layout_labels, pos=self.layout_labels)
        Window.bind(on_key_down=self._key)
        Clock.schedule_interval(self.update, 1 / 60.0)

    # ---------- حالة اللعبة ----------
    def reset(self):
        self.weight = START_W
        self.dist = 0.0
        self.py = 0.0
        self.vy = 0.0
        self.items = []
        self.foods = []
        self.throw_t = 1.5
        self.food_t = 1.0
        self.flash = 0.0
        self.flash_col = (1, 0, 0)
        self.throw_anim = 0.0
        self.anim = 0.0
        self.coach_x = None

    def body_r(self):
        return 5.0 + (self.weight - 50.0) * 0.09

    def layout_labels(self, *a):
        w, h = self.size
        pad = dp(12)
        for lb, size, pos in (
            (self.lb_weight, (w * 0.3, dp(40)), (pad, h - dp(46))),
            (self.lb_score, (w * 0.3, dp(40)), (w - w * 0.3 - pad, h - dp(46))),
            (self.lb_msg, (w * 0.9, h * 0.6), (w * 0.05, h * 0.2)),
        ):
            lb.size = size
            lb.pos = pos
            lb.text_size = size

    # ---------- الإدخال ----------
    def jump(self):
        if self.py <= 0.001 and self.vy <= 0.001:
            self.vy = 113.0 * (1.1 - (self.weight - 50.0) / 500.0)

    def on_touch_down(self, touch):
        if self.state == "play":
            self.jump()
        elif self.over_t <= 0:
            self.reset()
            self.state = "play"
        return True

    def _key(self, win, key, *args):
        if key == 32:  # مسافة (للتجربة على الحاسوب)
            self.on_touch_down(None)

    # ---------- المنطق ----------
    def update(self, dt):
        dt = min(dt, 0.05)
        u = self.height / 100.0
        if u <= 0:
            return
        wu = self.width / u
        t = max(0.0, min(1.0, (self.weight - MIN_W) / (MAX_W - MIN_W)))
        target = wu * (0.04 + 0.28 * t)
        if self.coach_x is None:
            self.coach_x = target
        self.coach_x += (target - self.coach_x) * min(1.0, dt * 3)
        px = wu * 0.45

        self.over_t = max(0.0, self.over_t - dt)
        self.flash = max(0.0, self.flash - dt)
        self.throw_anim = max(0.0, self.throw_anim - dt)

        if self.state == "play":
            self.step(dt, wu, px)
        elif self.state == "start":
            self.scroll += 30 * dt
            self.anim += dt * 9

        self.draw(u, wu, px)
        self.update_labels()

    def step(self, dt, wu, px):
        speed = 42.0 + min(self.dist, 3000.0) / 3000.0 * 28.0
        self.scroll += speed * dt
        self.dist += speed * dt * 0.1
        self.anim += dt * 12

        # القفز
        if self.py > 0 or self.vy > 0:
            self.vy -= GRAVITY * dt
            self.py += self.vy * dt
            if self.py <= 0:
                self.py = 0.0
                self.vy = 0.0

        r = self.body_r()
        cy = GY + 4 + self.py + r * 1.05

        # رمي الأدوات
        self.throw_t -= dt
        if self.throw_t <= 0:
            kind = random.choice(["dumbbell", "ball", "kettle"])
            self.items.append(dict(
                kind=kind, x=self.coach_x + 7, y=GY + 22,
                vx=random.uniform(62, 88), vy=random.uniform(-5, 35),
                r=3.6, a=0.0))
            self.throw_anim = 0.3
            self.throw_t = random.uniform(0.9, 1.7) * max(0.55, 1 - self.dist / 1500.0)

        # ظهور الطعام
        self.food_t -= dt
        if self.food_t <= 0:
            fr = 3.4
            self.foods.append(dict(
                kind=random.choice(["burger", "donut"]), r=fr, x=wu + 6,
                y=GY + fr + random.choice([0, 0, 0, 14, 28])))
            self.food_t = random.uniform(1.4, 2.8)

        # تحريك الأدوات
        for it in self.items[:]:
            it["x"] += it["vx"] * dt
            it["vy"] -= 90 * dt
            it["y"] += it["vy"] * dt
            floor = GY + it["r"]
            if it["y"] <= floor:
                it["y"] = floor
                it["vy"] = -it["vy"] * 0.4 if abs(it["vy"]) > 8 else 0
            it["a"] -= it["vx"] * dt * 6
            if it["x"] > wu + 10:
                self.items.remove(it)
            elif math.hypot(it["x"] - px, it["y"] - cy) < it["r"] + r * 0.85:
                self.items.remove(it)
                self.weight -= HIT_LOSS
                self.flash, self.flash_col = 0.3, (1.0, 0.1, 0.1)

        # تحريك الطعام
        for f in self.foods[:]:
            f["x"] -= speed * dt
            if f["x"] < -8:
                self.foods.remove(f)
            elif math.hypot(f["x"] - px, f["y"] - cy) < f["r"] + r:
                self.foods.remove(f)
                self.weight += FOOD_GAIN
                self.flash, self.flash_col = 0.3, (0.2, 0.9, 0.2)

        # نهاية اللعبة
        if self.weight <= MIN_W:
            self.weight = MIN_W
            self.reason = T("صرت نحيفاً! المدرب فاز", "Too thin! The coach wins")
            self.state, self.over_t = "over", 0.8
        elif self.weight >= MAX_W:
            self.weight = MAX_W
            self.reason = T("ثقلت كثيراً! المدرب أمسك بك",
                            "Too heavy! The coach caught you")
            self.state, self.over_t = "over", 0.8

    # ---------- النصوص ----------
    def update_labels(self):
        self.lb_weight.text = T("الوزن: %d كغ" % round(self.weight),
                                "Weight: %d kg" % round(self.weight))
        self.lb_score.text = T("المسافة: %d م" % int(self.dist),
                               "Distance: %d m" % int(self.dist))
        if self.state == "start":
            self.lb_msg.text = T(
                "اهرب من المدرب!\nالمس الشاشة للقفز\n"
                "تفادَ الأدوات كي لا ينقص وزنك\n"
                "كُل الطعام لكن لا تُفرط\nالمس الشاشة للبدء",
                "RUN FROM THE COACH!\nTap to jump\n"
                "Dodge equipment or you lose weight\n"
                "Eat food to gain weight (not too much!)\nTap to start")
        elif self.state == "over":
            self.lb_msg.text = self.reason + "\n" + T(
                "المسافة: %d م\nالمس للإعادة" % int(self.dist),
                "Distance: %d m\nTap to retry" % int(self.dist))
        else:
            self.lb_msg.text = ""

    # ---------- الرسم ----------
    def draw(self, u, wu, px):
        c = self.canvas.before
        c.clear()
        with c:
            self.draw_bg(u, wu)
            for f in self.foods:
                self.draw_food(f, u)
            self.draw_coach(u)
            self.draw_player(u, px)
            for it in self.items:
                self.draw_item(it, u)
            self.draw_hud(u, wu)
            if self.state != "play":
                Color(0, 0, 0, 0.45)
                Rectangle(pos=self.pos, size=self.size)

    def draw_bg(self, u, wu):
        Color(0.53, 0.81, 0.98)
        rect(u, 0, 0, wu, 100)
        Color(1, 0.92, 0.45)
        circ(u, wu - 18, 84, 7)
        Color(0.45, 0.72, 0.5)
        for k in range(int(wu / 60) + 3):
            x = (k * 60 - self.scroll * 0.3) % (wu + 80) - 40
            oval(u, x - 30, GY - 4, 60, 22)
        Color(1, 1, 1, 0.9)
        for bx, by, s in CLOUDS:
            x = (bx - self.scroll * 0.12) % (wu + 40) - 20
            circ(u, x, by, 4 * s)
            circ(u, x + 4 * s, by + 1, 5 * s)
            circ(u, x + 8 * s, by, 4 * s)
        Color(0.36, 0.72, 0.34)
        rect(u, 0, GY - 3, wu, 3)
        Color(0.76, 0.5, 0.34)
        rect(u, 0, 0, wu, GY - 3)
        Color(1, 1, 1, 0.5)
        for k in range(int(wu / 22) + 3):
            x = (k * 22 - self.scroll) % (wu + 22) - 22
            rect(u, x, 8, 10, 1.2)

    def draw_player(self, u, px):
        r = self.body_r()
        cy = GY + 4 + self.py + r * 1.05
        ground = self.py <= 0.01
        a = self.anim
        body = (1.0, 0.72, 0.80)
        if self.flash > 0:
            k = min(1.0, self.flash / 0.3) * 0.6
            fc = self.flash_col
            body = tuple(body[i] * (1 - k) + fc[i] * k for i in range(3))
        # الساقان
        Color(0.85, 0.45, 0.58)
        for ph in (0, math.pi):
            sw = math.sin(a + ph) * (3.5 if ground else 2.0)
            lift = max(0.0, math.cos(a + ph)) * 1.5 if ground else 1.0
            Line(points=[px * u, (cy - r) * u,
                         (px + sw) * u, (GY + self.py + lift) * u],
                 width=u * 1.3, cap="round")
        # الجسم والبطن
        Color(*body)
        oval(u, px - r, cy - r * 1.05, 2 * r, 2.1 * r)
        Color(1, 0.88, 0.92, 0.7)
        oval(u, px - r * 0.55, cy - r * 0.7, r * 1.1, r * 1.2)
        # الذراعان
        Color(0.9, 0.55, 0.65)
        for ph in (0, math.pi):
            ang = math.sin(a + ph) * 0.9
            Line(points=[px * u, (cy + r * 0.3) * u,
                         (px + math.sin(ang) * 6) * u,
                         (cy + r * 0.3 - math.cos(ang) * 4) * u],
                 width=u * 1.1, cap="round")
        # الرأس
        hr = 4.8
        hx = px + r * 0.2
        hy = cy + r * 1.05 + hr * 0.4
        Color(*body)
        circ(u, hx, hy, hr)
        Color(0.85, 0.25, 0.45)
        circ(u, hx - hr * 0.5, hy + hr * 0.95, 1.8)
        Color(0.1, 0.1, 0.1)
        circ(u, hx + hr * 0.25, hy + hr * 0.2, 0.7)
        circ(u, hx + hr * 0.7, hy + hr * 0.2, 0.7)
        Color(1, 0.4, 0.5, 0.8)
        circ(u, hx + hr * 0.5, hy - hr * 0.25, 0.9)

    def draw_coach(self, u):
        cx = self.coach_x
        a = self.anim * 0.95
        hip = GY + 14
        Color(0.1, 0.1, 0.35)
        for ph in (0, math.pi):
            fx = cx + math.sin(a + ph) * 4.5
            fy = GY + max(0.0, math.cos(a + ph)) * 2.0
            Line(points=[cx * u, hip * u, fx * u, fy * u],
                 width=u * 1.7, cap="round")
        Color(0.15, 0.4, 0.9)
        rect(u, cx - 4, hip - 1, 8, 13)
        Color(1, 1, 1)
        rect(u, cx - 4, hip + 6, 8, 1.2)
        # الذراعان
        for k, ang in enumerate((math.sin(a + math.pi) * 0.8,
                                 2.4 if self.throw_anim > 0 else math.sin(a) * 0.8)):
            Color(0.15, 0.4, 0.9)
            ex = cx + math.sin(ang) * 6.5
            ey = hip + 10 - math.cos(ang) * 6.5
            Line(points=[cx * u, (hip + 10) * u, ex * u, ey * u],
                 width=u * 1.5, cap="round")
            Color(1, 0.8, 0.65)
            circ(u, ex, ey, 1.2)
        # الرأس
        Color(1, 0.8, 0.65)
        circ(u, cx + 0.5, hip + 16, 3.3)
        Color(0.9, 0.1, 0.1)
        rect(u, cx - 3.2, hip + 17.8, 6.4, 1.8)
        rect(u, cx + 1, hip + 17.6, 4.5, 0.9)
        Color(0.1, 0.1, 0.1)
        circ(u, cx + 1.8, hip + 16.3, 0.5)
        Line(points=[(cx + 0.8) * u, (hip + 17.2) * u,
                     (cx + 2.7) * u, (hip + 16.7) * u], width=u * 0.4)
        Color(0.85, 0.85, 0.85)
        circ(u, cx + 1, hip + 9, 0.8)

    def draw_item(self, it, u):
        x, y, r = it["x"], it["y"], it["r"]
        PushMatrix()
        Rotate(angle=it["a"], origin=(x * u, y * u))
        if it["kind"] == "dumbbell":
            Color(0.2, 0.2, 0.25)
            rect(u, x - r * 1.2, y - 0.5, r * 2.4, 1.0)
            Color(0.35, 0.35, 0.42)
            rect(u, x - r * 1.3, y - r * 0.9, 1.5, r * 1.8)
            rect(u, x + r * 1.3 - 1.5, y - r * 0.9, 1.5, r * 1.8)
            rect(u, x - r * 1.3 - 1.0, y - r * 0.6, 1.0, r * 1.2)
            rect(u, x + r * 1.3, y - r * 0.6, 1.0, r * 1.2)
        elif it["kind"] == "ball":
            Color(0.9, 0.45, 0.15)
            circ(u, x, y, r)
            Color(0.5, 0.2, 0.05)
            Line(points=[(x - r) * u, y * u, (x + r) * u, y * u], width=u * 0.3)
            Line(points=[x * u, (y - r) * u, x * u, (y + r) * u], width=u * 0.3)
        else:  # kettlebell
            Color(0.12, 0.12, 0.15)
            circ(u, x, y - r * 0.15, r * 0.85)
            Line(rectangle=((x - r * 0.5) * u, (y + r * 0.3) * u,
                            r * 1.0 * u, r * 0.8 * u), width=u * 0.5)
        PopMatrix()

    def draw_food(self, f, u):
        x, y, r = f["x"], f["y"], f["r"]
        if f["kind"] == "burger":
            Color(0.93, 0.72, 0.35)
            oval(u, x - r, y - r, 2 * r, 0.7 * r)
            Color(0.4, 0.2, 0.1)
            rect(u, x - r * 1.05, y - r * 0.3, 2.1 * r, 0.5 * r)
            Color(0.4, 0.8, 0.3)
            rect(u, x - r * 1.05, y + r * 0.15, 2.1 * r, 0.25 * r)
            Color(0.85, 0.5, 0.15)
            oval(u, x - r, y + r * 0.2, 2 * r, 0.9 * r)
        else:  # donut
            Color(0.95, 0.55, 0.75)
            circ(u, x, y, r)
            Color(0.53, 0.81, 0.98)
            circ(u, x, y, r * 0.35)

    def draw_hud(self, u, wu):
        bw = 40.0
        bx = (wu - bw) / 2
        by = 93.0
        t = max(0.0, min(1.0, (self.weight - MIN_W) / (MAX_W - MIN_W)))
        Color(0, 0, 0, 0.5)
        rect(u, bx - 0.6, by - 0.6, bw + 1.2, 3.6)
        if 0.2 <= t <= 0.8:
            Color(0.3, 0.85, 0.4)
        elif 0.1 <= t <= 0.9:
            Color(1, 0.75, 0.2)
        else:
            Color(0.95, 0.25, 0.25)
        rect(u, bx, by, bw * t, 2.4)


class FatRunnerApp(App):
    def build(self):
        self.title = "Run From The Coach"
        return Game()

    def on_pause(self):
        return True


if __name__ == "__main__":
    FatRunnerApp().run()
