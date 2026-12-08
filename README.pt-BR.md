# Open Run Coach

Autor / Author: **Thiago Rondon**.

**Seu treinador. Seus dados. Sua corrida.**

MVP local sob MIT com seis treinadores fictícios, 16 módulos YAML, skill interoperável,
CLI determinística e arquivos Garmin FIT. Sem conta, servidor, API de IA ou credenciais
Garmin obrigatórias. **Versão 0.2.0.** O autor relatou sucesso via Garmin Connect no Forerunner 255; a nova integração OAuth ainda não foi validada ao vivo.

[English](README.md) · [Guia Garmin USB/MTP](docs/garmin-fr255.md) ·
[Ciência e limitações](docs/science.md)

## Instalar e executar

Com Python 3.11 ou superior, na raiz do projeto:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[dev]'
python scripts/demo.py
```

Windows PowerShell: `py -m venv .venv` e `.venv\Scripts\Activate.ps1`, depois os mesmos
comandos pip/demo. A primeira instalação baixa dependências; o núcleo funciona offline. Os comandos explícitos de integração Garmin usam a rede.
A demonstração usa uma pasta privada temporária nova e dados **sintéticos**. Executa:
conhecer corredor → gerar FIT → validar ida e volta → importar atividade FIT sintética
→ registrar esforço alto → reduzir a próxima sessão → planejar uma semana → revisar.
Ela informa os arquivos e mantém a pasta para inspeção. Nunca substitui um perfil real.
Pode escolher uma pasta nova e vazia fora do repo com `python scripts/demo.py --home
/caminho/privado/novo`. Os ritmos sintéticos não são uma prescrição para você.

## Usar dados reais

```sh
export ORC_HOME="$HOME/.local/share/open-run-coach"
orc catalog
orc onboarding
orc ask 'Por que devo correr devagar nos treinos leves?'
orc workout interval-400 --date 2026-12-07 --param repetitions=4
```

Datas são ilustrativas; use a data real da sessão. O onboarding pergunta idade adulta,
apelido, experiência, objetivo, dias disponíveis, km semanais recentes, maior corrida
nos últimos 30 dias, dor e resultado opcional recente de 5 km. Também aceita
`orc onboarding --profile /privado/perfil.yaml --as-of AAAA-MM-DD`. O
[perfil sintético](examples/synthetic-profile.yaml) mostra os campos; substitua todos os
valores por dados verdadeiros e mantenha sua cópia fora do repo. Sem referência de 5 km,
use `recent_5k: null`; haverá apenas treinos leves sem alvo de pace. Atualizar perfil
exige `--replace`. Nenhum perfil pessoal seu foi criado nesta implementação.

O treino retorna `fit`, `json` e ID. Substitua os caminhos/IDs ilustrativos abaixo pelos
retornados pelos comandos:

```sh
orc validate-fit /privado/exports/w-ID.fit --expected /privado/planned-workouts/w-ID.json
orc import-activity /privado/corrida.fit --workout w-ID --utc-offset-minutes -180
orc debrief a-ID --rpe 6 --pain none --fatigue tired --sleep-hours 7 --notes 'Calor'
orc review --days 7 --as-of 2026-12-07
orc planning --start 2026-12-14 --weeks 1
```

`-180` significa UTC−3, como São Paulo; o padrão é UTC. Use o deslocamento do local e
data da corrida. Opções globais `--home`/`--modules` vêm antes do subcomando. A saída é
JSON; falhas de entrada ou limite de segurança retornam erro claro e código 2.
`orc --help` lista as opções. Mesmos dados, estado, módulos e datas geram IDs e FITs
idênticos com a versão fixada do SDK.

## Modos e treinadores

| Modo | Implementação |
|---|---|
| onboarding | Entrevista ou perfil YAML/JSON validado |
| ask | Respostas locais em português/inglês sobre pace, recuperação, tiros, Garmin e privacidade |
| workout | Uma sessão em JSON e FIT com validação semântica |
| planning | Até 12 semanas de roteiro, com dias/minutos; FIT apenas para sessões cobertas pelo perfil atual |
| debrief | RPE, dor, cansaço, sono opcional e decisão registrada |
| review | Distâncias reais, semanas, aderência por associação manual e carga por RPE |

Importação e associação são manuais em `import-activity`. Usa tempo de cronômetro da
sessão e compara voltas apenas com `wkt_step_index` utilizável. Sem correspondência,
a aderência aos tiros é desconhecida. Distância total não prova que completou os tiros.
Atividades repetidas não contam duas vezes; distância realizada substitui a reserva
planejada. `cancel-workout ID` cancela uma reserva não concluída e preserva auditoria;
o FIT exportado permanece, então remova cópias obsoletas do relógio separadamente.

| Treinador fictício | Comportamento no planejamento |
|---|---|
| Helena | Tiros de 400 m, leve e longo equilibrados |
| Alex | Velocidade controlada e menor proporção de longo |
| Gabriel | Progressivo e maior proporção de longo |
| Victor | Blocos de limiar estimado se couberem no volume atual |
| Sofia | Volume inicial em 85%, fartlek quando elegível |
| Daniel | Volume inicial em 75%, corrida/caminhada, sem qualidade |

Se uma sessão intensa não couber no volume, o planejamento usa leve e registra o motivo.
Iniciantes recebem leve/caminhada com qualquer treinador. Percentuais nos perfis são
intenções ilustrativas, não quotas fisiológicas garantidas. Os personagens não são
profissionais certificados ou protocolos validados como um todo.

Biblioteca: leve, regenerativo, tiros de 200/400/800/1.000 m, 4 × 4 min, tempo, limiar
3 × 8 min, longo, progressivo, fartlek, subida, corrida/caminhada, pace de referência
recente de 5 km e rodagem curta pré-prova. Recuperação ocorre também após o último tiro.
Subida usa esforço sem alvo de pace; o pré-prova não é um taper completo.
YAML e schemas ficam em `src/open_run_coach/resources/`; podem ser ampliados sem mudar
o motor. Também há módulos externos via `orc --modules /caminho catalog`, com pastas
`coaches/` e `workouts/`, IDs únicos e parâmetros limitados; não executam código arbitrário.

## Privacidade e IA

Perfil, planos, atividades resumidas, feedback, decisões e FITs ficam fora do checkout,
em `ORC_HOME` ou `~/.local/share/open-run-coach` (`XDG_DATA_HOME` é respeitado).
O programa recusa um diretório privado dentro do repo. O núcleo não faz chamadas de rede; comandos Garmin são explícitos. Não
copia GPS nem FITs originais para o histórico. JSON é portável, gravado atomicamente e
com permissões Unix privadas quando criado; não é criptografado. Faça backup e use um
processo gravador por vez. Falha de disco durante uma gravação de vários arquivos pode
deixar estado parcial. No repo público devem ficar só código, conhecimento, testes e
exemplos sintéticos.

A [skill](skills/open-run-coach/SKILL.md) orienta Claude, ChatGPT, Codex e outras IAs
com skills e execução local. O motor Python é instalado separadamente. Um chat sem
execução não acessa seu computador só por ler SKILL.md. Para trocar de IA, use o mesmo
diretório privado ou uma cópia privada atualizada; não há sincronização em nuvem.
Compartilhar dados com uma IA é uma decisão separada, sujeita às condições do serviço.

## Se a demonstração não encontrar o pacote

Se `python scripts/demo.py` informar que `open_run_coach` não foi encontrado, execute
`python -m pip install '.[dev]'` com o mesmo ambiente virtual ativado.

No macOS com Python 3.14, um arquivo `.pth` oculto pode impedir a importação de uma
instalação editável, mesmo que `pip show` liste o pacote. Substitua essa instalação:

```sh
python -m pip install --force-reinstall --no-deps .
python scripts/demo.py
```

A instalação normal não depende desse arquivo. Depois de alterar o motor Python,
execute `python -m pip install --no-deps .` para atualizar a CLI instalada. O script
também mostra instruções de recuperação quando algum módulo estiver indisponível.

## Garmin, ciência e limitações

FIT Workout tipo 5 contém tempo, distância, faixa de pace convertida em velocidade e
repetições nativas. O SDK oficial Garmin gera e relê; cada exportação verifica CRC,
escalas, índices, alvos e repetições contra o JSON. Os testes também leem todos os módulos
com `fitdecode`, independente. Isso verifica o arquivo; **o autor já relatou um teste positivo via Garmin Connect no 255; a nova conexão OAuth ainda precisa de teste real**. Veja o [guia USB/MTP](docs/garmin-fr255.md) para copiar a
`GARMIN/NewFiles/`. O importador de atividades do Connect não instala treinos futuros.
A integração opcional com o calendário requer aprovação da aplicação e conferência do contrato da API; veja o guia abaixo.

A [bibliografia e seus limites](docs/science.md) distinguem estudos e heurísticas.
Corrigimos o ano do estudo de intervalados PMID 30356547: é **2017**, não 2019.
O MVP atende adultos e corrida de rua; não faz diagnóstico, reabilitação, ingestão
multiesporte, alvos por FC/HRV ou planejamento anual específico de prova. A referência
de volume vence em 30 dias; pace exige 5 km dos últimos 90 dias. Há uma sessão de
qualidade por 7 dias e espaçamento por datas (confirme 48h pelo horário real).
O limite estimado de 110% da maior corrida recente não garante ausência de lesão;
distâncias de etapas abertas são estimativas. RPE ≥8, exaustão ou sono <6h reduzem
volume leve em 20% e retiram intensidade por 7 dias. Dor pausa prescrições até reavaliação
e registro explícito. Não aumenta pace/volume automaticamente por uma atividade isolada.


## Agenda semanal e Garmin Connect

Os dias e minutos salvos agora são usados pelo planejador. O horário livre é um teto;
o volume continua condicionado ao histórico. A preferência por tiros pode virar leve
quando faltar referência de desempenho, recuperação ou orçamento de tempo/volume.

```sh
orc doctor
orc preferences
orc planning --start 2026-12-09 --weeks 3
orc planning --start 2026-12-09 --weeks 10 --refresh
orc garmin status
```

As datas são exemplos. Roteiros de 6/10 semanas incluem sessões pendentes de revisão
quando a referência de volume vence; o programa não inventa uma referência futura
para exportar todos os FITs. `--refresh` substitui reservas não concluídas e preserva
cancelamentos para retirar entradas futuras próprias na próxima sincronização.

A implementação de OAuth e envio ao Connect está testada localmente, com prévia de
14 dias, IDs persistidos, prevenção de duplicação após timeout e conferência remota.
**Ainda falta aprovar a aplicação e conferir o contrato real no portal Garmin antes
de ativar o envio.** A Personal API oficial de leitura pode trazer atividades reais
com uma chave separada; o receptor empresarial de webhooks não está hospedado.

- [Ativar e usar a integração](docs/garmin-connect.md)
- [Cadastro da aplicação e critérios observados](docs/garmin-application.md)
- [Rascunho de privacidade para revisão](docs/privacy-draft.md)

O código e o site têm publicação separada da execução local. Nenhum cadastro Garmin
foi enviado e a integração API não foi ativada em uma conta real no desenvolvimento.
Não há job de sincronização recorrente ativado. A conversa/skill pode conduzir os comandos.

## Testes, CI e publicação

**Os testes são código em `tests/`, dentro do repositório.**

```sh
python -m pytest -q
ruff check .
python -m build
```

Incluem FIT binário por dois decodificadores, todos os módulos, escalas, pace invertido,
repetições, corrupção, atividade/voltas, privacidade, carga, adaptação, deduplicação e
ciclo real da CLI. A [CI](.github/workflows/ci.yml) foi configurada para Linux/Python
3.11–3.14 e Windows/macOS/Python 3.12. Os resultados atuais estão na aba Actions do repositório.
Veja [validação local](docs/validation.md). A CI não publica pacotes. O fluxo Pages separado publica apenas o site estático depois que você habilitar o GitHub Pages.

O [site público](site/index.html), a [página de privacidade](site/privacy.html) e o
workflow GitHub Pages estão incluídos. Acesse o [site do projeto](https://thiagorondon.github.io/open-run-coach/)
e a [privacidade pública](https://thiagorondon.github.io/open-run-coach/privacy.html).
Veja [publicação e URLs para a Garmin](docs/publishing.md). Revise os arquivos preparados
para garantir que não há dados privados antes de cada envio ao GitHub. [MIT](LICENSE) · [Dependências de terceiros](THIRD_PARTY.md).
