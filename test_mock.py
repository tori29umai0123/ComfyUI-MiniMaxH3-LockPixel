# CPU-only contract test, no model weights or ComfyUI required.
import sys, types, importlib.util
import torch
for name in ['node_helpers','comfy','comfy.model_management','comfy_extras','comfy_extras.nodes_minimax_h3']:
    sys.modules[name]=types.ModuleType(name)
sys.modules['comfy'].model_management=sys.modules['comfy.model_management']
sys.modules['comfy.model_management'].intermediate_device=lambda:'cpu'
sys.modules['node_helpers'].conditioning_set_values=lambda c,v:v
m=sys.modules['comfy_extras.nodes_minimax_h3']
m._size_short_edge=lambda w,h,l,u:(w,h)
m._resize_to=lambda im,size:im
spec=importlib.util.spec_from_file_location('lockpixel_nodes','nodes.py'); n=importlib.util.module_from_spec(spec); spec.loader.exec_module(n)
class VAE:
    def encode(self,x): return torch.ones(1,24,1,x.shape[1]//16,x.shape[2]//16)
class Clip:
    def tokenize(self,*a,**k): return None
    def encode_from_tokens_scheduled(self,t): return []
x=torch.rand(1,77,131,3)
for align in ['32','64','128']:
    for pad in ['edge','white','black']:
        c,l,g=n.H3LockPixelEncode().encode(Clip(),VAE(),x,'Picture 1','test',align,pad)
        p,_=n.pad_image(x,int(align),pad)
        assert torch.equal(n.H3LockPixelCrop().crop(p,g)[0],x)
        assert l['samples'].shape==c['minimax_refs'][0]['latent'].shape
        assert not l['samples'].any()
        assert p.shape[1]%int(align)==p.shape[2]%int(align)==0
        assert c['minimax_refs'][0]['latent'].all()
try: n.H3LockPixelCrop().crop(x,g)
except ValueError: pass
else: raise AssertionError('wrong canvas accepted')
print('PASS: 9 padding/crop and latent-grid cases, mismatched canvas rejection')

for mode, w, h in [('pad_only', 150, 100), ('resize_fit', 64, 64), ('pad_only', 0, 100), ('resize_fit', 200, 150)]:
    c,l,g=n.H3LockPixelEncode().encode(Clip(),VAE(),x,'Picture 1','test',width=w,height=h,resolution_mode=mode)
    p,_=n.pad_image(n.prepare_canvas(x,w,h,mode,'edge'),32,'edge')
    out=n.H3LockPixelCrop().crop(p,g)[0]
    assert out.shape[1:3] == (h or 77,w or 131)
    assert l['samples'].shape == c['minimax_refs'][0]['latent'].shape
    if mode=='pad_only': assert torch.equal(out[:,:77,:131],x)
try: n.prepare_canvas(x,64,64,'pad_only','white')
except ValueError: pass
else: raise AssertionError('pad_only shrink accepted')
print('PASS: 4 explicit resolution cases and shrink rejection')

y=torch.rand(1,96,160,3)
c,l,g=n.H3LockPixelEncode().encode(Clip(),VAE(),x,'Picture 2','test',image_2=y)
assert g[:2] == (96,160)
assert l['samples'].shape == c['minimax_refs'][1]['latent'].shape
assert c['minimax_refs'][0]['latent'].shape[-2:] == (77//16,131//16)
try: n.H3LockPixelEncode().encode(Clip(),VAE(),x,'Picture 2','test')
except ValueError as e: assert 'not connected' in str(e)
else: raise AssertionError('unconnected lock picture accepted')
print('PASS: selectable lock picture and disconnected selection rejection')

assert n.H3LockPixelEncode.RETURN_TYPES == ('CONDITIONING','LATENT','H3_LOCKPIXEL_GEOMETRY')
z,g,p=n.H3LockPixelVAEProbe().encode(x,VAE())
assert z['samples'].shape[-2:] == (g[2]//16,g[3]//16)
print('PASS: single LATENT output and independent VAE probe')
