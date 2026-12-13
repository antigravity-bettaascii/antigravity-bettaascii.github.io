# Betta ASCII — Luminescent Generative Betta Fish Art

漆黒の背景（`#000000`）に浮かび上がる、横向きプロファイルのハーフムーン・ベタ（闘魚）をリアルタイム 3D 物理シミュレーションと高密度モノスペース文字（`/`, `\`, `:`, `;`, `#`, `$`, `@`, `8`）で描画するジェネレーティブ ASCII アート作品です。

ウォームアンバーゴールドとメタリックブロンズの立体ボディから、ディープコバルトブルーと発光エレクトリックシアンの透けるヒレ先へと滑らかに遷移するグラデーション、および Web 版の 3 層フォスファーブルーム発光により、レトロターミナル美学と高コントラストなデジタルアート表現を両立しています。

## GitHub Pages 公開先

- https://antigravity-bettaascii.github.io/
- https://antigravity-bettaascii.github.io/antigravity/betta_ascii/

## 主な特徴

- **横向きプロファイル 3D 物理**: 多関節 3D スパインと 5 種の曲線追従シルクヒレ（ハーフムーン尾びれ・アーチ背びれ・流れる尻びれ・腹びれリボン・透け胸びれ）により、優雅な水平遊泳と自然な 3D 振り返り旋回を実現
- **指向性モノスペース文字シェーダー**: 3D 法線ライティングとヒレの流れ方向ベクトルに応じて `@`, `8`, `$`, `#`, `/`, `\`, `:`, `;` を動的に選択し、立体感と透け感を表現
- **発光グラデーション & ブルーム**: アンバーゴールド／メタリックブロンズ → ディープコバルトブルー → エレクトリックシアンのマルチストップ配色＋ 3 層加算フォスファーブルーム（Web 版）

## 同梱ファイル

- `index.html` / `antigravity/betta_ascii/index.html` — 外部 CDN 依存なしのフルスクリーン・レスポンシブ Web 版（クリック誘導・`Space` 振り返り発光・`C` パレット切替・`G` グロー／CRT 切替・`B` 背景切替・`P` 一時停止・`F` 全画面対応）
- `betta_ascii.py` — Python 3 標準ライブラリのみで動作するターミナル版（7bit ASCII のみ・24bit True Color・ダブルバッファ描画）

## Python 3 ターミナル版の実行

```bash
python3 betta_ascii.py
```

オプション：
```bash
python3 betta_ascii.py --bg void --fps 30
python3 betta_ascii.py --palette solar-copper
python3 betta_ascii.py --palette cobalt-gold --bg abyss
```
