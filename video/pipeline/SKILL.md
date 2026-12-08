---
name: simulator-video
description: >
  Turn an interactive HTML simulator into a narrated explainer video in Marcelo Rovai's
  cloned voice (OmniVoice, local), in the simulator's own language (pt, en, es). The agent
  probes the simulator, writes a script with timed actions, narrates it, records the screen
  in real time (cursor, clicks, sliders synced to the spoken words), and assembles an MP4
  with title and credit cards plus subtitles. Use when asked to "make a video of this
  simulator", "gravar um vídeo do simulador", "vídeo narrado com minha voz explicando o
  simulador", "vídeo explicativo do simulador", or "hacer un video del simulador".
version: 1.0.0
platforms: [macos]
metadata:
  hermes:
    category: media
    tags: [video, narration, voice-clone, simulator, playwright, omnivoice, education]
---

# Simulator video (vídeo narrado de um simulador)

Gera um vídeo como os dos simuladores da palestra "Da cópia à curiosidade": cartão de
abertura, o simulador sendo usado na tela enquanto a voz do Marcelo explica cada controle,
cartão final com crédito, e legendas `.srt`/`.vtt`.

Pasta da skill: o diretório deste arquivo (chame de `$SKILL`). Python com tudo instalado:

```bash
PY=~/.venvs/mjrobot-video/bin/python
```

## Fluxo

Crie uma pasta de projeto para o vídeo (ex.: `video/<nome-do-simulador>/`) e rode os passos
nela. Cada passo é um script em `$SKILL/scripts/`; todos recebem a pasta do projeto.

1. **Pré-requisitos**: `$PY $SKILL/scripts/checar.py` (ffmpeg, Chrome, módulos, Voice Studio
   em `localhost:3900`, amostras de voz). Se o Voice Studio estiver fora do ar, peça ao
   Marcelo para abri-lo; não tente outra voz.
2. **Sondar o simulador**: `$PY $SKILL/scripts/sondar.py <simulador.html|URL> <pasta>`.
   Leia a saída, `work/sonda.json` e **olhe** `work/sonda.png` e `work/sonda-inteira.png`.
   Leia também o código do simulador para entender o que cada controle faz e o que muda
   na tela. A língua do vídeo é a do simulador (`lang` da página e o texto visível).
