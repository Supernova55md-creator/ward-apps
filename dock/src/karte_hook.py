"""tools/karte.py から呼ばれる：カルテ端末版に文字認識（Tesseract.js 本体・コア・日本語モデル）を内蔵する。
部品は処方アシスト（byomei/ocr/）のものを使い、内蔵のしかたも byomei/src/karte_hook.py の embed_ocr をそのまま使う（ssp と同じ）。"""
import importlib.util, os

def hook(html, app):
    by = os.path.normpath(os.path.join(app, "..", "byomei"))
    spec = importlib.util.spec_from_file_location("karte_hook_byomei_ocr", os.path.join(by, "src", "karte_hook.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.embed_ocr(html, by)
