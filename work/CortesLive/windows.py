"""Interface de revisão para Windows. O motor roda em outro processo."""
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from queue import Queue
from threading import Thread
from hashlib import sha256
import json
import os
import shutil
import subprocess as sp
import sys

from estilos import Estilo, PRESETS
from atualizar import verificar, instalar_windows, PROJETO

RAIZ = Path.home() / 'Videos' / 'Cortes Studio'
MOTOR = Path(__file__).resolve().with_name('live.py')
YUNET = 'face_detection_yunet_2023mar.onnx'
YUNET_SHA = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
YUNET_URL = 'https://huggingface.co/opencv/face_detection_yunet/resolve/main/' + YUNET


def detector(raiz):
    destino = raiz / 'Modelos' / YUNET
    if destino.is_file() and sha256(destino.read_bytes()).hexdigest() == YUNET_SHA:
        return destino
    with urlopen(YUNET_URL, timeout=60) as resposta:
        dados = resposta.read(2_000_000)
    if sha256(dados).hexdigest() != YUNET_SHA:
        raise ValueError('Não consegui validar o modelo de rosto. Confira a conexão.')
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    return destino


def argumentos(fonte, estilo, fotos, grupo, zoom, agora, minutos, encurtar, raiz, palavras='', inicio_panda=0):
    fonte = fonte.strip().strip('"')
    if not fonte:
        raise ValueError('Escolha um vídeo ou cole o link da gravação.')
    cmd = [sys.executable, '-X', 'utf8', '-u', str(MOTOR), fonte, '--saida',
           str(raiz / 'Meus Cortes'), '--estilo', estilo.nome,
           '--altura', str(estilo.altura), '--tamanho', str(estilo.tamanho)]
    if fonte.startswith('https://'):
        url = urlsplit(fonte)
        if not url.hostname or url.username is not None or url.password is not None:
            raise ValueError('Use uma URL pública sem credenciais.')
        from panda import identificar
        if identificar(fonte):
            if not 0<=int(inicio_panda)<=1440 or not 0<=int(minutos)<=1440:
                raise ValueError('Use de 0 a 1440 minutos no Panda Video.')
            cmd+=['--panda-inicio',str(int(inicio_panda)),'--panda-minutos',str(int(minutos))]
        elif not agora and not url.path.lower().endswith('.m3u8'):
            if url.hostname not in ('youtu.be','youtube.com','www.youtube.com','m.youtube.com'):
                raise ValueError('Para importar uma gravação, use um link do YouTube ou um arquivo.')
            if not 1 <= int(minutos) <= 180:
                raise ValueError('Escolha de 1 a 180 minutos.')
            cmd += ['--reprise', str(int(minutos))]
    elif not Path(fonte).is_file():
        raise ValueError('Arquivo não encontrado. Confira o caminho ou use um link HTTPS.')
    else:
        cmd[5] = str(Path(fonte).resolve())
    if estilo.fonte:
        cmd += ['--fonte-legenda', str(estilo.fonte)]
    if estilo.nome == 'studio' and estilo.cor:
        cmd += ['--cor-destaque', estilo.cor]
    if len(fotos)>8 or any(not Path(f).is_file() for f in fotos):
        raise ValueError('Escolha até oito fotos locais disponíveis.')
    for foto in fotos:
        cmd += ['--foto', str(foto)]
    if fotos and grupo:
        if not 100 <= int(zoom) <= 160:
            raise ValueError('Use zoom de 100 a 160%.')
        cmd += ['--grupo', '--zoom', str(int(zoom))]
    if encurtar:
        cmd.append('--encurtar')
    if palavras.strip():
        from palavras import preparar
        preparar(palavras)
        cmd.append('--palavras='+palavras.strip())
    return cmd


def cortes(raiz):
    for arquivo in sorted((raiz/'Meus Cortes').glob('*/corte-*.meta.json'), reverse=True):
        base = arquivo.parent / arquivo.name.removesuffix('.meta.json')
        if base.with_suffix('.mp4').is_file():
            try:
                yield base, json.loads(arquivo.read_text(encoding='utf-8'))
            except (ValueError, OSError):
                continue


