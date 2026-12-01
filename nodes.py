import torch
import torch.nn.functional as F
import node_helpers
import comfy.model_management as mm
from comfy_extras.nodes_minimax_h3 import _resize_to, _size_short_edge

CATEGORY = 'minimax h3 image/lockpixel'

def pad_image(image, multiple, mode):
    if image.ndim != 4 or image.shape[0] != 1 or image.shape[-1] < 3:
        raise ValueError('LockPixel requires one RGB image (BHWC).')
    h, w = image.shape[1:3]
    right, bottom = (-w) % multiple, (-h) % multiple
    x = image[..., :3].movedim(-1, 1)
    if right or bottom:
        x = F.pad(x, (0, right, 0, bottom), mode='replicate') if mode == 'edge' else F.pad(x, (0, right, 0, bottom), value=1.0 if mode == 'white' else 0.0)
    return x.movedim(1, -1).contiguous(), (h, w, h+bottom, w+right)

def prepare_canvas(image, width, height, mode, padding):
    if image.ndim != 4 or image.shape[0] != 1 or image.shape[-1] < 3:
        raise ValueError('LockPixel requires one RGB image (BHWC).')
    h, w = image.shape[1:3]
    tw, th = int(width) or w, int(height) or h
    if tw < 1 or th < 1 or tw * th > 20_000_000:
        raise ValueError('Requested canvas must be positive and no more than 20 MP.')
    if mode == 'resize_fit':
        scale = min(tw / w, th / h)
        nw, nh = min(tw, max(1, round(w * scale))), min(th, max(1, round(h * scale)))
        if (nw, nh) != (w, h):
            image = F.interpolate(image[..., :3].movedim(-1, 1), size=(nh, nw), mode='bicubic', align_corners=False, antialias=True).clamp(0, 1).movedim(1, -1)
    elif mode == 'pad_only':
        if tw < w or th < h:
            raise ValueError(f'pad_only cannot shrink {w}x{h} to {tw}x{th}. Choose resize_fit or increase the target dimensions.')
    else:
        raise ValueError(f'Unknown resolution mode: {mode}')
    h, w = image.shape[1:3]
    x = image[..., :3].movedim(-1, 1)
    if tw != w or th != h:
        pads = (0, tw-w, 0, th-h)
        x = F.pad(x, pads, mode='replicate') if padding == 'edge' else F.pad(x, pads, value=1.0 if padding == 'white' else 0.0)
    return x.movedim(1, -1).contiguous()


