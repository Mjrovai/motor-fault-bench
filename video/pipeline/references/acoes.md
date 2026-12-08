# roteiro.json: formato e ações

```jsonc
{
  "pagina": "../funcoes-trigonometricas.html",   // caminho (relativo à pasta do projeto) ou URL
  "lingua": "pt",                                 // pt | en | es (escolhe a voz em voices.json)
  "saida": "funcoes-trigonometricas",             // nome do .mp4/.srt/.vtt
  "rotulo": "Da cópia à curiosidade · IA para professores",   // opcional, em cima do título
  "titulo": "Funções Trigonométricas",
  "subtitulo": "O que cada parâmetro\nfaz com o gráfico.",   // opcional
  "modelo": "Claude Opus 5.5",                    // quem gerou o vídeo (o agente que está rodando)
  "credito": ["Simulador e vídeo gerados pelo Claude Opus 5.5 sob a direção de Marcelo Rovai."], // opcional
  "link": "mjrovai.github.io/...",                // opcional, no cartão final
  "tela": [1600, 900],                            // viewport CSS; o vídeo sai em 1920×1080
  "semente": 42,                                  // opcional: Math.random com semente fixa
  "espera_inicial": 1.0,                          // segundos depois de abrir (3D: 3 a 5)
  "preparar": [ { "faz": "clicar", "alvo": "#aceitar" } ],   // opcional, antes de gravar
  "abertura": { "texto": "Funções Trigonométricas. O que cada parâmetro faz com o gráfico." },
  "cenas": [
    {
      "texto": "O parâmetro a soma um valor à função inteira. Com a igual a dois, a curva sobe.",
      "fala": "…mesmo texto com grafia para a voz (opcional)…",
      "acoes": [
        { "em": 0.3,       "faz": "mover",    "alvo": "#a" },
        { "em": "igual",   "faz": "deslizar", "alvo": "#a", "valor": 2, "dur": 1.0 },
        { "em": "sobe",    "faz": "destacar", "alvo": "#img", "dur": 2.5, "delta": 0.2 }
      ]
    }
  ]
}
```

- `texto` vai para as legendas; `fala` (se houver) é o que a voz diz. As âncoras (`em`)
  são procuradas no que o whisper ouviu da **fala**, então escolha palavras comuns da fala.

## Quando (`em`)

| valor | quando |
|---|---|
| `1.5` | 1,5 s depois do início da fala da cena |
| `"sobe"` | quando a palavra é dita (padrão `delta` −0,2 s, para a ação começar um pouco antes) |
| `"sobe\|subir"` | qualquer uma das formas (o whisper pode ouvir números como dígitos: `"dois\|2"`) |
| `"igual#2"` | a 2ª vez que a palavra aparece na cena |
| `"fim"` | quando a fala da cena termina |

`delta` (s) desloca o instante. As ações da cena são ordenadas pelo instante; uma ação
longa empurra a próxima, e o gravar.py avisa ("atraso de …").

## Alvo (`alvo`)

- `"#id"` ou qualquer seletor CSS: centro do elemento (use os seletores da sonda).
- `{"sel": "#cv", "fx": 0.3, "fy": 0.7}`: ponto dentro da caixa (fx da esquerda, fy **de cima**).
  Serve para canvas, gráficos e mapas.
- `[x, y]`: coordenadas na tela (CSS px do viewport).

Antes de agir, a página rola sozinha se o alvo estiver fora da tela.

## Ações (`faz`)

| ação | campos | o que faz |
|---|---|---|
| `mover` / `apontar` | alvo, dur | leva o cursor até o alvo (aponta para o que a fala descreve) |
| `clicar` | alvo, dur | move e clica (com o anel de clique) |
| `deslizar` | alvo (input range), valor, dur | arrasta o controle até o valor exato |
| `escolher` | alvo (select), valor | escolhe uma opção (o menu nativo não aparece na gravação) |
| `digitar` | alvo, texto, ms, limpar | clica e digita letra por letra |
| `marcar` | alvo (checkbox), valor true/false | marca ou desmarca |
| `tecla` | tecla, segurar | aperta uma tecla (`"ArrowUp"`, `"Space"`); `segurar` em segundos |
| `rolar` | alvo (seletor ou y em px), margem, dur | rola a página com suavidade |
| `arrastar` | alvo, ate, dur | arrasta de um ponto a outro (mouse apertado) |
| `destacar` | alvo, dur | moldura vermelha em volta do elemento por `dur` s (leituras, resultados) |
| `esperar` | dur | só espera |
| `js` | codigo | roda JavaScript na página (último recurso: cliques em 3D, estados) |

## Dicas que vieram dos vídeos da palestra

- **Uma ação visível para cada coisa que a fala diz.** Se a fala diz "a amplitude dobra",
  o cursor aponta (ou destaca) a leitura da amplitude logo depois de mexer no controle.
- **Volte ao estado neutro no começo da cena seguinte** (ex.: `deslizar` de volta para 0)
  antes de mostrar o próximo parâmetro.
- **Cena 3D com câmera em movimento:** o clique do Playwright falha ("element is not
  stable"); use `mover` até o ponto e depois `js` com `element.click()`.
- **Números sorteados:** use `semente` para o vídeo mostrar o mesmo que a fala descreve.
- **Rótulos que mudam com o estado** (ex.: botão Pausar/Continuar): prefira o `#id`.
