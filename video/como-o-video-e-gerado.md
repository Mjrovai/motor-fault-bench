---
title: "Como um vídeo narrado nasce de um simulador em HTML"
subtitle: "Como montar a linha de produção simulator-video do zero, no macOS, Windows ou Linux, e rodá-la passo a passo"
date: "8 de dezembro de 2026"
---

# O que este documento explica

Um simulador em HTML (uma página que roda no navegador) entra; sai um vídeo MP4 em 1920×1080 com:

- um cartão de abertura com título e a primeira fala;
- o simulador sendo usado na tela, com um cursor visível, cliques, controles deslizando e molduras de destaque, tudo no instante em que a voz fala daquilo;
- a narração na voz clonada de Marcelo Rovai, em português, inglês ou espanhol;
- um cartão final com o crédito ao modelo de IA que gerou o vídeo;
- legendas em `.srt` e `.vtt`.

Nada sai do computador. A voz é sintetizada localmente pelo OmniVoice; o reconhecimento de fala que confere a narração (faster-whisper) e a gravação da tela (Chrome via Playwright) também rodam no próprio computador.

O guia começa num computador vazio: o que instalar, no macOS, Windows ou Linux, e como preparar a sua própria voz. Depois acompanha um vídeo real em todos os passos. O exemplo usado ao longo do texto é o vídeo do **Motor Fault Bench**, feito em 8 de dezembro de 2026, em inglês e em português, a partir do simulador `demo/index.html` do repositório [motor-fault-bench](https://github.com/Mjrovai/motor-fault-bench). Os dois vídeos estão no YouTube: [inglês](https://youtu.be/jorHDUbYk0g) e [português](https://youtu.be/2vUh7pQFEc8).

Os dois vídeos do Motor Fault Bench (roteiros, conferência da narração, gravação da tela e montagem) e este guia foram gerados pelo Claude Opus 5.5 (Anthropic), trabalhando como agente de programação no Claude Code, sob a direção de Marcelo Rovai.

# Visão geral da linha de produção

| Passo | Script | Entra | Sai |
|---|---|---|---|
| 1. Conferir o computador | `checar.py` | nada | lista do que falta |
| 2. Sondar o simulador | `sondar.py` | o `.html` ou a URL | `work/sonda.json`, `sonda.png`, `sonda-inteira.png` |
| 3. Escrever o roteiro | à mão (o agente) | o que a sonda mostrou | `roteiro.json` |
| 4. Aprovar o roteiro | você | o texto das cenas | sinal verde |
| 5. Narrar | `narrar.py` | `roteiro.json` + Voice Studio | `narracao/c0.wav … cN.wav`, `palavras.json`, `conferencia.txt` |
| 6. Conferir as ações | `gravar.py --checar` | roteiro + `palavras.json` | lista de falhas e avisos |
| 7. Gravar a tela | `gravar.py` | roteiro + narração | `work/frames/` + `work/frames.json` |
| 8. Montar | `montar.py` | quadros + áudio | `<saida>.mp4`, `.srt`, `.vtt`, `work/folha.jpg` |
| 9. Verificar | ffmpeg + olhar | o MP4 | quadros conferidos |
| 10. Entregar | — | o MP4 | caminho, duração e tamanho |

![O fluxo completo: o simulador é sondado, o roteiro é escrito e aprovado, a narração é gerada com a voz clonada e conferida pelo whisper, e o horário de cada palavra comanda a gravação da tela, que a montagem junta com o áudio.](guia-img/00-fluxo.svg){width=100%}

A ideia central é simples: **a narração vem primeiro, e a gravação segue a narração**. A voz é gerada antes; o reconhecimento de fala anota o instante exato de cada palavra; a gravação dispara cada ação da tela no instante da palavra que a anuncia.

# Montar tudo do zero

A linha de produção foi feita e usada num Mac com Apple Silicon (chip da série M). Todas as peças que ela usa existem também para Windows e Linux, e as notas para esses sistemas vêm da documentação de cada ferramenta e da leitura dos scripts. Elas ainda não foram testadas de ponta a ponta no Windows nem no Linux; conte com ajustar um ou outro detalhe ali.

## O que é preciso

| | macOS | Windows | Linux |
|---|---|---|---|
| Computador | Apple Silicon (M1 ou mais novo) | Windows 10 ou 11, x64 | x64 (Ubuntu, Debian, Fedora, Arch…) |
| A voz roda em | GPU do Mac (Metal) | GPU NVIDIA (CUDA) ou CPU | GPU NVIDIA (CUDA) ou CPU |
| Memória para a voz | compartilhada com o sistema: 16 GB de RAM é confortável | GPU com 6 GB de memória de vídeo ou mais (número do Voice Studio para o OmniVoice) | como no Windows |
| Disco livre | alguns GB para os modelos de voz e de fala, mais 1 a 2 GB por vídeo enquanto ele é feito (os quadros gravados) | idem | idem |

Dois limites. O motor de voz local do Voice Studio não roda em Mac com processador Intel, só a interface. O Google Chrome não tem versão para Linux em ARM, então Linux aqui quer dizer x64. Sem GPU, tudo funciona na CPU, só que mais devagar: conte com várias vezes o tempo de narração dado neste guia. Para máquinas com pouca memória de vídeo, o Voice Studio também oferece um OmniVoice quantizado, mais leve ("OmniVoice GGUF"); os scripts pedem o motor `omnivoice` pelo nome (`narrar.py`), então usar o mais leve exige trocar esse nome.

As peças e para que serve cada uma:

| Peça | Para que serve |
|---|---|
| A linha de produção (`video/pipeline/`) | seis scripts Python, o `voices.json` e a referência de ações |
| Python 3.10 ou mais novo (3.12 no Mac do Marcelo), com Playwright, faster-whisper, NumPy e Pillow | roda os scripts; comanda o Chrome; transcreve a narração |
| Google Chrome | o navegador que mostra o simulador e é gravado, sem janela |
| ffmpeg e ffprobe | cortar, juntar e codificar áudio e vídeo |
| Voice Studio, com o motor OmniVoice | sintetiza a fala numa voz clonada; os scripts chamam a API dele em `localhost:3900` |
| A sua amostra de voz | uma gravação curta e a transcrição exata dela, uma por língua |
| Claude Code (opcional) | o agente de IA que escreve o roteiro e roda os passos por você |

## 1. Baixar a linha de produção

Os scripts estão na pasta `video/pipeline/` do repositório [motor-fault-bench](https://github.com/Mjrovai/motor-fault-bench). Clonar o repositório traz a linha de produção, o simulador usado como exemplo e os roteiros e conferências de narração dos dois vídeos (`video/motor-fault-bench/` e `video/motor-fault-bench-pt/`):

```bash
git clone https://github.com/Mjrovai/motor-fault-bench.git
cd motor-fault-bench
```

Sem git, o botão verde **Code → Download ZIP** do GitHub dá os mesmos arquivos. Todos os comandos deste guia rodam dessa pasta.

## 2. Python e as bibliotecas

Os scripts precisam do Python 3.10 ou mais novo (o 3.12 é uma escolha segura), num ambiente virtual só deles, para que as bibliotecas não se misturem com o resto do computador.

**macOS** (Python do [python.org](https://www.python.org/downloads/) ou `brew install python@3.12`):

```bash
python3 -m venv ~/.venvs/simulator-video
~/.venvs/simulator-video/bin/pip install playwright faster-whisper numpy pillow
```

**Linux** (no Debian e no Ubuntu, antes `sudo apt install python3-venv`):

```bash
python3 -m venv ~/.venvs/simulator-video
~/.venvs/simulator-video/bin/pip install playwright faster-whisper numpy pillow
```

**Windows** (Python do [python.org](https://www.python.org/downloads/windows/) ou da Microsoft Store; no PowerShell):

```powershell
py -3.12 -m venv $HOME\.venvs\simulator-video
& $HOME\.venvs\simulator-video\Scripts\python.exe -m pip install playwright faster-whisper numpy pillow
```

Dois detalhes do Windows. O Python do ambiente fica em `Scripts\python.exe`, não em `bin/python`. E os scripts escrevem palavras acentuadas; para que os logs gravados em arquivo não quebrem, ligue o modo UTF-8 uma vez por janela do PowerShell: `$env:PYTHONUTF8 = "1"`.

A primeira narração baixa o modelo de fala `small` do whisper (cerca de 500 MB) do Hugging Face para a pasta de cache do usuário; acontece uma vez só.

## 3. Google Chrome

Os scripts abrem o simulador no Google Chrome **instalado** (`channel="chrome"` no Playwright), não num navegador baixado pelo Playwright. Instale o Chrome pelo [google.com/chrome](https://www.google.com/chrome/), como de costume, em qualquer um dos três sistemas. O Playwright também pode instalá-lo:

```bash
~/.venvs/simulator-video/bin/python -m playwright install chrome
```

No Linux, esse comando pede `sudo`, porque instala o pacote do sistema; `python -m playwright install-deps` acrescenta as bibliotecas de sistema que o Chrome precisa numa instalação mínima.

## 4. ffmpeg

| Sistema | Instalar | Observações |
|---|---|---|
| macOS | `brew install ffmpeg` | antes, o [Homebrew](https://brew.sh), se não estiver lá |
| Windows | `winget install Gyan.FFmpeg` | abra uma nova janela do PowerShell depois, para o `ffmpeg` entrar no PATH |
| Linux | `sudo apt install ffmpeg` (Debian, Ubuntu), `sudo dnf install ffmpeg` (Fedora, com RPM Fusion), `sudo pacman -S ffmpeg` (Arch) | |

`ffmpeg -version` e `ffprobe -version` devem responder.

## 5. Voice Studio

O [Voice Studio](https://github.com/debpalash/VoiceStudio) (licença AGPL-3.0) é um aplicativo que roda modelos de voz no próprio computador. O motor padrão dele é o OmniVoice (k2-fsa), o que clona a voz nestes vídeos. O aplicativo liga um servidor local na porta 3900, e é esse o endereço que os scripts chamam.

**macOS (Apple Silicon) e Linux x64:**

```bash
curl -fsSL https://voicestudio.sh/install | sh
```

**Windows 10/11** (PowerShell):

```powershell
irm https://voicestudio.sh/install.ps1 | iex
```

Ou baixe um instalador da [última versão](https://github.com/debpalash/VoiceStudio/releases/latest): o `.dmg` para macOS, o `.exe` para Windows, o `.AppImage` ou o `.deb` para Linux (também na Snap Store e no AUR).

Depois:

1. Abra o Voice Studio. No primeiro uso ele oferece baixar o modelo OmniVoice, mostra o tamanho e pergunta antes. No Windows e no Linux com placa NVIDIA, usa CUDA; no Mac, Metal.
2. Experimente uma voz à mão em **Voice cloning**, para saber que o motor funciona.
3. Com o aplicativo aberto, `http://localhost:3900/health` no navegador deve responder. É só disso que os scripts precisam: o Voice Studio tem de estar aberto sempre que uma narração roda.

No macOS, "VoiceStudio is damaged and can't be opened" quer dizer que o Gatekeeper bloqueou um aplicativo baixado, não que o arquivo está estragado; o [guia de instalação para macOS](https://github.com/debpalash/VoiceStudio/blob/main/docs/install/macos.md) mostra a solução. Quem desenvolve também pode rodá-lo a partir do código (`git clone`, `bun install`, `bun run setup:api`, `bun run dev`), que liga o mesmo servidor na mesma porta. No Mac do Marcelo ele roda a partir do código, só com o servidor ligado (`bun scripts/dev-backend.mjs`), e a interface web é aberta à parte quando precisa (`bun run dev:frontend`, porta 3901).

## 6. A sua amostra de voz

O OmniVoice clona uma voz a partir de uma gravação curta e da transcrição exata dela, enviadas a cada pedido. A linha de produção precisa de um par por língua em que você vai narrar:

- `ref-<nome>-<língua>-24k.wav`: 10 a 20 s da sua própria voz, sozinha, numa sala silenciosa, em ritmo normal, na língua dos vídeos. O Voice Studio recusa referências com mais de 20 s de fala; 10 a 15 s é o ponto ideal.
- `ref-<nome>-<língua>-24k.txt`: as palavras exatas da gravação, palavra por palavra, com a pontuação que se ouve. Uma palavra errada na transcrição vira palavras erradas na narração.

Grave com qualquer aplicativo (QuickTime, Gravador de Voz do Windows, Audacity) e converta para WAV mono de 24 kHz com o ffmpeg:

```bash
ffmpeg -i minha-gravacao.m4a -ac 1 -ar 24000 ref-eu-pt-24k.wav
```

Corte no fim de uma frase, nunca no meio de uma palavra. Guarde os dois arquivos numa pasta, por exemplo `~/video/vozes/`.

Clone só a sua própria voz, ou uma voz cujo dono concordou por escrito. Cada vídeo diz no cartão final que a narração é uma voz clonada, e deve continuar assim. As amostras do Marcelo não são publicadas.

## 7. Editar o `voices.json`

O `video/pipeline/voices.json` diz onde estão as amostras, qual usar em cada língua, com que ajustes do OmniVoice, e o que os cartões dizem. Mude quatro coisas:

1. `ref_dir`: a pasta das suas amostras (`~/video/vozes`; no Windows, `~` também funciona e quer dizer a pasta do usuário).
2. Em `linguas`, cada `ref`: o nome do arquivo da sua amostra, sem a extensão. Apague as línguas para as quais você não tem amostra; a conferência do próximo passo procura todas as línguas listadas.
3. Em `textos`, os textos dos cartões em cada língua: `voz` (o aviso de voz clonada), `por` (o autor no cartão de abertura) e `credito` (a linha de crédito padrão).
4. Deixe `servidor` em `http://localhost:3900/generate`, a não ser que o Voice Studio rode em outro computador.

Os ajustes do OmniVoice que funcionaram para a voz do Marcelo são um bom começo:

| Língua | Amostra | Ajustes do OmniVoice |
|---|---|---|
| pt | `ref-rovai-pt-24k` (12,6 s) | instrução "male, middle-aged, low pitch", 16 passos |
| en | `ref-rovai-en-24k` (19,5 s) | sem instrução, 32 passos |
| es | `ref-rovai-es-24k-corto` (11,3 s) | sem instrução, 32 passos |

A instrução (`instruct`) é uma descrição curta da voz que estabiliza o clone; deixe vazia ou descreva a sua própria voz. Mais passos (`num_step`) é mais lento e em geral mais limpo.

## 8. Conferir tudo

```bash
~/.venvs/simulator-video/bin/python video/pipeline/scripts/checar.py
```

No Windows: `& $HOME\.venvs\simulator-video\Scripts\python.exe video\pipeline\scripts\checar.py`.

Cada item sai como `ok` ou `FALTA`, com uma dica: ffmpeg e ffprobe, o Chrome, as quatro bibliotecas Python, o Voice Studio respondendo na porta 3900 e cada amostra de voz, com a duração. Termina com `pronto`. No Mac do Marcelo, com o Voice Studio fechado:

```text
ok    ffmpeg/ffprobe
ok    Google Chrome
ok    python: playwright
ok    python: faster_whisper
ok    python: numpy
ok    python: PIL
FALTA Voice Studio (OmniVoice) em localhost:3900 → abra o Voice Studio e tente de novo
ok    amostra da voz (pt)
ok      duração da amostra (pt): 12.6s
```

Quando falta o Voice Studio, a solução é abri-lo, não trocar de motor de voz: os scripts falam a API dele.

![A interface do Voice Studio na verificação do sistema, no Mac do Marcelo: o OmniVoice roda na GPU (Metal), com 48 GB de memória disponíveis.](guia-img/02-voicestudio.jpg){width=42%}

## 9. Opcional: o agente de IA

Os scripts rodam sozinhos, pela linha de comando, mas alguém tem de escrever o `roteiro.json` e olhar os resultados. Nestes vídeos, foi o Claude Code, com a linha de produção instalada como skill: uma pasta em `~/.claude/skills/` cujo `SKILL.md` diz ao agente a ordem dos passos e as regras da voz.

```bash
mkdir -p ~/.claude/skills
cp -R video/pipeline ~/.claude/skills/simulator-video
```

No Windows: `Copy-Item -Recurse video\pipeline $HOME\.claude\skills\simulator-video`. O `SKILL.md` indica o Python do ambiente como `~/.venvs/mjrobot-video/bin/python`; troque pelo caminho do seu ambiente. Depois, no Claude Code, peça "um vídeo narrado deste simulador" e aponte o arquivo HTML; o agente sonda a página, mostra o roteiro para a sua aprovação e roda o resto.

Sem agente, você escreve o `roteiro.json` à mão (a seção 3 do próximo capítulo, com os dois roteiros do repositório como modelo) e roda os comandos você mesmo.

## Diferenças entre os sistemas, num só lugar

| Assunto | macOS | Windows | Linux |
|---|---|---|---|
| O Python do ambiente | `~/.venvs/simulator-video/bin/python` | `$HOME\.venvs\simulator-video\Scripts\python.exe` | como no macOS |
| Variáveis nos comandos | `PY=…` e depois `$PY` | `$PY = "…"` e depois `& $PY` | como no macOS |
| Separador de pastas | `/` | `\` (o Python aceita `/` também) | `/` |
| Saída em UTF-8 | padrão | `$env:PYTHONUTF8 = "1"` | padrão |
| ffmpeg | Homebrew | winget | o pacote da distribuição |
| Acelerador do motor de voz | Metal | CUDA (NVIDIA) ou CPU | CUDA (NVIDIA) ou CPU |
| Fontes dos cartões | Cambria se o Microsoft Office estiver instalado; senão, Georgia | Cambria e Arial vêm com o Windows | uma serifada e uma sem serifa parecidas substituem; os cartões ficam um pouco diferentes |
| Rodar em segundo plano | `&` no fim | `Start-Job { … }`, ou uma segunda janela | como no macOS |

# Passo a passo

Cada vídeo tem a sua pasta de projeto, por exemplo `video/motor-fault-bench/`. Todos os scripts recebem essa pasta. Nos comandos abaixo, rodados da pasta do repositório:

```bash
PY=~/.venvs/simulator-video/bin/python
P=video/pipeline/scripts
```

No PowerShell: `$PY = "$HOME\.venvs\simulator-video\Scripts\python.exe"`, `$P = "video\pipeline\scripts"`, e cada comando começa com `& $PY`.

## 1. Conferir o computador

```bash
$PY $P/checar.py
```

A mesma conferência do fim da instalação. O Voice Studio tem de estar aberto.

## 2. Sondar o simulador

```bash
$PY $P/sondar.py demo/index.html video/motor-fault-bench
```

Abre a página no Chrome sem janela, numa tela de 1600×900, e anota:

- a língua da página (o atributo `lang`) e o título;
- todos os controles: botões, links, controles deslizantes, menus, canvas, com o seletor CSS de cada um, o rótulo, a faixa de valores e a posição na tela;
- a altura da página;
- duas capturas: a tela inicial (`sonda.png`) e a página inteira (`sonda-inteira.png`).

No Motor Fault Bench, a sonda achou 29 controles numa página de 5394 px de altura, entre eles `#rpm` (200 a 3000), `#torque` (0 a 40), `#resample`, `#play` e os canvas dos gráficos.

![O que a sonda vê: a tela inicial do Motor Fault Bench em 1600×900 (`work/sonda.png`). É a mesma tela em que o vídeo vai ser gravado.](guia-img/01-sonda.png){width=100%}

Além de ler a sonda, o agente lê o código do simulador para entender o que cada controle muda. Quando o simulador sorteia valores, ele roda os exemplos antes, no navegador, para saber exatamente o que vai aparecer na tela. Foi assim que os números do vídeo (70% de confiança para "Healthy", 81% para o rolamento a 2500 rpm, 23% de desequilíbrio de corrente, 137 de 139 janelas certas no perfil) foram medidos antes de entrar na fala.

## 3. Escrever o roteiro

O roteiro é um arquivo `roteiro.json` na pasta do projeto. A forma geral:

```json
{
 "pagina": "../../demo/index.html",
 "lingua": "pt",
 "saida": "motor-fault-bench-pt",
 "titulo": "Motor Fault Bench",
 "subtitulo": "A base de dados MCC5-THU\ne como usar o simulador.",
 "modelo": "Claude Opus 5.5",
 "credito": ["Simulador gerado pelo ... sob a direção de Marcelo Rovai."],
 "tela": [1600, 900],
 "abertura": {"texto": "...", "fala": "..."},
 "cenas": [
  {"texto": "o que vai para a legenda",
   "fala": "o que a voz diz, com a grafia que ela pronuncia bem",
   "acoes": [
    {"em": "velocidade", "faz": "deslizar", "alvo": "#rpm", "valor": 2500, "dur": 1.2},
    {"em": "confiança", "faz": "destacar", "alvo": "#chips", "dur": 2.0}
   ]}
 ]
}
```

**Texto e fala.** O `texto` vai para as legendas; a `fala` é o que a voz sintetiza. Elas diferem quando a pronúncia pede: "2,2 kW" no texto vira "dois vírgula dois quilowatts" na fala; "BPFO" vira "bê pê éfe ó"; "ESP32-S3" vira "ê ésse pê trinta e dois ésse três".

**Cenas.** De 4 a 8 cenas (este vídeo teve 9), de 1 a 3 frases cada, para um vídeo de 1,5 a 3 minutos. A fala explica o que o aluno vê acontecer, em frases curtas, com tom de professor.

**Ações.** Cada coisa dita tem uma ação na tela, presa a uma palavra da fala (a "âncora"). O campo `em` aceita:

| Valor | Quando a ação começa |
|---|---|
| `1.5` | 1,5 s depois do início da fala da cena |
| `"pico"` | quando a palavra é dita (0,2 s antes, para a ação acompanhar a voz) |
| duas formas separadas por barra vertical | qualquer uma delas: `mil` ou `1500` (o reconhecedor escreve números como dígitos) |
| `"correntes#2"` | a segunda vez que a palavra aparece na cena |
| `"fim"` | quando a fala da cena termina |

As ações disponíveis:

| Ação | O que faz na tela |
|---|---|
| `mover` / `apontar` | leva o cursor até o alvo |
| `clicar` | move e clica, com um anel vermelho no ponto do clique |
| `deslizar` | arrasta um controle deslizante até um valor exato |
| `escolher` | escolhe uma opção num `<select>` nativo |
| `digitar` | clica num campo e digita letra por letra |
| `marcar` | marca ou desmarca uma caixa |
| `tecla` | aperta uma tecla, com opção de segurar |
| `rolar` | rola a página com suavidade até um elemento ou altura |
| `arrastar` | arrasta de um ponto a outro com o botão apertado |
| `destacar` | desenha uma moldura vermelha em volta de um elemento por alguns segundos |
| `esperar` | só espera |
| `js` | roda JavaScript na página (último recurso) |

O alvo pode ser um seletor CSS (`"#rpm"`), um ponto dentro de um elemento (`{"sel": "#cEnv", "fx": 0.37, "fy": 0.3}`, útil em gráficos de canvas) ou coordenadas de tela.

**Crédito.** O campo `modelo` leva o nome do modelo que gerou o vídeo. O texto padrão diz "Simulador e vídeo gerados pelo {modelo}"; quando o simulador foi feito por outro modelo, o crédito é escrito à mão. No Motor Fault Bench: simulador gerado pelo Claude Fable 5.1 e recalibrado pelo Claude Opus 5.5; vídeo gerado pelo Claude Opus 5.5; tudo sob a direção de Marcelo Rovai.

## 4. Aprovar o roteiro

Antes de gastar tempo de síntese, o texto das cenas é lido por uma pessoa: nestes vídeos, o Marcelo. Com pressa, narra-se só a primeira cena (`--cenas 1`), para ouvir a voz antes do resto.

## 5. Narrar

```bash
$PY $P/narrar.py video/motor-fault-bench
```

É o passo mais demorado e o mais cuidadoso. Para cada cena:

1. **Divide a fala em frases** (no ponto final, interrogação ou reticências).
2. **Sintetiza cada frase três vezes** ("tomadas"). Cada pedido vai ao Voice Studio (`POST http://localhost:3900/generate`) com o texto, a língua, o áudio de referência, a transcrição da referência e os ajustes da língua. O OmniVoice clona a voz a partir da referência a cada pedido.
3. **Corta os silêncios** do começo e do fim de cada tomada (ffmpeg, limiar de −55 dB).
4. **Transcreve cada tomada** com o faster-whisper (modelo `small`, int8, na CPU), pedindo o horário de cada palavra.
5. **Dá uma nota a cada tomada**:
   - fidelidade: quanto o que o whisper ouviu bate com o texto (números por extenso e em dígitos contam como iguais), vezes 15;
   - menos uma penalidade por pausa maior que 0,55 s no meio da frase;
   - menos uma penalidade por palavra esticada (tempo demais por letra);
   - menos uma penalidade por ritmo fora do normal (cerca de 15 caracteres por segundo).
6. **Fica com a melhor tomada** de cada frase e junta as frases da cena com pausas de 0,32 s (0,5 s depois de pergunta), formando `narracao/cN.wav`.

Um exemplo real, da versão em português (cena 2, terceira frase). As três tomadas da mesma frase, com a nota e o que o whisper ouviu:

```text
tomada 0: nota 13.01 | O eixo passa por um sensor de velocidade e um sensor de torque,
                       depois por uma caixa de engrenagens, e um freio de pó magnético aplica carga.
tomada 1: nota 13.32 | O eixo passa por um sensor de velocidade e um sensor de torque,
                       depois por uma caixa de engrenagens e um freio de pó magnético aplica carga.
tomada 2: nota 12.70 | O eixo passa por um sensor de velocidade, um sensor de torque, então um
                       sensor em granagem, depois por uma caixa de engrenagens, e um freio de qual
                       o magnético aplica a carga.
```

A tomada 2 inventou palavras ("sensor em granagem", "freio de qual o magnético") e perdeu; a tomada 1 ficou.

No fim, transcreve cada cena inteira de novo e grava:

- `narracao/palavras.json`: cada palavra de cada cena com o seu horário, em segundos desde o início da cena. É o relógio da gravação.
- `narracao/conferencia.txt`: o texto pedido ao lado do que o whisper ouviu, com uma nota de semelhança. Cenas abaixo de 0,85 saem marcadas com `<-- conferir`.

Um trecho de `conferencia.txt` do vídeo em inglês. A nota 0,95 mostra que os números por extenso da fala e os dígitos que o whisper escreve contam como iguais:

```text
c3 (0.95)
  texto:  Let's diagnose. With a healthy motor at fifteen hundred R P M and a twenty
          newton-meter brake, the simulator synthesizes one window of one point two eight
          seconds. The network predicts Healthy, with seventy percent confidence.
  ouvido: Let's diagnose. With a healthy motor at 1500 rpm and a 20 Nm brake, the simulator
          synthesizes one window of 1 .28 seconds. The network predicts healthy with 70 %
          confidence.
```

Cenas cujo texto não mudou são puladas numa segunda rodada, então corrigir uma cena só ressintetiza aquela cena.

**Tempo.** Cada tomada leva de 10 a 30 s num Mac com chip da série M. A narração em inglês do Motor Fault Bench (10 trechos, 30 frases, 90 tomadas) levou cerca de 10 minutos. Numa CPU sem GPU, conte com várias vezes isso.

**Conferência.** Quando o whisper ouve algo estranho, primeiro se transcreve o trecho isolado: no vídeo em inglês, a cena inteira saiu "BPEF-O", mas o trecho de 2 s, transcrito sozinho, saiu "BPFO". O áudio estava certo; o erro era do reconhecimento na frase longa.

## 6. Conferir as ações

```bash
$PY $P/gravar.py video/motor-fault-bench --checar
```

Não grava nada. Abre a página e confere:

- se todo seletor do roteiro existe;
- se toda âncora aparece em `palavras.json` (aceita palavra parecida com aviso: "brake" casou com "break", que soa igual);
- se alguma ação cai depois do fim da fala da cena;
- se ações demais se empurram umas às outras ("atraso de 0,76 s na cena 3").

No vídeo em inglês, ele apontou duas âncoras que não existiam na transcrição: "kilowatt" (o whisper escreveu "kW") e "fifteen" (escreveu "1500"). Troca-se a âncora pela forma que o whisper usou e roda-se de novo até sair "0 falha(s)".

## 7. Gravar a tela

```bash
$PY $P/gravar.py video/motor-fault-bench
```

1. Abre a página no Chrome instalado, sem janela, numa tela de 1600×900 com escala 1,2, de modo que cada quadro sai com 1920×1080 pixels.
2. Injeta na página um cursor desenhado (a seta preta), o anel vermelho dos cliques e a função que desenha as molduras de destaque. O cursor de verdade do Playwright é invisível; o desenhado acompanha cada movimento do mouse.
3. Opcionalmente fixa a semente do `Math.random`, para um simulador que sorteia valores mostrar sempre o mesmo resultado.
4. Liga o *screencast* do Chrome (o protocolo DevTools), que entrega cada quadro desenhado com o seu horário exato.
5. Calcula a linha do tempo: 1,0 s de silêncio antes da primeira cena, cada cena com a duração do seu `cN.wav`, 0,8 s entre cenas, 1,5 s no fim.
6. Para cada ação, calcula o instante: início da cena + horário da palavra-âncora em `palavras.json` − 0,2 s. Espera esse instante e executa a ação, com movimentos suaves (o cursor anda a 60 passos por segundo).
7. Ao fim, salva os quadros em `work/frames/` e os horários em `work/frames.json`.

A gravação acontece em tempo real: um vídeo de 3 minutos leva 3 minutos para gravar. Durante a gravação não há som; a voz entra na montagem, alinhada pelo mesmo relógio.

![Cena 2: a voz diz "a powder brake sets the load" e o cursor desenhado para sobre o freio. Passar o cursor sobre uma peça faz o próprio simulador mostrar a legenda dela, embaixo do desenho.](guia-img/03-hover.jpg){width=100%}

![Cena 3: a ação `destacar` desenha a moldura vermelha em volta da previsão no instante em que a voz diz "predicts".](guia-img/04-destaque.jpg){width=100%}

![Cena 4: a ação `apontar` com `{"sel": "#cEnv", "fx": 0.37, "fy": 0.3}` leva o cursor ao pico do espectro de envelope; o simulador mostra 89,1 Hz, a frequência BPFO a 1491 rpm.](guia-img/05-cursor-pico.jpg){width=100%}

## 8. Montar

```bash
$PY $P/montar.py video/motor-fault-bench
```

1. **Vídeo da gravação.** Os quadros do screencast chegam em intervalos irregulares. A montagem dá a cada quadro a duração até o quadro seguinte (lista de concatenação do ffmpeg) e gera um vídeo uniforme a 30 quadros por segundo, H.264, qualidade CRF 18.
2. **Cartões.** A abertura (rótulo, título, subtítulo, nome do autor) e o cartão final (crédito, voz, link) são páginas HTML de 1920×1080 que o próprio Playwright fotografa. A abertura dura o bastante para a fala `c0` (no mínimo 4,5 s), com entrada e saída suaves; o cartão final dura 5 s.
3. **Áudio.** Cada `cN.wav` é colocado no seu instante (a abertura em 0,9 s; as cenas depois da abertura, nos inícios calculados na gravação), tudo misturado e normalizado para −16 LUFS, o padrão de volume de plataformas de vídeo. Sai em AAC, 192 kbit/s, 48 kHz.
4. **Juntar.** Abertura + gravação + cartão final, com o áudio por cima, num MP4 preparado para começar a tocar antes de terminar de baixar (`+faststart`).
5. **Legendas.** Os `texto` das cenas, quebrados em linhas e com os horários das falas, em `.srt` e `.vtt`.
6. **Folha de contato.** Uma imagem com um quadro a cada poucos segundos (`work/folha.jpg`), para conferir o vídeo inteiro de uma olhada.

![](guia-img/06-abertura.png){width=49%} ![](guia-img/07-cartao.png){width=49%}

::: legenda
À esquerda, o cartão de abertura (`work/abertura.png`); à direita, o cartão final (`work/cartao.png`), com o crédito aos modelos e a nota sobre a voz. Os dois são páginas HTML fotografadas pelo Playwright.
:::

![A linha do tempo calculada a partir das durações reais da narração em inglês.](guia-img/09-linha-do-tempo.svg){width=100%}

## 9. Verificar

O vídeo não é entregue sem ser olhado:

- a folha de contato, para ver a sequência;

![A folha de contato da primeira gravação em inglês. Ela já mostrava o problema: nos quadros da cena 3, a moldura vermelha destaca "Bearing inner race (H)" em vez de "Healthy".](guia-img/08-folha.jpg){width=100%}

- dois ou três quadros extraídos nos instantes das ações importantes, para ver se o cursor está no lugar certo e se a tela mostra o que a voz diz;

```bash
ffmpeg -ss 74 -i motor-fault-bench.mp4 -frames:v 1 q.png
```

- a duração, com `ffprobe`.

Foi essa verificação que pegou os dois erros da primeira gravação do Motor Fault Bench, descritos adiante. A gravação foi refeita duas vezes, sem ressintetizar a voz.

## 10. Entregar

O resultado fica na pasta do projeto: `motor-fault-bench.mp4` (3 min 23 s, 28 MB), `motor-fault-bench.srt` e `motor-fault-bench.vtt`.

# Estrutura da pasta de um vídeo

```text
video/motor-fault-bench/
  roteiro.json              o roteiro (escrito à mão)
  narrar.log, gravar.log, montar.log
  narracao/
    c0.wav ... c9.wav       abertura e cenas, já escolhidas e montadas
    palavras.json           horário de cada palavra (o relógio da gravação)
    conferencia.txt         texto pedido x texto ouvido
    estado.json             o que já foi narrado (para pular cenas sem mudança)
  work/
    sonda.json, sonda.png, sonda-inteira.png
    tomadas/cN/             todas as tomadas de cada frase (fK_tT.wav)
    frames/, frames.json    os quadros da gravação e seus horários
    rec.mp4, abertura.mp4, cartao.mp4, audio.m4a
    folha.jpg               folha de contato
  motor-fault-bench.mp4, .srt, .vtt
```

# Regras da voz por língua

**Português.** A voz lê "IA" como "i-a": escreve-se "iá" na fala. Siglas e fórmulas vão como se dizem ("eme cê cê cinco tê agá u", "bê pê éfe ó"). Números por extenso, com vírgula decimal falada ("dois vírgula dois"). Letras sozinhas são ambíguas: "o parâmetro á", "bê".

**Inglês.** Aprovada sem erros em 4 de dezembro de 2026. O clone às vezes troca "th" por "s": confere-se em `conferencia.txt`. Siglas soletradas com espaços ("M C C five T H U", "E S P thirty-two S three"); "rpm" como "R P M".

**Espanhol.** Aprovada numa amostra curta. Nomes estrangeiros e palavras longas podem sair trocados no começo da frase: começa-se a frase com artigo e escrevem-se nomes como se dizem.

Em qualquer língua, nomes de botões em outra língua soam mal: no vídeo em português, a tela mostra "New sample" e "Run profile", a legenda mantém esses nomes, e a voz diz "o botão de nova amostra" e "o botão de rodar o perfil".

# O que este vídeo ensinou

**Menus feitos em HTML, não `<select>`.** O Motor Fault Bench usa listas próprias (um botão que abre uma lista). Ao abrir, a lista rola até o item já escolhido. Na primeira gravação, o clique em "Healthy" caiu fora da parte visível da lista e não pegou: a cena dizia "Healthy" e a tela mostrava outro defeito. A correção foi uma ação `js` que rola o item até a vista antes do clique.

![](guia-img/10-erro-healthy.jpg){width=49%} ![](guia-img/11-certo-healthy.jpg){width=49%}

::: legenda
À esquerda, a primeira gravação: a voz diz "The network predicts Healthy", mas a tela mostra "Bearing inner race (H)", porque a escolha de "Healthy" não pegou. À direita, depois da correção: "Healthy", com 70,3% de confiança, como a voz diz.
:::

**Lista que abre abaixo da tela.** A lista de perfis abria além da borda de baixo da tela, e o clique errava de novo. Ali a opção passou a ser escolhida pelo próprio script da página (`element.click()`), com o cursor parado sobre o botão da lista.

**Âncora repetida.** A palavra "run" aparecia duas vezes na fala da cena 7 ("draws a different run", "Run profile plays"). A âncora casou com a primeira, e os passos dispararam fora de ordem. Âncoras devem ser palavras que aparecem uma só vez na cena, ou levar `#2`.

**Resultados medidos, não supostos.** O simulador gera os sinais com sementes fixas, então o mesmo caminho de cliques dá o mesmo resultado. Antes de escrever a fala, cada exemplo foi rodado no navegador, na mesma ordem do vídeo. Isso revelou que clicar em "New sample" antes do perfil derrubava o acerto de 137 para cerca de 54 em 139 janelas; o botão passou a ser só apontado, não clicado.

**A narração não precisa ser refeita para corrigir a tela.** Como a voz e a gravação são passos separados, erros de clique custam só uma nova gravação (3 minutos), não uma nova narração (10 minutos).

# Comandos em sequência

macOS e Linux:

```bash
PY=~/.venvs/simulator-video/bin/python
P=video/pipeline/scripts
V=video/meu-simulador

# Voice Studio aberto (porta 3900)
$PY $P/checar.py
$PY $P/sondar.py caminho/do/simulador.html $V
# escrever $V/roteiro.json e aprovar o texto
$PY $P/narrar.py $V
cat $V/narracao/conferencia.txt
$PY $P/gravar.py $V --checar
$PY $P/gravar.py $V
$PY $P/montar.py $V
```

Windows (PowerShell):

```powershell
$env:PYTHONUTF8 = "1"
$PY = "$HOME\.venvs\simulator-video\Scripts\python.exe"
$P = "video\pipeline\scripts"
$V = "video\meu-simulador"

& $PY $P\checar.py
& $PY $P\sondar.py caminho\do\simulador.html $V
# escrever $V\roteiro.json e aprovar o texto
& $PY $P\narrar.py $V
Get-Content $V\narracao\conferencia.txt
& $PY $P\gravar.py $V --checar
& $PY $P\gravar.py $V
& $PY $P\montar.py $V
```

O `sondar.py` cria a pasta do projeto. O campo `pagina` do `roteiro.json` é o caminho do simulador relativo à pasta do projeto, ou uma URL.

Na prática, nestes dois vídeos, quem rodou esses comandos foi o agente de IA (Claude Code), que também escreveu o roteiro, leu a conferência, corrigiu âncoras e conferiu os quadros. O papel do Marcelo foi aprovar o roteiro e o vídeo final.
