# ocr-documento-estruturado

Extrair campo de documento digitalizado — comprovante, boleto, nota — é um dos pedidos
mais constantes em vaga de RPA. E o erro que quase todo mundo comete é o mesmo: confiar
no texto que o OCR devolveu. O OCR não devolve o que está no papel; devolve o palpite
dele sobre o que está no papel. Numa via fotografada torta, com mancha de café e
contraste ruim, esse palpite troca `8` por `B`, `0` por `O`, `1` por `l` e `rn` por `m`
— e devolve tudo isso com a mesma cara de certeza.

O prejuízo não aparece na hora. Um CPF com um dígito trocado entra no sistema, o
cadastro duplica e alguém descobre três meses depois. Um código de barras com um `O` no
meio vira um pagamento que o banco rejeita na fila. E como o robô "leu" o campo, ele
marca a execução como sucesso.

Este projeto não tenta melhorar o OCR. Ele constrói **a camada em volta do OCR**: acha o
campo por âncora textual em vez de coordenada fixa, e depois usa a estrutura do próprio
campo como prova. CPF e CNPJ têm dígito verificador. Código de barras de boleto tem DV
módulo 11. Data tem calendário. Essas provas permitem testar hipóteses de confusão de
caractere: se **exatamente uma** hipótese fecha o DV, a correção está provada e é
registrada; se **mais de uma** fecha, é ambiguidade e vai para revisão humana; se o campo
**não tem prova** (valor, nome, endereço), ele nunca é corrigido — só encaminhado.

## Como funciona

1. **Documentos sintéticos** (`ocrdoc/sintetico.py`, `imagem.py`, `fonte.py`) — 12 PNGs de
   comprovantes e boletos fictícios desenhados por código com `zlib` + `struct` e uma
   fonte bitmap 5x7 própria: sem Pillow, sem fonte instalada no sistema. Cada via leva
   ruído, mancha, contraste e algumas saem "fotografadas tortas".
2. **Motor de OCR atrás de uma interface** (`ocrdoc/motor.py`) — se `pytesseract` e o
   binário do Tesseract existirem, o OCR é real. Se não existirem, entra um motor
   simulado determinístico que injeta os erros clássicos e marca como ilegível (`?`) o que
   caiu embaixo de mancha. **O demo diz qual dos dois rodou.**
3. **Extração por âncora** (`ocrdoc/ancora.py`) — agrupa palavras em linhas com tolerância
   que cresce com a distância horizontal (folha torta desce alguns pixels a cada centena
   de pixels), acha o rótulo `VALOR:` mesmo lido como `VAL0R:`, e lê o que vem à direita
   ou na linha de baixo, parando no próximo rótulo conhecido.
4. **Validação estrutural** (`ocrdoc/validacao.py`) — DV de CPF, DV de CNPJ, DV módulo 11
   do código de barras, calendário, forma do CEP. Cada tipo declara se é *verificável*.
5. **Correção por hipótese** (`ocrdoc/correcao.py`) — o coração. O alfabeto esperado do
   campo segura a explosão combinatória; as hipóteses são geradas e testadas contra a
   prova; uma única válida corrige, mais de uma vira ambiguidade.
6. **Pipeline e fila** (`ocrdoc/pipeline.py`) — confiança por campo, fila de revisão com
   recorte PNG do trecho para o humano ver o que o OCR viu, e log com o antes, o depois e
   o porquê de cada correção.

## Como rodar

```bash
python demo.py                              # lote de 12 documentos, ponta a ponta
python -m unittest discover -s tests -v     # 54 testes
```

Nada além da biblioteca padrão do Python 3.11+. `pytesseract` e `Pillow` são opcionais: se
estiverem lá o OCR vira real, e nenhum teste depende deles.

## Decisões de projeto

- **Âncora textual, não coordenada.** Recorte `(x=420, y=310)` funciona até a primeira
  folha alimentada torta. O demo mostra os dois lado a lado no mesmo documento: a
  coordenada fixa lê `RONDA` onde deveria estar o CNPJ; a âncora lê o CNPJ.
- **Alfabeto por tipo de campo.** Sem ele, um código de barras de 44 dígitos com dois
  caracteres ilegíveis geraria milhões de hipóteses. Com ele, dígito lido num campo
  numérico é tido como certo e só o caractere fora do alfabeto vira hipótese.
- **Ambiguidade é resultado, não falha.** Duas hipóteses que fecham o DV do CPF são duas
  respostas igualmente defensáveis. Escolher uma delas é chute com cara de automação.
- **Campo sem prova nunca é corrigido.** `3.S64,52` provavelmente é `3.564,52`, mas
  ninguém prova isso — e "provavelmente" não é critério para mexer em dinheiro.
- **Zero correção silenciosa.** Toda troca de caractere vira linha de log com o valor
  lido, o valor final e a prova que autorizou. Há teste que falha se alguma escapar.

## Limitações

- Os documentos são sintéticos e a fonte bitmap é regular demais para representar um
  scanner de verdade; o motor simulado erra de forma controlada, não caótica.
- O gerador de hipóteses cobre as confusões clássicas de caractere e o dígrafo `rn`/`m`.
  Não cobre palavra inteira perdida, coluna trocada ou tabela mal segmentada.
- A prova estrutural depende de o campo ter estrutura. Nome, endereço e valor continuam
  sendo trabalho de humano — por escolha, não por falta de implementação.

## Por que isso importa numa vaga de RPA

Quem entrega captura de documento entrega, no primeiro mês, um robô que lê 95% dos campos
certo. O problema é o que acontece com os outros 5%: eles entram no sistema com a mesma
confiança dos 95%. A pergunta que separa candidato de candidato numa entrevista de RPA não
é "qual OCR você usa", é "como você sabe que o campo que o OCR devolveu está certo". A
resposta defensável é validação estrutural, ambiguidade explícita e fila de revisão — e é
exatamente isso que este repo implementa.

---

MIT. Autor: Matheus Raul. Todos os dados e documentos são fictícios, gerados por script
com semente fixa.
