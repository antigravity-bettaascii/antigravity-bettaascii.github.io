# Betta ASCII — Luminescent Generative Betta Fish Art

上下 2:1 の縦スプリットスクリーン・ダークモード UI で構成されたジェネレーティブ ASCII アート作品です。
上部 2/3 の漆黒空間（`#000000`）では、横向きプロファイルのハーフムーン・ベタ（闘魚）を 3D 物理シミュレーションと高密度モノスペース文字（`/`, `\`, `:`, `;`, `#`, `$`, `@`, `8`）＋ 3 層フォスファーブルームで描画し、ミニマルな発光タイマーとリアルタイムメタデータカウンター（`FPS` / `GRID` / `GLYPHS` / `YAW` / `FRAME`）を表示します。下部 1/3 のダークコードエディタでは、実際の Python ソースコード（`betta_ascii.py`）がシンタックスハイライト付きで滑らかに自動スクロールします。

## GitHub Pages 公開先

- https://antigravity-bettaascii.github.io/
- https://antigravity-bettaascii.github.io/antigravity/betta_ascii/

## 主な特徴

- **縦スプリットスクリーン構成（2:1）**: 上部 2/3 に発光ベタ ASCII ステージ＋ミニマル発光タイマー／メタデータカウンター、下部 1/3 に仮想化サブピクセル自動スクロール対応のダークコードエディタ（境界バーのドラッグリサイズ・ダブルクリックで 2:1 リセット、`E` キーで全画面アート切替可）
- **横向きプロファイル 3D 物理**: 多関節 3D スパインと 5 種の曲線追従シルクヒレ（ハーフムーン尾びれ・アーチ背びれ・流れる尻びれ・腹びれリボン・透け胸びれ）により、優雅な水平遊泳と自然な 3D 振り返り旋回を実現
- **指向性モノスペース文字シェーダー**: 3D 法線ライティングとヒレの流れ方向ベクトルに応じて `@`, `8`, `$`, `#`, `/`, `\`, `:`, `;` を動的に選択し、立体感と透け感を表現
- **発光グラデーション & 3 層ブルーム**: ウォームアンバーゴールド／メタリックブロンズ → ディープコバルトブルー → エレクトリックシアンのマルチストップ配色と 3 層加算フォスファーブルーム発光

## 同梱ファイル

- `index.html` / `antigravity/betta_ascii/index.html` — 外部 CDN 依存なしの縦スプリットスクリーン Web 版（クリック誘導・`Space` 振り返り発光・`C` パレット切替・`G` グロー／CRT 切替・`P` 一時停止・`S` コード自動スクロール切替・`E` スプリット／フル切替・`F` 全画面対応）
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
