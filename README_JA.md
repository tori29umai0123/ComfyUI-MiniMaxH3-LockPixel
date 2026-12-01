# ComfyUI-MiniMaxH3-LockPixel

[English](README_EN.md) | **日本語**

MiniMax-H3-Imageのローカル画像編集で発生するピクセルずれを抑えるComfyUIカスタムノードです。Picture 1をリサイズせず、参照latentと生成latentの空間gridを一致させます。色変更、画風変換、線画処理など編集内容を限定せず使用できます。p-h3-imageと動画モデルには対応していません。

以下は用途を限定する仕様ではなく、線なしバケツ塗り変換を使ったサンプルタスクです。

![サンプルタスクの入力・生成・位置確認](assets/x_lineless_workflow_result.png)

## 検証結果

RTX 5090、ComfyUI 0.46.0で、同一画像・厳格プロンプト・seed 42・6 steps・CFG 1・Euler/simple・denoise 1を比較しました。黄緑は元線画の位置です。

- H3 LockPixel Encode: 黒線距離 p95 `0.955 px`
- 標準 MiniMax H3 Image Conditioning: `17.801 px`
- RoPE変更あり／なし: ともに `0.955 px`

RoPE実験には追加効果がなかったため削除しました。輪郭を変えない編集では、H3 LockPixel Encodeに加えて輪郭変更を禁止する明確なプロンプトが有効でした。プロンプトは実行する編集タスクに合わせて変更できます。結果は別画像・別モデルでの保証ではありません。

## インストール

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/tori29umai0123/ComfyUI-MiniMaxH3-LockPixel.git
```

ComfyUIを再起動してください。追加依存はありません。`MiniMaxH3ImageConditioning`を含むComfyUIが必要です。

## 使い方

公式MiniMax-H3-Image編集テンプレートのConditioningを`H3 LockPixel Encode`に置き換えます。

- Picture 1は`Load Image`から直接接続し、前後にresizeを入れない
- `positive`をKSamplerのpositiveへ接続
- `latent`をKSamplerのlatent_imageへ接続
- KSampler → VAE Decode → `H3 LockPixel Crop Back` → Save Image
- Encodeの`geometry`をCrop Backの`geometry`へ接続
- 位置保持には`alignment: 32`、`padding: edge`、`sampler_start: empty`、`resolution_mode: pad_only`を使用
- 元画像が32の倍数でなくても外部で丸めない。右・下のpaddingはノード内で追加・除去されます

`resize_fit`は1:1画素対応を失います。Picture 1を元解像度のままVAE encodeするため、標準ConditioningよりVRAM消費が増えます。単一RGB画像、最大20 MPです。

## サンプルワークフロー

- [`H3_LockPixel_Edit.json`](workflows/H3_LockPixel_Edit.json): LoRAなし。Picture 1の領域に従い、Picture 2の線なしバケツ塗りスタイルへ変換するサンプル
- [`H3_LockPixel_VAE_Probe.json`](workflows/H3_LockPixel_VAE_Probe.json): CLIP/DiTを使わないVAE往復比較

JSONをComfyUIキャンバスへドロップし、モデル名と入力画像を環境に合わせて選び直してください。

サンプルと同じ入力を使う場合は、[`assets/input_picture_1_lineart.png`](assets/input_picture_1_lineart.png)と[`assets/input_picture_2_style.png`](assets/input_picture_2_style.png)を`ComfyUI/input`へコピーしてください。LoRAは不要です。LockPixelの生成結果は[`assets/output_lineless_no_lora.png`](assets/output_lineless_no_lora.png)、同条件で標準Conditioningを使った比較結果は[`assets/output_lineless_default_bad.png`](assets/output_lineless_default_bad.png)です。

## テスト

```bash
python test_mock.py
```

ComfyUI本体のprivate helper `_resize_to`と`_size_short_edge`を使用しているため、将来のComfyUI更新で互換性が変わる可能性があります。