def aprovar(raiz, base, texto):
    pasta = raiz / 'Aprovados' / (base.parent.name + '-' + base.name)
    pasta.mkdir(parents=True, exist_ok=True)
    for ext in ('.mp4', '.ass', '.srt'):
        arq = base.with_suffix(ext)
        if not (pasta / arq.name).exists():
            shutil.copy2(arq, pasta / arq.name)
    (pasta / 'Texto.txt').write_text(texto, encoding='utf-8')
    return pasta


def iniciar(raiz=RAIZ, teste=False):
    import tkinter as tk
    from tkinter import ttk, filedialog, colorchooser, messagebox
    from PIL import Image, ImageTk

    raiz.mkdir(parents=True, exist_ok=True)
    tela = tk.Tk()
    tela.title('Cortes Studio 0.9.11')
    from base64 import b64decode
    from io import BytesIO
    # O atualizador das versões anteriores trata todos os arquivos como texto.
    with Image.open(BytesIO(b64decode(MOTOR.with_name('Cortes-Studio.ico.b64').read_bytes()))) as icone:
        logo=ImageTk.PhotoImage(icone.ico.getimage((32,32)))
        tela.iconphoto(True,logo,ImageTk.PhotoImage(icone.ico.getimage((16,16))),
                       ImageTk.PhotoImage(icone.ico.getimage((64,64))))
    tela.geometry('990x670')
    tela.minsize(850,590)
    estilo = ttk.Style(tela)
    estilo.theme_use('clam')
    fundo, painel, branco, laranja = '#0d1018','#1b1f2a','#f5f6fa','#ff995c'
    tela.configure(bg=fundo)
    estilo.configure('.',background=fundo,foreground=branco,font=('Segoe UI',10))
    estilo.configure('TButton',background='#2c3343',padding=(10,7),borderwidth=0)
    estilo.map('TButton',background=[('active','#464b5d')],foreground=[('disabled','#8990a1')])
    estilo.configure('Gerar.TButton',background=laranja,foreground='#101116',font=('Segoe UI',10,'bold'))
    estilo.map('Gerar.TButton',background=[('active','#ffa07c')])
    estilo.configure('TEntry',fieldbackground=painel,foreground=branco,insertcolor=branco,padding=7)
    estilo.configure('TCheckbutton',indicatorbackground='#414557')
    estilo.map('TCheckbutton',background=[('active',fundo)],indicatorbackground=[('selected',laranja)])
    estilo.configure('TCombobox',fieldbackground=painel,background='#2c3343',padding=5)
    estilo.map('TCombobox',fieldbackground=[('readonly',painel)],foreground=[('readonly',branco)])
    estilo.configure('Treeview',fieldbackground=painel,background=painel,foreground=branco,rowheight=38)
    estilo.configure('Treeview.Heading',padding=(6,7),font=('Segoe UI',10,'bold'),background='#2c3343',foreground=branco)
    estilo.map('Treeview',background=[('selected','#75462f')])
    caixa=ttk.Frame(tela,padding=(20,14))
    caixa.pack(fill='both',expand=True)
    def linha(parent=caixa):
        f=ttk.Frame(parent)
        f.pack(fill='x',pady=5)
        return f
    def botao(f,texto,acao,**kw):
        b=ttk.Button(f,text=texto,command=acao,**kw)
        b.pack(side='left',padx=(0,6))
        return b
    def ajuda():
        messagebox.showinfo('Seu primeiro corte',
            '1. Abra um vídeo com uma fala completa ou cole um link do YouTube ou Panda Video. No Panda, use 0 minutos para ir até o fim. Para testar uma gravação, use 2 minutos.\n\n'
            '2. Deixe Pessoa sem foto para seguir o rosto em cena. Para priorizar alguém, use fotos com um único rosto.\n\n'
            '3. Em Studio, clique em Destaque para trocar a cor. Se quiser, importe sua fonte TTF ou OTF.\n\n'
            '4. Para buscar falas específicas, preencha Palavras-chave (exemplo: liderança, ponto de virada). Deixe vazio para a seleção automática.\n\n'
            '5. Clique em Gerar cortes. A primeira execução baixa os modelos. Dê dois cliques em um corte para conferir voz e legenda. Aprovar salva uma cópia em Aprovados.',
            parent=tela)
        (raiz/'.tutorial080').touch()
    topo=linha()
    ttk.Label(topo,text=' Cortes Studio',image=logo,compound='left',font=('Segoe UI',19,'bold')).pack(side='left',padx=(0,18))
    botao(topo,'Painel',lambda:sp.Popen([sys.executable,'-B','-X','utf8',str(MOTOR.with_name('painel.py')),str(raiz)]))
    botao(topo,'Tutorial',ajuda)
    botao(topo,'Abrir pasta',lambda:os.startfile(str(raiz)))
    desativado = raiz/'.sem-atualizacao-automatica'
    automatico = tk.BooleanVar(value=not desativado.exists())
    eventos = Queue()
    instalando = False
    consultando = False
    pronta = False
    def configurar():
        if automatico.get():
            desativado.unlink(missing_ok=True)
        else:
            desativado.touch()
    def buscar(manual=False):
        nonlocal consultando
        if consultando or instalando or pronta or (not manual and not automatico.get()):
            return
        consultando=True
        ver_btn.configure(text='Consultando…',state='disabled')
        def tarefa():
            try:
                eventos.put(('consulta', verificar(), manual))
            except Exception:
                eventos.put(('offline', None, manual))
        Thread(target=tarefa,daemon=True).start()
    def preparar(sha):
        try:
            instalar_windows(sha, Path(os.environ.get('CORTES_INICIO', PROJETO)))
            eventos.put(('pronta',None,True))
        except Exception as erro:
            print('Atualização interrompida:', type(erro).__name__,flush=True)
            eventos.put(('erro',None,True))
    def receber_versao():
        nonlocal instalando,consultando,pronta
        if ocupado or eventos.empty() or tela.grab_current() is not None:
            return
        tipo,info,manual=eventos.get()
        consultando=False
        ver_btn.configure(text='Verificar atualizações',state='normal')
        if tipo in ('pronta','erro'):
            instalando=False
            gerar.configure(state='normal')
            if tipo=='pronta':
                pronta=True
                ver_btn.configure(text='Reabra para atualizar',state='disabled')
                messagebox.showinfo('Atualização pronta','Feche o aplicativo e abra o mesmo Cortes-Studio.cmd para usar a nova versão.',parent=tela)
            else:
                messagebox.showerror('Atualização interrompida','Confira sua conexão e o espaço em disco. A versão anterior foi mantida.',parent=tela)
            return
        if tipo=='offline' or not info:
            if manual:
                messagebox.showinfo('Atualizações','Não consegui consultar o GitHub. Tente novamente.' if tipo=='offline' else 'Você já está com a versão atual.',parent=tela)
            return
        if not manual and not automatico.get():
            return
        texto = ('Há mudanças na versão pública do Cortes Studio (main, '+info['sha'][:8]+').\n\n'
                 +info['resumo']+'\n\nBaixar e preparar esta atualização para a próxima abertura? '
                 'Seus vídeos e sua fila serão mantidos.')
        if messagebox.askyesno('Atualizar o Cortes Studio?', texto, parent=tela, default='no'):
            instalando=True
            gerar.configure(state='disabled')
            ver_btn.configure(text='Preparando…',state='disabled')
            Thread(target=preparar,args=(info['sha'],),daemon=True).start()
    ver_btn=botao(topo,'Verificar atualizações',lambda:buscar(True))
    ttk.Checkbutton(topo,text='Verificar ao abrir',variable=automatico,command=configurar).pack(side='left')
    fonte=tk.StringVar()
    palavras=tk.StringVar()
    agora,grupo,seguir,encurtar=[tk.BooleanVar(value=v) for v in (False,True,True,False)]
    minutos,zoom,tamanho,altura=[tk.StringVar(value=v) for v in ('2','100','100','1250')]
    preset=tk.StringVar(value='Studio')
    fotos=[]
    cor=None
    tipografia=None
    def arquivo():
        arq=filedialog.askopenfilename(title='Abrir gravação',filetypes=[('Vídeos','*.mp4 *.mov *.mkv *.webm *.avi *.m4v'),('Todos','*')])
        if arq:fonte.set(arq)
    def referencias():
        paths=filedialog.askopenfilenames(title='Fotos de uma pessoa',filetypes=[('Fotos','*.jpg *.png *.jpeg *.webp')])
        if len(paths)>8:return messagebox.showerror('Pessoa','Selecione no máximo oito fotos.')
        if paths:
            fotos[:]=paths
            pessoa.configure(text=f'Pessoa ({len(fotos)})')
    def limpar():
        fotos.clear()
        pessoa.configure(text='Pessoa')
    def importar():
        nonlocal tipografia
        arq=filedialog.askopenfilename(filetypes=[('Fontes','*.ttf *.otf')])
        if arq:
            try:Estilo(fonte=Path(arq))
            except ValueError as e:return messagebox.showerror('Fonte',str(e))
            tipografia=Path(arq)
            fonte_btn.configure(text=tipografia.name[:20])
    def escolher_cor():
        nonlocal cor
        nova=colorchooser.askcolor(color=cor or '#9feaff',title='Cor do destaque e do sublinhado')[1]
        if nova:
            cor=nova
            amostra.configure(fg=nova)
    def restaurar():
        nonlocal cor,tipografia
        cor=tipografia=None
        fonte_btn.configure(text='Fonte TTF / OTF')
        tamanho.set('100')
        altura.set('1250')
        preset.set('Studio')
        previa()
    def previa(*_):
        studio=preset.get()=='Studio'
        cor_btn.configure(state='normal' if studio else 'disabled')
        amostra.configure(fg=(cor or '#9feaff') if studio else ('#ffd947' if preset.get()=='Impacto' else branco),
                          text='SUA IDEIA.' if preset.get()=='Impacto' else 'Sua ideia.')
    def campo(f,nome,var):
        ttk.Label(f,text=nome).pack(side='left',padx=(6,4))
        ttk.Entry(f,textvariable=var,width=5).pack(side='left',padx=(0,8))
    def opcao(f,nome,var):
        ttk.Checkbutton(f,text=nome,variable=var).pack(side='left',padx=(0,10))
    f=linha()
    botao(f,'Vídeos',arquivo)
    ttk.Label(f,text='Arquivo ou link').pack(side='left',padx=5)
    ttk.Entry(f,textvariable=fonte).pack(side='left',fill='x',expand=True)
    inicio_panda=tk.StringVar(value='0')
    campo(f,'Início Panda (min)',inicio_panda)
    campo(f,'Minutos',minutos)
    opcao(f,'Ao vivo agora',agora)
    f=linha()
    ttk.Label(f,text='Palavras-chave (opcional)').pack(side='left',padx=5)
    busca=ttk.Entry(f,textvariable=palavras)
    busca.pack(side='left',fill='x',expand=True)
    ttk.Label(f,text='Separe por vírgulas · 12 s antes e 20 s depois').pack(side='left',padx=5)
    f=linha()
    pessoa=botao(f,'Pessoa',referencias)
    botao(f,'Remover fotos',limpar)
    opcao(f,'Foco em grupo',grupo)
    campo(f,'Zoom %',zoom)
    opcao(f,'Seguir rosto sem foto',seguir)
    opcao(f,'Encurtar pausas',encurtar)
    f=linha()
    ttk.Combobox(f,textvariable=preset,values=[p.capitalize() for p in PRESETS],width=9,state='readonly').pack(side='left',padx=(0,6))
    cor_btn=botao(f,'Destaque',escolher_cor)
    amostra=tk.Label(f,bg=fundo,font=('Segoe UI',11,'bold'))
    amostra.pack(side='left',padx=6)
    fonte_btn=botao(f,'Fonte TTF / OTF',importar)
    campo(f,'Tamanho %',tamanho)
    campo(f,'Topo px',altura)
    botao(f,'Restaurar',restaurar)
    preset.trace_add('write',previa)
    previa()
    mensagens=Queue()
    ocupado=False
    proc=None
    parando=False
    status=tk.StringVar(value='Pronto para editar')
    f=linha()
    gerar=botao(f,'Gerar cortes',lambda:executar(),style='Gerar.TButton')
    parar_btn=botao(f,'Parar',lambda:parar(),state='disabled')
    ttk.Label(f,textvariable=status,wraplength=570).pack(side='left',padx=6)
    area=linha()
    area.pack_configure(expand=True,fill='both')
    area.columnconfigure(0,weight=1)
    area.columnconfigure(2,weight=1)
    area.rowconfigure(0,weight=1)
    lista=ttk.Treeview(area,columns=('tempo','nota','titulo'),show='headings',selectmode='browse')
    for chave,nome,largura in [('tempo','Duração',74),('nota','Nota',55),('titulo','Fila de revisão',220)]:
        lista.heading(chave,text=nome)
        lista.column(chave,width=largura,stretch=chave=='titulo')
    lista.grid(row=0,column=0,sticky='nsew')
    imagem=tk.Label(area,bg=painel,width=18)
    imagem.grid(row=0,column=1,sticky='ns',padx=12)
    texto=tk.Text(area,width=26,wrap='word',bg=painel,fg=branco,insertbackground=branco,
                  relief='flat',padx=12,pady=12,font=('Segoe UI',10))
    texto.grid(row=0,column=2,sticky='nsew')
    dados={}
    def selecionado():
        return dados.get(lista.focus())
    def exibir(*_):
        item=selecionado()
        if not item:return
        base,meta=item
        texto.delete('1.0','end')
        anterior=raiz/'Aprovados'/(base.parent.name+'-'+base.name)/'Texto.txt'
        texto.insert('1.0',anterior.read_text(encoding='utf-8') if anterior.exists() else meta['copy'])
        with Image.open(base.with_suffix('.jpg')) as jpg:
            jpg.thumbnail((162,288))
            imagem.foto=ImageTk.PhotoImage(jpg)
            imagem.configure(image=imagem.foto,width=162)
    def atualizar():
        for base,meta in cortes(raiz):
            id_=str(base)
            if id_ in dados:continue
            dados[id_]=(base,meta)
            metodo=meta.get('method','')
            titulo=metodo+' · '+meta['title'] if metodo.startswith('Palavra-chave') else meta['title']
            lista.insert('','end',iid=id_,values=(f"{meta['duration']:.1f} s",sum(meta['scores']),titulo))
        if dados and not selecionado():
            id_=next(iter(dados))
            lista.focus(id_)
            lista.selection_set(id_)
    def abrir(*_):
        if selecionado():os.startfile(str(selecionado()[0].with_suffix('.mp4')))
    def salvar():
        if selecionado() and messagebox.askyesno('Aprovar','Conferiu a pessoa, a fala e as legendas?'):
            try:os.startfile(str(aprovar(raiz,selecionado()[0],texto.get('1.0','end-1c'))))
            except OSError as e:messagebox.showerror('Aprovação',str(e))
    lista.bind('<<TreeviewSelect>>',exibir)
    lista.bind('<Double-1>',abrir)
    f=linha()
    botao(f,'Assistir',abrir)
    botao(f,'Atualizar fila',atualizar)
    botao(f,'Aprovar',salvar,style='Gerar.TButton')
    def sugerir_post(formato):
        if not selecionado():
            return messagebox.showinfo('Texto do post','Selecione um corte na fila.')
        from redacao import do_corte
        try:
            r=do_corte(selecionado()[1],raiz)
        except (KeyError,ValueError):
            return messagebox.showerror('Texto do post','Confira a transcrição do corte.')
        valor=r[formato.lower()]
        janela=tk.Toplevel(tela)
        janela.title('Legenda para '+formato)
        janela.configure(bg=fundo)
        janela.transient(tela)
        janela.grab_set()
        ttk.Label(janela,text=r['motivo'],wraplength=430).pack(padx=18,pady=12)
        previa=tk.Text(janela,width=48,height=13,wrap='word',font=('Segoe UI',11),bg=painel,fg=branco,padx=12,pady=12)
        previa.insert('1.0',valor)
        previa.configure(state='disabled')
        previa.pack(padx=18)
        def usar():
            texto.delete('1.0','end')
            texto.insert('1.0',valor)
            janela.destroy()
        def copiar():
            tela.clipboard_clear()
            tela.clipboard_append(valor)
            status.set('Sugestão copiada.')
            janela.destroy()
        a=linha(janela)
        botao(a,'Usar no post',usar,style='Gerar.TButton')
        botao(a,'Copiar sugestão',copiar)
        botao(a,'Fechar',janela.destroy)
    botao(f,'Sugerir para Reels',lambda:sugerir_post('Reels'))
    botao(f,'Sugerir para Shorts',lambda:sugerir_post('Shorts'))
    def trabalhar(cmd,usar_rosto):
        nonlocal proc
        try:
            env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8',CORTES_STOP_STDIN='1',CORTES_ASR='faster-whisper')
            env.pop('YUNET',None)
            if usar_rosto:
                mensagens.put('Preparando o detector de rostos…')
                env['YUNET']=str(detector(raiz))
            if parando:return
            with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,env=env,
                          text=True,encoding='utf-8',errors='replace') as processo:
                proc=processo
                if parando:enviar_parada()
                ultima=''
                for msg in processo.stdout:
                    if 'http' not in msg.lower() and msg.strip():
                        ultima=msg.strip()[:220]
                        mensagens.put(ultima)
                if processo.wait() and not parando:
                    if not ultima:
                        mensagens.put('Falha ao processar. Confira o registro no terminal.')
        except (OSError,ValueError) as e:
            mensagens.put('Falha ao preparar o motor ou o detector. '+str(e)[:110])
        finally:
            proc=None
            mensagens.put(None)
    def executar():
        nonlocal ocupado,parando
        if ocupado:return
        try:
            escolha=Estilo(preset.get().lower(),int(tamanho.get()),int(altura.get()),tipografia,cor)
            cmd=argumentos(fonte.get(),escolha,fotos,grupo.get(),zoom.get(),agora.get(),minutos.get(),encurtar.get(),raiz,palavras.get(),inicio_panda.get() or 0)
            if not all(shutil.which(k) for k in ('ffmpeg','ffprobe')):
                raise ValueError('Instale FFmpeg e ffprobe pelo guia e reabra o aplicativo.')
        except (OSError,ValueError) as e:return messagebox.showerror('Confira os ajustes',str(e))
        ocupado=True
        parando=False
        gerar.configure(state='disabled')
        parar_btn.configure(state='normal')
        busca.configure(state='disabled')
        status.set('Iniciando…')
        Thread(target=trabalhar,args=(cmd,bool(fotos) or seguir.get()),daemon=True).start()
    def enviar_parada():
        if proc and proc.stdin:
            try:
                proc.stdin.write('parar\n')
                proc.stdin.flush()
            except (OSError,ValueError):pass
    def parar():
        nonlocal parando
        parando=True
        enviar_parada()
        parar_btn.configure(state='disabled')
        status.set('Finalizando o processamento…')
    def receber():
        nonlocal ocupado
        while not mensagens.empty():
            msg=mensagens.get()
            if msg is None:
                ocupado=False
                gerar.configure(state='normal')
                parar_btn.configure(state='disabled')
                busca.configure(state='normal')
                if parando:status.set('Captura interrompida.')
                atualizar()
            else:
                print(msg,flush=True)
                if not parando:status.set(msg)
                if 'Para revisar' in msg:atualizar()
        receber_versao()
        tela.after(250,receber)
    def fechar():
        if instalando:
            messagebox.showinfo('Atualização','Aguarde a preparação da atualização antes de fechar.',parent=tela)
            return
        if ocupado:
            parar()
            tela.after(500,fechar)
        else:tela.destroy()
    tela.protocol('WM_DELETE_WINDOW',fechar)
    atualizar()
    if teste:
        tela.update_idletasks()
        tela.destroy()
        return
    receber()
    def inicio():
        if not (raiz/'.tutorial080').exists():ajuda()
        buscar()
    tela.after(300,inicio)
    tela.mainloop()


if __name__=='__main__':
    if sys.argv[1:] == ['--teste']:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as raiz:
            iniciar(Path(raiz), teste=True)
    else:
        iniciar()
