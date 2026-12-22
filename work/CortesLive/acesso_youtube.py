from urllib.parse import parse_qs,urlsplit
import re

def verificar_canal(url):
    u=urlsplit(url.strip())
    if u.scheme!='https' or u.netloc.lower() not in ('www.youtube.com','youtube.com','m.youtube.com','youtu.be'):
        raise ValueError('Use um link HTTPS do YouTube.')
    caminho=u.path.rstrip('/')
    if u.hostname=='youtu.be':
        video=caminho[1:]
    elif caminho=='/watch':
        video=parse_qs(u.query).get('v',[''])[0]
    elif re.fullmatch(r'/(?:live|embed|shorts)/[a-zA-Z0-9_-]{11}',caminho):
        video=caminho.split('/')[-1]
    elif re.fullmatch(r'/(?:@[^/]+|(?:channel|c|user)/[^/]+)(?:/live)?',caminho):
        return 'https://www.youtube.com'+caminho.removesuffix('/live')+'/live'
    else:
        video=''
    if not re.fullmatch(r'[a-zA-Z0-9_-]{11}',video):
        raise ValueError('Cole o link direto da transmissão ou o endereço do canal.')
    return 'https://www.youtube.com/watch?v='+video
