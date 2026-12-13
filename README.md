# Betta ASCII — Generative Betta Fish Art

数式とリアルタイム物理シミュレーションによってベタ（闘魚）の多関節スパイン・長く揺らぐヒレ・振り返り時の構造色（イリデッセンス）変色ウェーブを計算し、シェーダー風にASCII描画するジェネレーティブアート作品です。

## GitHub Pages 公開先

- `https://antigravity-bettaascii.github.io/`
- `https://antigravity-bettaascii.github.io/antigravity/betta_ascii/`

## 同梱ファイル

- `index.html` — 外部CDN依存なしのフルスクリーン・レスポンシブWeb版（クリック誘導・`Space`振り返り変色・Navy/Black切替・全画面対応）
- `betta_ascii.py` — Python 3 標準ライブラリのみで動作するターミナル版（24bit True Color / ダブルバッファ描画）

## Python 3 ターミナル版の実行

```bash
python3 betta_ascii.py
```

オプション：
```bash
python3 betta_ascii.py --bg black --fps 30
python3 betta_ascii.py --ascii-only
```
