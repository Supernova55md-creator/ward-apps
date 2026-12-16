"""tools/karte.py から呼ばれる：カルテ端末版だけ、貼り付け欄と結果の場面を有効にする。
公開版は本体のとおり早見表と出典だけ。"""


def hook(html, app):
    src, dst = "const KARTE=false;", "const KARTE=true;"
    assert html.count(src) == 1, "abeta: KARTE の切り替え行が1つではありません"
    return html.replace(src, dst, 1)
