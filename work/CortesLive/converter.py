"""Converte o cache local MLX large-v3-turbo FP16 para whisper.cpp sem alterar a origem."""
import numpy as np
from pathlib import Path
import sys, struct, base64, json, importlib.util
assets=Path(importlib.util.find_spec('mlx_whisper').origin).parent/'assets'
root=next(Path.home().glob('.cache/huggingface/hub/models--mlx-community--whisper-large-v3-turbo/snapshots/*/weights.safetensors')).parent
cfg=json.loads((root/'config.json').read_text())
assert cfg['n_audio_layer']==32 and cfg['n_text_layer']==4
dest=Path(sys.argv[1])
with (root/'weights.safetensors').open('rb') as f, dest.open('xb') as out:
    h=json.loads(f.read(struct.unpack('<Q',f.read(8))[0]))
    start=f.tell()
    def nums(*v):
        out.write(struct.pack('<'+'i'*len(v),*v))
    nums(0x67676d6c,51866,1500,1280,20,32,448,1280,20,4,128,1)
    mel=np.load(assets/'mel_filters.npz')['mel_128'].astype('<f4')
    nums(*mel.shape)
    out.write(mel.tobytes())
    tokens=[base64.b64decode(l.split()[0]) for l in (assets/'multilingual.tiktoken').read_text().splitlines() if l]
    nums(len(tokens))
    for token in tokens:
        nums(len(token))
        out.write(token)
    freqs=np.exp(-np.log(10000)*np.arange(640)/639)
    m=np.arange(1500)[:,None]*freqs
    def tensor(key,v):
        key=key.replace('.mlp1.','.mlp.0.').replace('.mlp2.','.mlp.2.').encode()
        fp16=int(v.ndim>1 and b'positional_embedding' not in key and not key.endswith(b'.bias'))
        nums(v.ndim,len(key),fp16,*reversed(v.shape))
        out.write(key)
        out.write(v.astype('<f2' if fp16 else '<f4',copy=False).tobytes())
    tensor('encoder.positional_embedding',np.concatenate((np.sin(m),np.cos(m)),axis=1))
    for key,item in h.items():
        if key in ('__metadata__','alignment_heads','encoder.positional_embedding'): continue
        a,b=item['data_offsets']
        f.seek(start+a)
        v=np.frombuffer(f.read(b-a),dtype={'F16':'<f2','F32':'<f4'}[item['dtype']]).reshape(item['shape'])
        if key.startswith('encoder.conv'):
            v=v.transpose(0,2,1) if v.ndim==3 else v.reshape(-1,1)
        tensor(key,v)