def encode_ref(vae, image):
    z = vae.encode(image)
    if z.ndim != 5 or tuple(z.shape[:3]) != (1, 24, 1) or tuple(z.shape[-2:]) != (image.shape[1]//16, image.shape[2]//16):
        raise ValueError(f'Unexpected H3 Image VAE latent shape {tuple(z.shape)}; expected [1,24,1,H/16,W/16]. Check VAE/model version.')
    return {'kind': 'image', 'latent_h': z.shape[-2], 'latent_w': z.shape[-1], 'latent': z}

class H3LockPixelEncode:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'clip': ('CLIP',), 'vae': ('VAE',), 'image_1': ('IMAGE',), 'lock_picture': ([f'Picture {i}' for i in range(1,10)],), 'prompt': ('STRING', {'multiline': True, 'default': 'Edit <Picture 1>. Preserve the exact composition and geometry.'}), 'alignment': (['32','64','128'],), 'padding': (['edge','white','black'],), 'sampler_start': (['empty','encoded'],), 'width': ('INT', {'default': 0, 'min': 0, 'max': 16384, 'step': 1}), 'height': ('INT', {'default': 0, 'min': 0, 'max': 16384, 'step': 1}), 'resolution_mode': (['pad_only','resize_fit'],)}, 'optional': {f'image_{i}': ('IMAGE',) for i in range(2,10)}}
    RETURN_TYPES = ('CONDITIONING','LATENT','H3_LOCKPIXEL_GEOMETRY')
    RETURN_NAMES = ('positive','latent','geometry')
    FUNCTION = 'encode'
    CATEGORY = CATEGORY
    def encode(self, clip, vae, image_1, lock_picture, prompt, alignment='32', padding='edge', sampler_start='empty', width=0, height=0, resolution_mode='pad_only', **kwargs):
        images = [image_1]
        for i in range(2,10):
            img = kwargs.get(f'image_{i}')
            if img is None:
                if any(kwargs.get(f'image_{j}') is not None for j in range(i+1,10)):
                    raise ValueError('Reference slots must be consecutive (Picture numbering).')
                break
            if img.shape[0] != 1:
                raise ValueError('Each reference must contain one image.')
            images.append(img)
        try:
            lock_index = int(lock_picture.removeprefix('Picture ')) - 1
        except (AttributeError, ValueError):
            raise ValueError(f'Unknown lock picture: {lock_picture}') from None
        if not 0 <= lock_index < len(images):
            raise ValueError(f'{lock_picture} is not connected. Connect image_{lock_index + 1} or select an available Picture.')

        canvas = prepare_canvas(images[lock_index], width, height, resolution_mode, padding)
        padded, geometry = pad_image(canvas, int(alignment), padding)
        h,w,ph,pw = geometry
        if ph*pw > 20_000_000:
            raise ValueError('Padded canvas exceeds 20 MP safety limit. Crop externally or use a smaller input.')
        refs = []
        vision = []
        for i, img in enumerate(images):
            if i == lock_index:
                ref_image = padded
                vh, vw = padded.shape[1:3]
                vision.append(_resize_to(padded, _size_short_edge(vw,vh,1024,1024)))
                refs.append(encode_ref(vae, ref_image))
                continue
            ih,iw = img.shape[1:3]
            vision.append(_resize_to(img, _size_short_edge(iw,ih,1024,1024)))
            refs.append(encode_ref(vae,_resize_to(img,_size_short_edge(iw,ih,1024,2048))))
        cond = clip.encode_from_tokens_scheduled(clip.tokenize(prompt, images=vision, picture_label='Picture %d: '))
        cond = node_helpers.conditioning_set_values(cond, {'minimax_refs':refs})
        z = refs[lock_index]['latent']
        start = torch.zeros(z.shape, device=mm.intermediate_device()) if sampler_start == 'empty' else z.clone()
        return cond, {'samples':start}, geometry

class H3LockPixelCrop:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'image': ('IMAGE',), 'geometry': ('H3_LOCKPIXEL_GEOMETRY',)}}
    RETURN_TYPES = ('IMAGE',)
    FUNCTION = 'crop'
    CATEGORY = CATEGORY
    def crop(self,image,geometry):
        h,w,ph,pw = geometry
        if image.ndim != 4 or tuple(image.shape[1:3]) != (ph,pw):
            raise ValueError(f'Decoded image must be {pw}x{ph}; refusing to resize or silently crop a mismatched canvas.')
        return (image[:,:h,:w,:].contiguous(),)


NODE_CLASS_MAPPINGS = {'H3LockPixelEncode':H3LockPixelEncode,'H3LockPixelCrop':H3LockPixelCrop}
NODE_DISPLAY_NAME_MAPPINGS = {'H3LockPixelEncode':'H3 LockPixel Encode','H3LockPixelCrop':'H3 LockPixel Crop Back'}

class H3LockPixelVAEProbe:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'image': ('IMAGE',), 'vae': ('VAE',), 'alignment': (['32','64','128'],), 'padding': (['edge','white','black'],)}}
    RETURN_TYPES = ('LATENT','H3_LOCKPIXEL_GEOMETRY','IMAGE')
    RETURN_NAMES = ('reference_latent','geometry','padded_image')
    FUNCTION = 'encode'
    CATEGORY = CATEGORY
    def encode(self, image, vae, alignment='32', padding='edge'):
        padded, geometry = pad_image(image, int(alignment), padding)
        if geometry[2]*geometry[3] > 20_000_000:
            raise ValueError('Padded canvas exceeds 20 MP safety limit.')
        return {'samples': encode_ref(vae, padded)['latent']}, geometry, padded

NODE_CLASS_MAPPINGS['H3LockPixelVAEProbe'] = H3LockPixelVAEProbe
NODE_DISPLAY_NAME_MAPPINGS['H3LockPixelVAEProbe'] = 'H3 LockPixel VAE Probe'
