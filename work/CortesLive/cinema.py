"""Modo Cinema / Colagem Vox (HyperFrames) e sugestão local de B-roll."""
import html
import json
import os
import re
import shutil

from uuid import uuid4
from curadoria import ler


# Estéticas editoriais suportadas no pacote HyperFrames.
ESTILOS_CINEMA = {
    'vox': {
        'nome': 'Vox Colagem',
        'bg': '#15120f',
        'card': '#d62828',
        'card_txt': '#fffdf8',
        'accent': '#ffe14d',
        'caption_bg': '#11100dcc',
        'font_title': 'Impact, "Arial Black", sans-serif',
        'font_body': 'system-ui, -apple-system, sans-serif',
    },
    'carmesim': {
        'nome': 'Editorial Carmesim',
        'bg': '#0c0b0e',
        'card': '#9e1326',
        'card_txt': '#fff5f6',
        'accent': '#ff4d6d',
        'caption_bg': '#0c0b0ed9',
        'font_title': 'Georgia, "Times New Roman", serif',
        'font_body': 'system-ui, -apple-system, sans-serif',
    },
    'documentario': {
        'nome': 'Documentário',
        'bg': '#12100d',
        'card': '#efe7d6',
        'card_txt': '#1d1712',
        'accent': '#f0c97a',
        'caption_bg': '#12100dd9',
        'font_title': 'Georgia, "Times New Roman", serif',
        'font_body': 'system-ui, -apple-system, sans-serif',
    },
}

STOP_BROLL = set('''
voce voces dessa desse isso esta esse aqui para como quando muito mais pelo pela
tenho tinha gente sobre disse onde porque coisa coisas todos todas sempre minha meus
suas quem entao fica falar quero agora assim hoje fazer mesmo toda dele algum nessa
aquilo nosso dentro tambem podemos pode tudo nada essa pessoa pessoas causa vez vezes
mundo forma jeito parte sabe acha querem quer cara lado hora dia dias anos tempo menos
ainda depois antes algo cada outro outra outros outras ponto tipo sendo foram esta
estao tem seu sua meu nosso nossa isto ali pra pro com sem por uma umas uns sobre
entre ate gerada criada grande maiores melhor pior voce mesmo
'''.split())


def sugerir_broll(base):
    """Propõe momentos concretos para B-roll com base nos substantivos da transcrição."""
    meta = ler(base.with_suffix('.meta.json'), {})
    cues = meta.get('cues', [])
    if not cues:
        return []
    sugestoes = []
    vistos = set()
    for cue in cues:
        texto = str(cue.get('text', ''))
        palavras = re.findall(r'[A-Za-zÀ-ÿ]{5,}', texto)
        for p in palavras:
            chave = p.lower()
            if chave in STOP_BROLL or chave in vistos:
                continue
            vistos.add(chave)
            a = max(0.0, round(float(cue.get('start', 0.0)), 2))
            b = min(float(meta.get('duration', a + 3.0)), round(a + 3.0, 2))
            if b - a < 0.8:
                continue
            sugestoes.append({
                'termo': p,
                'inicio': a,
                'fim': b,
                'trecho': texto.strip()[:90],
            })
            break
        if len(sugestoes) >= 5:
            break
    return sugestoes


