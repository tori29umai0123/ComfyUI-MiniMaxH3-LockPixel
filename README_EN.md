# ComfyUI-MiniMaxH3-LockPixel

**English** | [日本語](README_JA.md)

A ComfyUI custom node that reduces pixel drift in local MiniMax-H3-Image editing. It keeps the selected Picture at its native resolution and matches the reference-latent grid to the generated-latent grid. It can be used for color edits, style transfer, line-art tasks, and other image edits; it is not limited to bucket fill. It does not support p-h3-image or video models.

The image below is one sample task using lineless bucket-fill conversion, not a limitation of the node.

![Sample task inputs, result, and alignment overlay](assets/x_lineless_workflow_result.png)

## Validation

Tested on an RTX 5090 with ComfyUI 0.46.0 using the same images, strict prompt, seed 42, 6 steps, CFG 1, Euler/simple, and denoise 1. The translucent lime lines show the original line-art positions.

- H3 LockPixel Encode: black-line distance p95 `0.955 px`
- Default MiniMax H3 Image Conditioning: `17.801 px`
- With and without the experimental RoPE change: both `0.955 px`

The RoPE experiment was removed because it provided no additional benefit. For edits that must preserve contours, combining H3 LockPixel Encode with an explicit prompt that forbids contour changes was effective. Prompts can be changed for other editing tasks. These measurements do not guarantee identical results with other images or models.

## Installation

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/tori29umai0123/ComfyUI-MiniMaxH3-LockPixel.git
```

Restart ComfyUI. There are no additional dependencies. A ComfyUI version containing `MiniMaxH3ImageConditioning` is required.

## Usage

Replace the Conditioning node in the official MiniMax-H3-Image edit template with `H3 LockPixel Encode`.

- Connect the image to align directly from `Load Image`; do not resize it before or after the LockPixel path
- Choose the Picture whose pixels should be aligned with `lock_picture`. The selected image defines the generation size and Crop Back geometry
- Connect `positive` to KSampler positive
- Connect `latent` to KSampler latent_image
- Connect KSampler → VAE Decode → `H3 LockPixel Crop Back` → Save Image
- Connect Encode `geometry` to Crop Back `geometry`
- For pixel alignment, use `alignment: 32`, `padding: edge`, `sampler_start: empty`, and `resolution_mode: pad_only`
- Do not round source dimensions externally. Internal padding is added only to the right and bottom, then removed by Crop Back

`resize_fit` breaks one-to-one pixel correspondence. Encoding the selected image at native resolution uses more VRAM than the default Conditioning node. Input is limited to one RGB image and 20 MP.

## Sample workflows

- [`H3_LockPixel_Edit.json`](workflows/H3_LockPixel_Edit.json): no LoRA required; follows Picture 1 regions while applying the fixed lineless bucket-fill style from Picture 2

Drop a JSON file onto the ComfyUI canvas, then select the model files and input images installed on your system.

To reproduce the included sample, copy [`assets/input_picture_1_lineart.png`](assets/input_picture_1_lineart.png) and [`assets/input_picture_2_style.png`](assets/input_picture_2_style.png) into `ComfyUI/input`. No LoRA is required. The LockPixel result is [`assets/output_lineless_no_lora.png`](assets/output_lineless_no_lora.png); the same run with default Conditioning is included as [`assets/output_lineless_default_bad.png`](assets/output_lineless_default_bad.png).

## Test

```bash
python test_mock.py
```

This node uses ComfyUI's private `_resize_to` and `_size_short_edge` helpers, so compatibility may change in future ComfyUI releases.
