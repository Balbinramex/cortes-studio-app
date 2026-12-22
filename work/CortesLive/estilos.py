"""Preferências de uma captura. A fonte acompanha a sessão no computador."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import shutil

PRESETS = ('studio', 'limpo', 'impacto')


@dataclass(frozen=True)
class Estilo:
    nome: str = 'studio'
    tamanho: int = 100
    altura: int = 1250
    fonte: Path | None = None
    cor: str | None = None
    cor_editada: bool = False

    @property
    def destaque(self):
        if self.cor:
            rgb = self.cor.removeprefix('#').upper()
            bgr = rgb[4:] + rgb[2:4] + rgb[:2]
            return bgr, bgr
        return 'FFEA9F', 'FFD653'

    def __post_init__(self):
        if self.nome not in PRESETS or not 70 <= self.tamanho <= 130 or not 600 <= self.altura <= 1550:
            raise ValueError('Confira o estilo, o tamanho (70 a 130) e a posição (600 a 1550).')
        if self.cor is not None and not re.fullmatch(r'#?[0-9a-fA-F]{6}',self.cor):
            raise ValueError('Cor inválida. Use seis dígitos hexadecimais, como #52BFFF.')
        if not self.fonte:
            return
        if (self.fonte.suffix.lower() not in ('.ttf', '.otf') or not self.fonte.is_file()
                or not 0 < self.fonte.stat().st_size <= 32 * 1024**2):
            raise ValueError('Escolha uma fonte TTF ou OTF de até 32 MB.')
        from PIL import ImageFont
        try:
            face = ImageFont.truetype(str(self.fonte), 100)
            family, variant = face.getname()
        except (OSError, ValueError) as err:
            raise ValueError('Não foi possível abrir a fonte. Selecione outra TTF ou OTF.') from err
        if not family.strip() or re.search(r'[,{}\\\x00-\x1f]', family):
            raise ValueError('O nome interno da fonte é incompatível com a legenda ASS.')
        object.__setattr__(self, '_face', face)
        object.__setattr__(self, '_family', family)
        object.__setattr__(self, '_variant', variant.lower())

    def cabecalho(self, header):
        if self.fonte:
            bold = any(k in self._variant for k in ('bold', 'black', 'heavy'))
            italic = 'italic' in self._variant or 'oblique' in self._variant
            return header.replace('Voz,Trueno,', 'Voz,' + self._family + ',').replace(
                ',-1,-1,0,0,', f',{-int(bold)},{-int(italic)},0,0,')
        if os.name == 'nt':
            header = header.replace('Voz,Trueno,', 'Voz,Arial,')
        if self.nome != 'studio':
            return header.replace(',-1,-1,0,0,', ',-1,0,0,0,')
        return header

    def ajustar(self, txt, tamanho):
        if self.fonte:
            # Mede a largura da variante selecionada, inclusive para fontes expandidas.
            largura = max(1, self._face.getlength(txt))
            return min(tamanho, max(1, int(90000 / largura)))
        return min(tamanho, int(1390 / max(1, len(txt))))


def copiar_fonte(fonte, pasta):
    if fonte is None:
        return ''
    destino = pasta / '.fontes' / ('legenda' + fonte.suffix.lower())
    destino.parent.mkdir(exist_ok=True)
    if not destino.exists() or not fonte.samefile(destino):
        shutil.copyfile(fonte, destino)
    return ':fontsdir=.fontes'


def fonte_da_sessao(pasta):
    for ext in ('ttf', 'otf'):
        arq = pasta / '.fontes' / ('legenda.' + ext)
        if arq.is_file():
            return arq
