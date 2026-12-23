<p align="center">
  <img src="work/CortesLive/Cortes-Studio.svg" alt="Logo do Cortes Studio" width="112" height="112">
</p>

<h1 align="center">Cortes Studio · 0.9.11</h1>

Transforme uma gravação ou live em cortes verticais com legendas em português. O app procura falas completas, acompanha o rosto em cena e gera vídeos **1080 × 1920 a 30 fps** para você revisar antes de publicar.

[Baixar o código em ZIP](https://github.com/Balbinramex/cortes-studio-app/archive/refs/heads/main.zip) · [Windows](#windows) · [macOS](#macos) · [Primeiro corte](#primeiro-corte) · [Trocar o azul](#legendas) · [Atualizações](#atualizações) · [Ajuda](#ajuda)

## Instalar sem compilar

Abra a [página de versões](https://github.com/Balbinramex/cortes-studio-app/releases). O instalador para Windows é publicado após o teste. O DMG é anexado quando a verificação no Mac do mesmo commit termina. Compare o SHA-256 do download com o arquivo de somas da versão. Os pacotes não têm certificado comercial nem notarização. Políticas do sistema podem impedir a abertura. Nesse caso use o código e as instruções abaixo.

- **Windows x64**. Execute o EXE e abra Cortes Studio pelo menu Iniciar. O assistente oferece instalar Python 3.12, FFmpeg e Deno via WinGet. Após instalar componentes, abra de novo pelo menu. O primeiro uso ainda precisa de internet. Não apague a pasta da fila ao trocar de versão.
- **Mac com Apple Silicon**. Monte o DMG e abra **Instalar.command**. Requer Homebrew. Ele prepara as dependências e os modelos e instala em Aplicativos se o destino estiver livre. Para substituir uma instalação antiga, feche o app e faça a troca no Finder. A atualização a partir dos fontes continua exigindo o Xcode. Guarde a cópia anterior até testar.
- Para verificar a instalação, clique em **Painel → Lives e entrega → Executar diagnóstico**. O primeiro processamento pode baixar modelos adicionais. O modo econômico limita as threads da codificação. Uma cópia sem legendas ocupa espaço adicional por corte.

O ZIP contém o código e os scripts de instalação. Extraia a pasta antes de começar. No Windows, use o iniciador. No Mac, compile o aplicativo seguindo as instruções abaixo.

## Reprises do Panda Video

Cole o endereço HTTPS de um player Panda Video no campo de link. Use uma gravação autorizada no formato de player com caminho `/embed/?v=…`. O app escolhe a maior resolução com áudio disponível e importa a parte selecionada. Suporta reprises VOD com faixas fMP4 separadas em intervalos de bytes. Para transmissões em andamento, conteúdo protegido e outros formatos, aguarde a reprise ou use um MP4 autorizado.

- **Mac**. Abra as opções de captura. Escolha início e duração em minutos. Duração zero vai até o fim.
- **Windows**. Ajuste **Início Panda (min)** e **Minutos**. Para a gravação inteira, use zero em ambos. Ao atualizar uma instalação anterior no Mac, rode o instalador de dependências para incluir requests.
- Para começar na marca de uma hora, informe 60 no início. Use 2 minutos para um primeiro teste. Selecione palavras-chave ou deixe a seleção editorial automática. O tempo na fila é relativo à gravação completa.

## Corrigir um texto

Para acompanhar a fala, escolha **Exibição → Realce por palavra · fala** no editor de legendas. A palavra ativa recebe cor e sublinhado. O motor usa os tempos da transcrição local. Em cortes com tempos apenas por frase, tenta analisar o áudio novamente e estima as transições sem correspondência. Confira a prévia antes de exportar. O texto revisado é preservado.

Abra **Painel → Fila**, selecione o corte e expanda **Editar legendas do vídeo**. Ouça a fala pelo botão de tempo. Corrija o texto e clique em **Criar versão corrigida**. A cópia mantém a base e os tempos, com novos MP4, SRT e ASS. A edição requer uma base limpa. Sem ela, reimporte o original. Para retirar áudio, use o controle separado **Editar pela transcrição**. Para alterar só o post, edite **Texto para publicação** e salve antes de criar a versão.

Ajuste **Studio**, **Limpo** ou **Impacto**, a fonte, a cor, o tamanho e a posição vertical. Use frases ou uma palavra por vez. Selecione uma linha para visualizar a legenda no quadro real. Studio e Impacto usam a cor nos destaques, Limpo usa a cor no texto inteiro. Para incluir fontes, coloque arquivos TTF ou OTF na pasta Fontes do projeto e reabra o editor. Também é possível criar uma versão só com mudanças de estilo.

Na captura ao vivo, o motor prioriza HLS combinado e aceita faixas HLS separadas de vídeo H.264 e áudio AAC da mesma transmissão, até 1080p. O acesso à fonte continua necessário.

## iPhone com o Mac

Em **Painel → Lives e entrega → Conectar iPhone pelo Mac**, gere um código e abra o endereço indicado no Safari, na mesma rede de confiança. Para fixar o atalho, use **Compartilhar → Adicionar à Tela de Início** e abra o ícone antes de inserir o código. Ele vale cinco minutos e permite um aparelho. Mantenha o Mac acordado e o painel aberto. A sessão permite assistir, baixar, editar e pedir uma reprise com o perfil ativo por até oito horas. **Desligar** revoga o acesso. HTTP local sem criptografia. Evite redes públicas. Sem instalação de perfil, assinatura iOS ou envio de arquivos para um servidor externo pelo recurso de conexão.

## Primeiro corte

O guia **Seu primeiro corte** abre na primeira execução. Clique em **Tutorial** para revê-lo.

1. Clique em **Vídeos** e escolha um MP4 com áudio. Experimente um minuto de fala em português com uma pergunta e uma resposta completas.
2. Se houver só um apresentador, deixe **Pessoa** sem fotos. Para priorizar alguém num painel, selecione fotos dessa pessoa e ative o [foco em grupo](#pessoa).
3. Selecione **Studio** e clique em **Destaque** para trocar o azul. No Mac, abra **Estilo** primeiro. Escolha uma fonte se quiser.
4. Para encontrar uma fala específica, preencha [Palavras-chave](#cortar-por-palavras-chave). Clique em **Gerar cortes** e aguarde a transcrição e a exportação.
5. Assista a cada sugestão. No Windows, dê dois cliques ou use **Assistir**. No Mac, selecione um corte na fila. Confira o início, a última frase, a voz e a posição do rosto.
6. Ajuste o texto do post e clique em **Aprovar**. Em **Aprovados**, use o MP4 para publicar. O app não publica por conta própria.

## Legendas para Reels e Shorts

A sugestão de post busca um exemplo ou uma pergunta relacionada ao assunto. A transcrição fica separada. Quando faltar contexto ou o modelo local estiver indisponível, o campo pode ficar vazio. Você pode escrever o texto manualmente.

1. Selecione um corte novo ou antigo. No Mac, abra **Texto do post → Sugerir legenda**. No Windows e no Painel, use **Sugerir para Reels** ou **Sugerir para Shorts**.
2. Compare o texto de **Reels** com a versão curta de **Shorts**. Use a primeira linha como título do Short e, se houver, o segundo parágrafo como descrição.
3. **Copiar sugestão** preserva o texto atual. **Usar no post** substitui o texto no editor. No Mac a mudança é salva imediatamente, inclusive em Aprovados. No Painel, salve ou aprove depois de revisar. No Windows, aprove para salvar.

A redação usa regras locais e, em Macs compatíveis, pode consultar o modelo disponível no próprio aparelho. Confira contexto e autoria antes de publicar.

## Cortar por palavras-chave

Antes de iniciar uma captura, importar uma reprise ou gerar cortes de um vídeo, preencha **Palavras-chave**. Por exemplo, digite `liderança, ponto de virada, plano de ação`. Para monitorar canais, use o campo da aba **Painel → Lives e entrega** antes de clicar em **Monitorar**.

- Basta reconhecer uma das expressões. A busca ignora acentos, pontuação e maiúsculas e exige palavras inteiras, na ordem escrita. “Ação” também encontra “ACAO”, mas não “reação”.
- O app procura incluir cerca de 12 segundos anteriores e 20 posteriores à fala. Ajusta os limites às frases disponíveis e agrupa menções próximas. Ao vivo, aguarde a continuação e o processamento dos blocos. No início e no fim pode haver menos contexto.
- A busca substitui a escolha automática por tema, tipo, duração e pontuação. Continuam valendo a seleção visual, o estilo e a quantidade do perfil. Confira a expressão no detalhe do corte no Painel e revise quem falou.
- Se nenhuma expressão for reconhecida, o app não gera sugestões aleatórias. Confira o trecho importado e experimente uma palavra mais curta ou outra forma de dizer a frase. A busca depende da transcrição.
- Limpe o campo para voltar ao modo automático. Pela linha de comando, acrescente `--palavras "liderança, plano de ação"`.

## Painel de edição

O botão **Painel** abre o navegador padrão no próprio computador. Não compartilhe a URL da mesa de edição. Use **Encerrar painel** ao terminar. Se fechar a aba, o servidor se encerra após cerca de cinco minutos sem atividade.

1. Em **Perfis**, escolha **Sem perfil**, dê um nome e configure cor, fonte, logotipo, estilo, tema, tipo de fala, duração, quantidade e tom do post. Para focar em alguém, informe até oito caminhos de fotos, um por linha. Use arquivos próprios ou autorizados. Clique em **Salvar e ativar**. O perfil passa a valer nas próximas gerações. Fotos escolhidas diretamente na janela do app têm prioridade. Desative o perfil antes de mudar de pessoa.
2. Gere cortes na janela principal. Com um perfil, a seleção local pontua as falas e evita sobreposição por trecho analisado. O filtro de tema considera qualquer palavra relevante digitada. Em lives, a análise ocorre por janela. A quantidade é um limite, sem garantia de preencher a fila.
3. Em **Fila**, procure uma frase ou tema, escolha uma categoria, ajuste a duração e use **Top 10**. A nota estima a força da abertura, o fechamento, o ritmo e a duração. Os marcadores usam regras de linguagem. Confira contexto, sentido e autoria antes de aprovar. Desmarque **Ocultar similares** para comparar revisões.
4. Em **Editar pela transcrição**, marque palavras ou revise as sugestões de vícios de fala. **Criar versão** gera outra entrada e mantém o original. Confira os pontos de corte. Vídeos antigos sem base limpa mantêm a legenda já gravada. Os efeitos opcionais incluem aproximação em ênfases, legenda por palavra, redução de ruído, volume nivelado e contraste. A imagem de apoio usa uma foto do **Banco de imagens** local por até dois segundos quando o nome ou título coincide com a fala.
5. Edite e copie o post ou aprove o vídeo. Em **Exportar**, escolha 9:16, 4:5, 1:1 ou 16:9. Os formatos maiores preservam o enquadramento vertical sobre fundo desfocado. Veja **Exportados**. **Projeto CapCut** separa o vídeo vertical sem legendas e o SRT em **Projetos**. Com pycapcut instalado, tenta criar também um rascunho local experimental com duas faixas. A compatibilidade depende da versão do CapCut. Se necessário, importe os dois arquivos separadamente. Efeitos do app não viram camadas individuais.
6. A referência acústica é opcional. Baixe o modelo pelo painel antes de fornecer uma gravação com voz isolada. A comparação usa até os primeiros 12 segundos de cada arquivo e serve para revisão. Um valor alto não comprova identidade ou autoria.
7. Em **Lives e entrega**, coloque links HTTPS do YouTube, um por linha. Clique em **Monitorar** e, se desejar, ative notificações. A checagem roda a cada dois minutos enquanto o painel estiver aberto e sem captura. Uma transmissão por vez. **Parar** encerra o monitor e solicita a parada da captura. Falhas de conexão, bloqueios e atrasos do YouTube podem impedir a captura.
8. **Duas câmeras** requer gravações locais alinhadas desde o início, com microfones separados e até 30 minutos. A montagem em 720p alterna por volume e mistura o áudio. Abra o resultado em **Vídeos**.
9. **Revisar no celular** gera um link temporário apenas para assistir e aprovar o corte selecionado. Use rede privada confiável. Qualquer pessoa com o link e acesso à rede pode usá-lo por dez minutos, até a aprovação ou a revogação. Sem criptografia no Wi-Fi. O firewall precisa permitir a conexão.
10. A cópia para o **Google Drive** requer uma pasta sincronizada local já configurada. Ao ativar, o painel copia todos os aprovados atuais e futuros para a subpasta Cortes Studio. Confira os destinatários e o estado da sincronização no Drive. Desativar ou arquivar não remove cópias anteriores.

## Windows

Para Windows 10 ou 11 x64 com Python 3.12, Tcl/Tk e o iniciador `py`. A interface usa Tkinter e o Whisper roda na CPU. Não é preciso configurar uma GPU.

1. Abra o PowerShell e instale os componentes que faltam. O Deno é usado pelo yt-dlp para o YouTube.

   ```powershell
   winget install -e --id Python.Python.3.12
   winget install -e --id Gyan.FFmpeg
   winget install -e --id DenoLand.Deno
   ```

2. Feche o PowerShell e abra outra janela. Verifique a instalação.

   ```powershell
   py -3.12 -c "import tkinter"
   ffprobe -version
   ffmpeg -hide_banner -filters | Select-String ' ass '
   deno --version
   ```

3. Extraia o ZIP em uma pasta gravável, por exemplo `C:\CortesStudio`. Dê dois cliques em **Cortes-Studio.cmd**. Mantenha a janela do terminal aberta. O iniciador prepara a pasta `.venv` na primeira execução.
4. Siga o [tutorial](#primeiro-corte). No primeiro processamento, mantenha a internet conectada para baixar o Whisper base multilíngue e, se o foco estiver ligado, o detector YuNet. Os modelos ficam em cache.
5. Use **Abrir pasta** para acessar `%USERPROFILE%\Videos\Cortes Studio`. A fila e os aprovados ficam nessa pasta mesmo depois de atualizar o código.

**Quem está na 0.8.0 precisa baixar o ZIP atualizado uma vez.** Feche o programa antigo, extraia a nova pasta fora da anterior e abra o novo **Cortes-Studio.cmd**. A fila continua no mesmo local. Para testar apenas a instalação e a abertura da janela, execute `.\Cortes-Studio.cmd --teste` no PowerShell, na pasta extraída.

## macOS

Use um Mac com Apple Silicon, Homebrew e Xcode 26 com o SDK do macOS 26 para compilar. O app tem como alvo macOS 14 ou superior. O editor opcional da Apple exige macOS 26 com o modelo disponível. O modo **Local** usa regras de seleção.

Abra o Terminal na pasta extraída, onde fica este README. Execute os blocos na mesma janela.

### 1. Preparar as ferramentas

```bash
brew install python@3.12 ffmpeg ffmpeg-full whisper.cpp yt-dlp deno
ENGINE="$HOME/.local/share/cortes-studio/engine"
DADOS="$HOME/Documents/Cortes Studio"
mkdir -p "$ENGINE/assets/models" "$DADOS/work/CortesLive" work/clang
python3.12 -m venv "$ENGINE/.venv"
"$ENGINE/.venv/bin/python" -m pip install requests numpy opencv-python Pillow onnxruntime kaldi-native-fbank psutil pycapcut==0.0.4
command -v whisper-cli ffprobe yt-dlp
"$(brew --prefix ffmpeg-full)/bin/ffmpeg" -hide_banner -filters | grep ' ass '
```

### 2. Baixar os modelos

Em uma instalação nova, baixe o [Whisper multilíngue](https://huggingface.co/ggerganov/whisper.cpp) e o [YuNet](https://huggingface.co/opencv/face_detection_yunet). Se você já tem os modelos nesses caminhos, pule este bloco para mantê-los.

```bash
curl -fL --retry 2 https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin \
  -o "$DADOS/work/CortesLive/rapido.bin"
curl -fL --retry 2 https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx \
  -o "$ENGINE/assets/models/face_detection_yunet_2023mar.onnx"
```

### 3. Compilar e abrir

```bash
bash work/app/build-editor.sh && bash work/app/compile.sh && bash work/app/Bundle.sh
open work/kit0910
```

Arraste **Cortes Studio.app** para **Aplicativos**. Abra-o e permita acesso a Documentos para salvar os resultados. A assinatura é local. Mantenha a pasta do motor e os modelos no disco.

Se você usa uma pasta de dados anterior, defina `CORTES_DADOS` e `CORTES_ENGINE` com os caminhos absolutos antes de executar `Bundle.sh`. O primeiro deve conter `work/CortesLive/rapido.bin` e o segundo, `.venv` e `assets/models`. Esses caminhos ficam gravados na sua cópia local do app.

## Atualizações

A partir da versão 0.8.1, **Verificar ao abrir** vem ativado. Na abertura, o app consulta a branch `main` do repositório público. Se houver mudanças, ele mostra o identificador e a mensagem do último commit, depois pergunta se você deseja preparar a atualização. Aguarda a conclusão de um corte em andamento antes de perguntar. Se você recusar, pode voltar a consultar quando quiser.

- **Windows**. Use **Verificar atualizações** na barra superior ou desmarque **Verificar ao abrir**. Ao aceitar, aguarde a mensagem de conclusão. Feche o app e abra o mesmo `Cortes-Studio.cmd` para usar a cópia nova. Cada atualização utiliza uma pasta isolada em `.versoes`, com espaço próprio para o Python e dependências. O iniciador só muda de versão depois de testar a abertura da janela. Para voltar à cópia original, feche o app e renomeie `.versoes/ativa` para `ativa.bak`.
- **Mac**. Abra o menu **Atualizações**. Ao aceitar, aguarde a compilação local com o Xcode. Clique em **Mostrar no Finder**, encerre o app e arraste a cópia nova para **Aplicativos**. A versão em execução fica intacta até você concluir a troca.

A consulta usa o GitHub sem login e não envia vídeos, links da fonte, fotos ou transcrições. A verificação manual avisa se estiver sem conexão. O pacote é baixado somente após a confirmação. O app compara os arquivos com os do commit exibido antes de usar a atualização. Guarde o código em uma pasta separada das mídias.

## YouTube e transmissões

Cole um link HTTPS público no campo da fonte. Use apenas conteúdos que você tem autorização para editar.

| Objetivo | macOS | Windows |
| --- | --- | --- |
| Testar uma gravação ou replay | Nos ajustes, escolha **Do início** e **Usar 2 min**. Clique em **Buscar do início**. | Deixe **Ao vivo agora** desmarcado, selecione **2** em **Minutos** e clique em **Gerar cortes**. |
| Capturar a partir de agora | Escolha **Agora** e clique em **Iniciar captura**. | Marque **Ao vivo agora** e clique em **Gerar cortes**. |
| Encerrar | Use **Parar captura**. | Use **Parar**. |

A busca do início lê até 180 minutos e depende de retrocesso disponível durante uma live. A análise começa após o download do intervalo. Para ignorar uma introdução longa, aumente os minutos ou abra uma gravação local. Para acompanhar em tempo real, a fonte precisa oferecer uma faixa compatível com áudio e vídeo juntos. Também é possível colar uma URL HLS `.m3u8`.

Aguarde as exportações pendentes antes de fechar. Reconexões podem deixar lacunas. O app não importa cookies do navegador. Se o YouTube exigir login ou ainda estiver processando o replay, use um arquivo local autorizado.

## Legendas

**Para trocar o azul**, abra **Estilo → Studio → Destaque** no Mac ou escolha **Studio → Destaque** no Windows. Escolha a cor no seletor do sistema. Ela será usada nas palavras destacadas e no sublinhado dos próximos cortes. Os trechos já exportados mantêm o visual original.

| Estilo | Resultado |
| --- | --- |
| Studio | Movimento suave, cor de destaque ajustável e sublinhado animado |
| Limpo | Letras brancas e transição discreta, sem sublinhado |
| Impacto | Caixa alta, entrada rápida e destaques amarelos |

- **Fonte**. Use **Importar TTF ou OTF** no Mac ou **Fonte TTF / OTF** no Windows. Escolha um arquivo válido de até 32 MB. A sessão guarda uma cópia local da fonte. Use uma fonte que você possa incorporar ao vídeo. O app usa Arial por padrão no Windows e solicita Trueno no Mac, com substituição pelo sistema se necessário.
- **Tamanho e posição**. Ajuste entre 70% e 130%. A posição marca o centro da legenda, entre 600 e 1550 px a partir do topo. Um valor menor sobe o texto. Confira o resultado no MP4.
- **Restaurar**. No Mac, **Azul padrão** recupera apenas a cor. **Restaurar padrão** no Mac ou **Restaurar** no Windows também redefine fonte, posição, tamanho e estilo.

## Pessoa

Em **Pessoa**, selecione de uma a oito fotos JPG, PNG ou WebP da mesma pessoa, com um rosto por imagem. Combine uma foto frontal com outras de ângulos diferentes. A comparação visual acontece no computador.

- Para painéis e entrevistas, use **Focar mesmo com outras pessoas** no Mac ou **Foco em grupo** no Windows. Comece com zoom de 100% e aumente até 160% se precisar aproximar.
- Com o modo de grupo desligado e fotos selecionadas, a triagem prioriza planos individuais. Cenas ambíguas podem ficar de fora.
- Sem fotos, o app pode acompanhar o rosto mais visível. Desative o acompanhamento para manter o recorte central.
- No Mac, crie uma subpasta por pessoa em `~/Documents/Cortes Studio/Referencias/`, coloque as fotos ali e reabra o app para reutilizar os perfis.

**Confira quem está falando.** Uma pessoa em silêncio, em um telão ou ouvindo outro participante pode aparecer no enquadramento. A foto orienta a seleção visual e não identifica a voz.

## Revisão e arquivos

O motor transcreve o áudio em português e procura falas com fechamento. A seleção local busca trechos de 9 a 65 segundos nas gravações e de 17 a 65 segundos ao vivo. **Encurtar pausas** remove parte dos intervalos longos sem palavras. Confira respirações e transições.

O Windows trabalha com uma gravação por vez e abre o vídeo no reprodutor do sistema. O Mac também oferece importação em lote, player integrado, **Arquivar**, **Voltar para a fila** e **Camadas**.

No Mac, pause a prévia e use **Camadas → Usar este instante**. Insira uma imagem de apoio ou um texto curto e selecione **Criar nova versão**. Para **Atrás da pessoa**, instale o modelo opcional compatível `selfie_multiclass_256x256.onnx` em `$ENGINE/assets/models`. Sem o modelo, use texto na frente. A busca de imagens consulta o Wikimedia Commons. Confira a licença e os créditos da imagem. O editor opcional Antigravity envia texto ao serviço e pode consumir cota.

As pastas ficam em `~/Documents/Cortes Studio` no Mac e em `%USERPROFILE%\Videos\Cortes Studio` no Windows, salvo configuração personalizada.

| Pasta | Conteúdo |
| --- | --- |
| `Meus Cortes` | Sessões com vídeo, miniatura, transcrição, legendas, metadados e arquivos de revisão |
| `Aprovados` | MP4 com legenda incorporada, ASS com estilo e movimento, SRT com texto e tempos e `Texto.txt` para a publicação |

Editar o texto do post altera `Texto.txt`. Para evitar legendas duplicadas, não sobreponha o SRT ao MP4 já legendado. Compartilhe apenas os arquivos que pretende divulgar. As sessões podem conter transcrições e fontes pessoais.

## Ajuda

| Sintoma | O que verificar |
| --- | --- |
| A fila está vazia | Tente uma fala mais longa, amplie o intervalo ou teste sem fotos. Confira o áudio e a pasta da sessão. |
| O Windows não encontra `py` ou `tkinter` | Instale o [Python 3.12 para Windows](https://www.python.org/downloads/windows/) com o launcher e Tcl/Tk. Abra um novo terminal. |
| Erro de DLL ao importar o Whisper | Instale o [Microsoft Visual C++ Redistributable x64](https://aka.ms/vs/17/release/vc_redist.x64.exe) e execute o iniciador novamente. |
| Falta o filtro `ass` | Instale a versão completa do FFmpeg com libass. Confira os comandos de verificação da sua plataforma. |
| O modelo de voz não abriu | No Mac, confira o arquivo `rapido.bin` e o comando `whisper-cli`. No Windows, confira a conexão para o primeiro download. |
| O YouTube demora para responder | A primeira consulta leva até 30 s. Se necessário, o app repete por IPv4 por até 90 s e tenta a importação direta apenas para gravações publicadas. Use **Parar** para cancelar. Confira o acesso ao vídeo no navegador, o comando `deno --version` e a conexão. Como alternativa, escolha **Vídeos** e abra a gravação local. |
| O YouTube deixou de abrir | Atualize o yt-dlp com `brew upgrade yt-dlp` no Mac ou `.\.venv\Scripts\python.exe -m pip install -U "yt-dlp[default]"` no Windows. |
| A exportação parou | Verifique o espaço livre. Reserve vários GB para a mídia temporária e os cortes. |

## Testes

Na raiz do projeto, após preparar as dependências, execute o comando do seu sistema. A suíte cria vídeo e áudio de teste, renderiza legendas, mede a cor dos pixels e verifica os arquivos aprovados.

**Windows**

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s work/CortesLive -p "teste*.py"
```

**macOS**

```bash
"$HOME/.local/share/cortes-studio/engine/.venv/bin/python" -m unittest discover -s work/CortesLive -p 'teste*.py'
```
