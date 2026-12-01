# ComfyUI-MiniMaxH3-LockPixel

**English** | [日本語](README_JA.md)

A ComfyUI custom node for MiniMax-H3-Image that keeps Picture 1 at its native resolution and matches its spatial grid to the generated latent. It does not support p-h3-image or video models.

![Lineless bucket-fill inputs, result, and alignment overlay](assets/x_lineless_workflow_result.png)

## Validation

Tested on an RTX 5090 with ComfyUI 0.46.0 using the same images, strict prompt, seed 42, 6 steps, CFG 1, Euler/simple, and denoise 1. The translucent lime lines show the original line-art positions.

- H3 LockPixel Encode: black-line distance p95 `0.955 px`
- Default MiniMax H3 Image Conditioning: `17.801 px`
- With and without the experimental RoPE change: both `0.955 px`

The RoPE experiment was removed because it provided no additional benefit. Reliable alignment required both H3 LockPixel Encode and an explicit prompt that forbids contour changes. These measurements do not guarantee identical results with other images or models.

## Installation

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/tori29umai0123/ComfyUI-MiniMaxH3-LockPixel.git
```

Restart ComfyUI. There are no additional dependencies. A ComfyUI version containing `MiniMaxH3ImageConditioning` is required.

## Usage

Replace the Conditioning node in the official MiniMax-H3-Image edit template with `H3 LockPixel Encode`.

- Connect Picture 1 directly from `Load Image`; do not resize it before or after the LockPixel path
- Connect `positive` to KSampler positive
- Connect `latent` to KSampler latent_image
- Connect KSampler → VAE Decode → `H3 LockPixel Crop Back` → Save Image
- Connect Encode `geometry` to Crop Back `geometry`
- For pixel alignment, use `alignment: 32`, `padding: edge`, `sampler_start: empty`, and `resolution_mode: pad_only`
- Do not round source dimensions externally. Internal padding is added only to the right and bottom, then removed by Crop Back

`resize_fit` breaks one-to-one pixel correspondence. Encoding Picture 1 at native resolution uses more VRAM than the default Conditioning node. Input is limited to one RGB image and 20 MP.

## Workflows

- [`H3_LockPixel_Edit.json`](workflows/H3_LockPixel_Edit.json): no LoRA required; follows Picture 1 regions while applying the fixed lineless bucket-fill style from Picture 2
- [`H3_LockPixel_VAE_Probe.json`](workflows/H3_LockPixel_VAE_Probe.json): VAE round-trip comparison without CLIP or DiT

Drop a JSON file onto the ComfyUI canvas, then select the model files and input images installed on your system.

To reproduce the included sample, copy [`assets/input_picture_1_lineart.png`](assets/input_picture_1_lineart.png) and [`assets/input_picture_2_style.png`](assets/input_picture_2_style.png) into `ComfyUI/input`. No LoRA is required. The generated result is included as [`assets/output_lineless_no_lora.png`](assets/output_lineless_no_lora.png).

## Test

```bash
python test_mock.py
```

This node uses ComfyUI's private `_resize_to` and `_size_short_edge` helpers, so compatibility may change in future ComfyUI releases.