3. **Escrever `<pasta>/roteiro.json`** (formato e ações em `references/acoes.md`, exemplo em
   `references/exemplo-roteiro.json`):
   - 4 a 8 cenas, de 1 a 3 frases cada; vídeo de 1,5 a 3 min no total.
   - A fala explica o que o aluno vê acontecer, em tom de professor, frases curtas.
   - Cada coisa dita tem uma ação na tela, ancorada na palavra em que é dita.
   - `modelo` = o nome do modelo que está rodando esta skill (ex.: "Claude Opus 5.5",
     "DeepSeek V4", "Hermes 4"). O crédito sai como gerado pelo modelo sob a direção de
     Marcelo Rovai. O texto padrão diz "Simulador e vídeo gerados…": se este modelo não fez
     o simulador, escreva `credito` à mão só com o vídeo (ex.: "Video generado por … bajo la
     dirección de Marcelo Rovai."). Não credite um autor desconhecido pelo simulador.
4. **Aprovação**: mostre o roteiro (só os textos das cenas) ao Marcelo antes de narrar.
   Se ele pedir pressa, narre só a primeira cena (`--cenas 1`) e mande o `c1.wav` para ele
   ouvir antes do resto.
5. **Narrar**: `$PY $SKILL/scripts/narrar.py <pasta>` (3 tomadas por frase; o whisper escolhe
   a melhor). Demora: ~10 a 30 s por frase em cada tomada. Rode em segundo plano.
   Depois leia `narracao/conferencia.txt`: cenas marcadas `<-- conferir` têm palavra
   trocada (números por extenso e em dígitos já contam como iguais). Corrija a grafia em `fala` e rode de novo com `--cenas N`.
6. **Conferir as ações**: `$PY $SKILL/scripts/gravar.py <pasta> --checar`. Ele aponta
   seletores que não existem, âncoras que o whisper não ouviu (troque pela palavra que
   aparece em `palavras.json`; palavra parecida é aceita com aviso, e "dois" casa com "2"), ações depois do fim da fala e atrasos. Corrija até sair limpo.
7. **Gravar**: `$PY $SKILL/scripts/gravar.py <pasta>` (tempo real: dura o mesmo que o vídeo).
8. **Montar**: `$PY $SKILL/scripts/montar.py <pasta>` → `<saida>.mp4`, `.srt`, `.vtt`.
9. **Verificar antes de entregar**: olhe `work/folha.jpg` (a folha de contato) e extraia
   2 ou 3 quadros em instantes de ações importantes
   (`ffmpeg -ss T -i video.mp4 -frames:v 1 q.png`) para ver se o cursor está no lugar
   certo e a tela mostra o que a fala diz. Confira a duração com `ffprobe`.
10. **Entregar**: caminho do `.mp4`, duração e tamanho. No Hermes, envie com
    `MEDIA:<caminho>`; no Claude, com a ferramenta de envio de arquivos.

## Regras da voz (por língua)

- **pt**: a voz lê "IA" como "i-a"; escreva **"iá"** na `fala` (e "IA" no `texto`).
  Siglas, fórmulas e números: escreva como se diz ("seno de x", "dois pi", "x ao quadrado").
  Letras sozinhas ("o parâmetro a") ficam ambíguas: prefira "o parâmetro **á**" na fala.
- **en**: aprovada pelo Marcelo em 4/12/2026, sem erros (inclusive "the", "threshold", "those"). O clone
  às vezes troca "th" por "s"; confira em `conferencia.txt` e reescreva a frase se sair errado.
- **es**: aprovada pelo Marcelo (amostra curta de 11 s). Nomes estrangeiros e palavras
  longas podem sair trocados ("Osciloscopio" → "o sinoscopio" no começo da frase):
  comece a frase com artigo ("El osciloscopio…") e escreva nomes como se dizem
  ("Lisajús"). Letras: "equis", "i griega", "be".
- Nunca mude o texto de referência (`ref_text`) nem a amostra; estão em `voices.json`.

## Problemas conhecidos

- Voice Studio lento ou fora do ar: `checar.py` mostra. Não troque de motor de voz.
- O whisper pode ouvir errado o áudio limpo ao transcrever o `cN.wav` concatenado (junções
  de frase: "a gravidade age" → "agravi da diagem"). Antes de refazer a cena, transcreva
  um trecho isolado (`ffmpeg -ss T -i cN.wav`) e as tomadas em `work/tomadas/cN/`; se o
  áudio estiver certo, troque só a âncora por uma palavra que exista em `palavras.json`.
- O escolator de tomadas pode escolher uma tomada com pronúncia trocada (ex.: "Alcance"
  soando "Alcança") sem o conferir marcar (nota ≥ 0,85). Transcreva cada `fK_tT.wav` da
  cena; se uma tomada não escolhida estiver limpa, reconstrua o `cN.wav` com
  `ffmpeg -f concat` usando as `_c.wav` boas e rode `narrar.py --cenas 99` (cena
  inexistente) para regerar `palavras.json`/`conferencia.txt` sem ressintetizar.
- `apontar` em canvas: calcule o ponto pelo escalonamento do próprio simulador
  (`worldW=R·1,06`, `worldH=H·1,3`, `scale=min(fit)`, px a partir de `ox/oy`) para o
  cursor cair sobre a curva; com v pequeno o vértice fica a meia altura do canvas.
- Página 3D (WebGL) com câmera animada: veja as dicas em `references/acoes.md`.
- `select` nativo não aparece aberto na gravação; a ação `escolher` só mostra o resultado.
- Simulador que sorteia valores: use `semente` no roteiro.
- Página mais alta que a tela: as ações rolam sozinhas, mas uma ação `rolar` explícita no
  começo da cena deixa o movimento mais calmo.

## Arquivos

- `voices.json`: servidor de voz, amostras por língua e textos dos cartões.
- `scripts/`: `checar.py`, `sondar.py`, `narrar.py`, `gravar.py`, `montar.py`, `comum.py`.
- `references/acoes.md`: o formato do `roteiro.json` e todas as ações.
- `references/exemplo-roteiro.json`: um roteiro que funciona (teste de 4/12/2026 com o simulador
  de funções trigonométricas; `pagina` relativa a uma pasta `video/<nome>/` do projeto da palestra).