def _html_cinema(titulo_txt, duracao, linhas, estilo_key='vox'):
    st = ESTILOS_CINEMA.get(estilo_key, ESTILOS_CINEMA['vox'])
    dur_s = f'{max(1.0, float(duracao)):.2f}'
    cues_json = json.dumps(
        [{'a': float(r[0]), 'b': float(r[1]), 't': str(r[2]), 'h': list(r[3])} for r in linhas],
        ensure_ascii=False,
    ).replace('</', '<\\/')
    tit_esc = html.escape(titulo_txt or '')
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>{tit_esc or 'Cortes Studio · Modo Colagem'}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: {st['bg']}; font-family: {st['font_body']};
  }}
  #root {{
    position: relative; width: 1080px; height: 1920px; overflow: hidden;
    background: {st['bg']};
  }}
  #vid {{
    position: absolute; inset: 0; width: 1080px; height: 1920px; object-fit: cover;
  }}
  #vignette {{
    position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(180deg, #0008 0%, transparent 24%, transparent 64%, #000c 100%);
  }}
  #grain {{
    position: absolute; inset: 0; pointer-events: none; opacity: 0.08;
    background-image: radial-gradient(#fff 1px, transparent 0);
    background-size: 6px 6px;
  }}
  #hook {{
    position: absolute; left: 50%; top: 280px; transform: translate(-50%, -50%) rotate(-2deg);
    max-width: 920px; padding: 28px 44px;
    background: {st['card']}; color: {st['card_txt']};
    font: 900 72px/1.04 {st['font_title']};
    text-transform: uppercase; text-align: center; letter-spacing: -0.02em;
    clip-path: polygon(0 4%, 18% 0, 48% 2%, 78% 0, 100% 3%, 99% 46%, 100% 96%, 72% 100%, 34% 98%, 0 100%, 1% 52%);
    box-shadow: 0 22px 48px #000a;
    transition: opacity .25s ease, transform .3s cubic-bezier(.16,1,.3,1);
  }}
  #hook.off {{ opacity: 0; transform: translate(-50%, -62%) rotate(-2deg) scale(.92); }}
  #cap {{
    position: absolute; left: 50%; bottom: 290px; transform: translateX(-50%);
    max-width: 920px; width: fit-content; padding: 14px 26px; border-radius: 14px;
    background: {st['caption_bg']}; color: #fff;
    font-size: 56px; font-weight: 800; line-height: 1.18; text-align: center;
    text-shadow: 0 4px 16px #000b;
  }}
  #cap:empty {{ opacity: 0; }}
  #cap .hi {{ color: {st['accent']}; font-size: 1.08em; }}
  #cap, #hook, #bar {{pointer-events:none}}
  #bar {{
    position: absolute; left: 0; bottom: 0; height: 10px; width: 0%;
    background: {st['accent']};
  }}
</style>
</head>
<body>
<div id="root" data-composition-id="cortes-cinema" data-width="1080" data-height="1920" data-fps="30" data-duration="{dur_s}" data-motion-blur="on">
  <video id="vid" src="video.mp4" controls playsinline preload="auto"></video>
  <div id="vignette"></div>
  <div id="grain"></div>
  {f'<div id="hook">{tit_esc}</div>' if tit_esc else ''}
  <div id="cap"></div>
  <div id="bar"></div>
</div>
<script>
const CUES = {cues_json};
const DUR = {dur_s};
const cap = document.getElementById('cap');
const hook = document.getElementById('hook');
const bar = document.getElementById('bar');
function renderAt(t) {{
  if (hook) hook.classList.toggle('off', t > 3.2);
  bar.style.width = Math.min(100, (t / DUR) * 100) + '%';
  const c = CUES.find(x => t >= x.a && t < x.b);
  if (!c) {{ cap.textContent = ''; return; }}
  const hi = new Set(c.h || []);
  const words = c.t.split(/\\s+/);
  cap.replaceChildren();
  words.forEach((w, i) => {{
    if (i > 0) cap.append(' ');
    const sp = document.createElement('span');
    sp.textContent = w;
    if (hi.has(i)) sp.className = 'hi';
    cap.append(sp);
  }});
}}
const vid = document.getElementById('vid');
function ajustar() {{
  const root=document.getElementById('root');
  root.style.transformOrigin='top left';
  root.style.transform='scale('+Math.min(innerWidth/1080,innerHeight/1920)+')';
}}
window.addEventListener('resize',ajustar);
ajustar();
vid.addEventListener('timeupdate', () => renderAt(vid.currentTime));
window.__renderFrame = renderAt;
renderAt(0);
</script>
</body>
</html>
"""



def gerar_pacote_cinema(raiz,base,estilo):
    if estilo not in ESTILOS_CINEMA:
        raise ValueError('Escolha um estilo de colagem.')
    meta=ler(base.with_suffix('.meta.json'),{})
    visual=ler(base.with_suffix('.visual.json'),{})
    video=base.with_suffix('.base.mp4')
    if not video.is_file() or video.is_symlink():
        raise ValueError('A colagem precisa do vídeo sem legendas.')
    titulo=next((t['texto'] for t in visual.get('titulos',[])),meta.get('title','')[:60])
    linhas=[[c['start'],c['end'],c['text'],[]] for c in meta.get('cues',[])]
    pagina=_html_cinema(titulo,meta['duration'],linhas,estilo)
    pasta=raiz/'Cinema'/(base.parent.name+'-'+base.name+'-'+estilo+'-'+uuid4().hex[:8])
    pasta.mkdir(parents=True)
    try:
        try:os.link(video,pasta/'video.mp4')
        except OSError:shutil.copyfile(video,pasta/'video.mp4')
        (pasta/'index.html').write_text(pagina,encoding='utf8')
    except OSError:
        shutil.rmtree(pasta,ignore_errors=True)
        raise
    return str(pasta/'index.html')
