# ComfyUI-MiniMaxH3-LockPixel (experimental v0.4)

MiniMax-H3-Image 専用。Picture 1 の空間参照をリサイズせず、出力と同じ latent grid に固定する実験ノード。p-h3-image / 動画モデルには非対応。

![H3 LockPixelと標準Conditioningの比較](x_lockpixel_comparison.png)

## インストール
このディレクトリを ComfyUI/custom_nodes に配置して再起動。MiniMaxH3ImageConditioning が実装された ComfyUI が必要。追加依存なし。ComfyUI 本体の private helper `_resize_to`, `_size_short_edge` を使用するため、将来の更新で互換性が変わる可能性あり。

## 接続
公式 MiniMax-H3-Image 編集テンプレートの Conditioning を H3 LockPixel Encode に置換する。
- 公式 CLIP と VAE、Load Image を接続。Picture 2〜9 は任意（連続したスロット）。
- 画素位置を元画像に合わせる場合、Picture 1 は Load Image から直接接続する。Encode の前に megapixel resize や multiple resize を入れない。
- positive → KSampler positive、latent → KSampler latent_image。negative は公式テンプレートのまま。
- KSampler → VAE Decode → H3 LockPixel Crop Back の image。
- Encode の geometry → Crop Back の geometry。
- Crop Back → Save Image。Crop Back の後にも元サイズへ戻す resize を入れない。
- sampler/model sampling は公式テンプレートを維持（6 steps、CFG 1、Euler/simple、denoise 1）。

LockPixel が固定する座標系は、Picture 1 入力として実際に受け取った画像の座標系。前段で縮小して後段で元サイズへ拡大すると、生成前後の補間によって元画像との画素一致は失われる。元画像寸法が32の倍数でなくても外部で丸めず、そのまま入力する。右・下の不足分はノード内で padding し、Crop Back が除去する。

## 設定
- alignment: 32 が初期値。64/128 は比較用で、改善の保証なし。
- padding: edge が初期値。白背景イラストには white も試す。
- sampler_start: empty が標準 H3 と同じ初期化。encoded は実験用で、denoise 1 未満を含む設定は未検証。モデルの固定6ステップと相性が悪い可能性がある。
- Encode の出力は positive / latent / geometry の3つのみ。参照 latent は内部で保持。VAE の検証は別ノード H3 LockPixel VAE Probe を使用。

## 実装
右・下だけに padding し、左上の座標を維持する。Picture 1 は VAE encode 前の拡大縮小を完全に回避。minimax_refs に H3 形式の参照を登録し、sampler latent を同じ [1,24,1,H/16,W/16] に設定する。VL 入力および Picture 2〜9 の空間参照は標準処理。20 MP の保守的な上限を設ける。単一画像のみ（バッチ不可）。RGB のみ、alpha は破棄。

## 検証手順
同じ画像・プロンプト・seed で標準 Conditioning と本ノードを比較。32/64/128 を比較する場合、各倍数で余白が実際に異なる入力を使う（全て128の倍数なら同じ処理）。VAE-only の再構成も比較する。グリッド画像、線画、実際の色変更で確認。全体平行移動と局所変形は別々に評価する。

## 制約
参照リサイズと生成 grid の不一致を取り除く。生成による変形や VAE 誤差は残る。高解像度参照は標準より VRAM 消費が増える。小解像度は画質低下の可能性。

線画保持では、輪郭の変更を許可する文言をプロンプトに入れない。RTX 5090で同一画像・厳格プロンプト・seed 42を比較したところ、本ノードは黒線距離 p95 0.955 px、標準 MiniMax H3 Image Conditioning は17.801 pxだった。RoPE変更の有無は本ノードでともに0.955 pxだったため、RoPE実験機能は削除した。別画像・別モデルでの保証ではない。

## 参考
- https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_minimax_h3.py
- https://github.com/tori29umai0123/ComfyUI-QwenImageEdit-LockPixel

## サンプルワークフロー

- `workflows/H3_LockPixel_Edit.json`: Picture 1の線画領域に従い、Picture 2の線なしバケツ塗りスタイルへ変換するサンプル。seed 42、6 steps、CFG 1、Euler/simple、denoise 1。
- `workflows/H3_LockPixel_VAE_Probe.json`: CLIP/DiTを使わないVAE往復比較用。

インストール後にComfyUIを再起動し、JSONをキャンバスへドロップする。モデル名と入力画像は環境に合わせて選び直す。RTX 5090、ComfyUI 0.46.0で実生成を確認済み。

## v0.3 resolution inputs

- width / height: 最終出力の指定寸法。0 はそれぞれ元画像の寸法を使用。ComfyUIの Convert Widget to Input で外部 INT ノードから接続可能。
- pad_only（初期値）: 元画像を拡大縮小せず、右・下に指定寸法まで余白を追加。元画像より小さい指定はエラー。
- resize_fit: アスペクト比を保持して指定寸法内に収まるように拡大縮小し、右・下を余白で埋める。元画像との1:1画素対応は失われる。
- どちらのモードもその後 alignment に合わせた追加パディングを行い、Crop Back は追加分のみ取り除き、指定寸法で出力する。
- 入力が1500×2000、width=1536、height=2048、pad_onlyなら元画像の画素を変更せず1536×2048で出力する。
- `resize_fit`は元画像との1:1画素対応を失うため、位置保持用途では`pad_only`を使用する。

## v0.4
Encode の padded_image と reference_latent 外部出力を削除。既存の先頭3出力の順番、width/height、resolution_mode、sampler_start は維持。編集サンプルを更新。VAE Probe は変更なし。
