import os, traceback
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.spinner import Spinner
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform
import tpltool

START = "/storage/emulated/0/Download" if platform == "android" else os.path.expanduser("~")
OUT = os.path.join(START, "RE4Tool_out")

def ask_permissions():
    if platform != "android":
        return
    try:
        from android.permissions import request_permissions, Permission
        request_permissions([Permission.READ_EXTERNAL_STORAGE,
                             Permission.WRITE_EXTERNAL_STORAGE])
        from jnius import autoclass
        Env = autoclass("android.os.Environment")
        if not Env.isExternalStorageManager():
            Intent = autoclass("android.content.Intent")
            Settings = autoclass("android.provider.Settings")
            Uri = autoclass("android.net.Uri")
            act = autoclass("org.kivy.android.PythonActivity").mActivity
            i = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
            i.setData(Uri.parse("package:" + act.getPackageName()))
            act.startActivity(i)
    except Exception:
        pass

class Root(BoxLayout):
    def __init__(self, **kw):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kw)
        self.path = None
        self.lbl = Label(text="Belum ada file dipilih", size_hint_y=None, height=60)
        self.add_widget(self.lbl)
        b = Button(text="Pilih file (.png / .tpl)", size_hint_y=None, height=100)
        b.bind(on_release=self.pick)
        self.add_widget(b)
        self.fmt = Spinner(text="RGB5A3", values=("RGB5A3","RGB565","RGBA32"),
                           size_hint_y=None, height=80)
        self.add_widget(self.fmt)
        for t, f in (("Info TPL", self.do_info), ("Convert", self.do_convert)):
            x = Button(text=t, size_hint_y=None, height=100)
            x.bind(on_release=f)
            self.add_widget(x)
        sv = ScrollView()
        self.log = Label(text="", size_hint_y=None, halign="left", valign="top")
        self.log.bind(width=lambda *a: setattr(self.log, "text_size", (self.log.width, None)),
                      texture_size=lambda *a: setattr(self.log, "height", self.log.texture_size[1]))
        sv.add_widget(self.log)
        self.add_widget(sv)

    def say(self, s):
        self.log.text += s + "\n"

    def pick(self, *a):
        start = START if os.path.isdir(START) else "/"
        fc = FileChooserListView(path=start, filters=["*.png", "*.PNG", "*.tpl", "*.TPL"])
        box = BoxLayout(orientation="vertical")
        box.add_widget(fc)
        ok = Button(text="Pilih", size_hint_y=None, height=90)
        box.add_widget(ok)
        pop = Popup(title="Pilih file", content=box, size_hint=(0.95, 0.9))
        def choose(*_):
            if fc.selection:
                self.path = fc.selection[0]
                self.lbl.text = os.path.basename(self.path)
            pop.dismiss()
        ok.bind(on_release=choose)
        pop.open()

    def need(self):
        if not self.path:
            self.say("Pilih file dulu."); return False
        return True

    def do_info(self, *a):
        if not self.need(): return
        try:
            if not self.path.lower().endswith(".tpl"):
                self.say("Info cuma untuk .tpl"); return
            for l in tpltool.tpl_info(self.path): self.say(l)
        except Exception:
            self.say(traceback.format_exc())

    def do_convert(self, *a):
        if not self.need(): return
        try:
            os.makedirs(OUT, exist_ok=True)
            if self.path.lower().endswith(".tpl"):
                for r in tpltool.tpl_to_png(self.path, OUT): self.say("OK " + r)
            else:
                self.say("OK " + tpltool.png_to_tpl(self.path, OUT, self.fmt.text))
            self.say("Hasil di: " + OUT)
        except Exception:
            self.say(traceback.format_exc())

class ToolApp(App):
    def build(self):
        ask_permissions()
        return Root()

ToolApp().run()
