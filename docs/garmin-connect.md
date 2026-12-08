# Garmin Connect — ativação e uso

Autor: Thiago Rondon. Versão 0.2.0.

**Estado real:** OAuth, fila de publicação, validação, reconciliação e leitura de
atividades estão implementados e têm testes locais com um provedor simulado.
A aplicação Garmin do Open Run Coach ainda não foi aprovada. A nova integração não
foi conectada a uma conta real. Não há envio automático em segundo plano.
O autor relatou que o fluxo via Garmin Connect funcionou no Forerunner 255; isso é
separado da validação da integração OAuth recém-implementada.

## Antes da aprovação

```sh
orc doctor
orc garmin status
orc preferences
```

Esses comandos são locais e não enviam dados. Prepare o cadastro com a
[ficha do projeto](garmin-application.md) e revise o
[rascunho de privacidade](privacy-draft.md). O site, contato real, enquadramento e
credenciais ainda precisam ser definidos. Nada foi publicado ou submetido.

## Agenda e planos

`orc preferences --file /pasta/privada/preferences.yaml` grava dias, tipos desejados e
limites de tempo. O onboarding também aceita `--preferences ARQUIVO`. Veja o
[exemplo sintético](../examples/synthetic-preferences.yaml). Limites incluem o tempo
do aquecimento e desaquecimento corridos; `null` significa sem limite de agenda,
não distância ilimitada. O perfil precisa ter o mesmo número de dias por semana.

```sh
orc planning --start 2026-12-09 --weeks 3
orc planning --start 2026-12-09 --weeks 10 --refresh
```

Datas são exemplos. Agora os dias exatos e minutos são respeitados. `--refresh`
substitui reservas não concluídas na janela, guarda cancelamentos para a próxima
sincronização e preserva atividades realizadas. Repetir a mesma geração não duplica
reservas. Sem referência de desempenho ou recuperação adequada, a preferência por
tiros vira treino leve com motivo registrado. A disponibilidade não exige preencher
todo o horário livre.

Até 12 semanas podem ser organizadas, mas sessões após o vencimento da referência
atual de volume aparecem em `pending_sessions` como `baseline_review_required`.
Elas não geram FIT nem são publicadas. Atualize o perfil com dados reais para gerar
o próximo bloco; a referência de volume não é renovada artificialmente para criar
um plano inteiro de 10 semanas. Não há progressão de condicionamento presumida.

## Após aprovação da Garmin

1. Cadastre a aplicação no portal e obtenha Client ID/Client Secret.
2. Registre o endereço de retorno OAuth permitido pela Garmin. O site GitHub Pages inclui `callback.html`; veja [publicação](publishing.md). O código suporta
   receber o endereço completo de retorno em um prompt privado; não exige expor um
   servidor local. Um endereço de loopback só pode ser usado se a Garmin o aceitar.
3. Adapte e confira a especificação privada da Training API do portal no formato de
   contrato abaixo. Não use as rotas falsas dos testes na produção.
4. Configure a aplicação. O segredo é lido em um prompt privado ou de
   `ORC_GARMIN_CLIENT_SECRET`, nunca de um argumento público.

```sh
orc garmin setup --client-id SEU_CLIENT_ID --redirect-uri https://SEU_DOMINIO/callback --contract /pasta/privada/garmin-contract.json
orc garmin connect
```

Abra a URL de autorização retornada, confira as permissões e autorize na própria
Garmin. Depois, em seu terminal:

```sh
orc garmin finish
```

Cole a URL completa de retorno no prompt privado. Não cole códigos, senhas, chaves ou
URLs com códigos na conversa. Estado OAuth, expiração e tokens são verificados. A
renovação de tokens usa o refresh token mais recente e fica persistida privadamente.

## Contrato da Training API

A documentação detalhada da Training API está no portal aprovado. Para evitar inventar
rotas, versões ou garantias de compatibilidade, esta versão exige um contrato privado
conferido contra essa especificação. Campos do contrato:

- `version`: versão efetivamente conferida no portal.
- `portal_verified: true`: só depois de conferir os itens abaixo.
- `base_url`: origem HTTPS oficial da Garmin, conforme o portal.
- `operations`: `create_workout`, `get_workout`, `delete_workout`, `create_schedule`,
  `get_schedule`, `delete_schedule`, com `method` e `path`; operações de leitura/exclusão
  usam `{id}`; criações também declaram `response_id`, o campo de ID da resposta.
- `workout_schema` e `schedule_schema`: schemas autocontidos e sem `$ref`, derivados
  da especificação autorizada, para validar o corpo antes de enviar.
- `schedule_body`: objeto exigido pela API com `${workout_id}` e `${date}` como valores
  substituíveis. `remote_date_field` aponta para o campo de data no objeto.

O serializador atual suporta o modelo de etapas `WorkoutStep`/`WorkoutRepeatStep`,
`RUNNING`, tempo em segundos, distância em metros e alvo absoluto de velocidade em
m/s. Se o schema autorizado for diferente, a validação deve falhar e o adaptador deve
ser ajustado antes de habilitar envios. **Ainda falta essa conferência do contrato real;
os testes não substituem a homologação.** Especificações restritas ficam fora do repo.

## Publicar a janela e atualizar o calendário

```sh
orc garmin sync --start 2026-12-09
orc garmin sync --start 2026-12-09 --apply
```

O primeiro comando só mostra uma prévia; o segundo publica. A janela padrão é de
14 dias, ajustável entre 1 e 14. Conteúdo e agendamento são recursos distintos, com
IDs guardados na pasta privada. Uma segunda execução reutiliza os IDs em vez de
recriar as sessões. Alterações de perfil/recuperação exigem regeneração do planejamento
antes da publicação. Edições feitas diretamente no Connect são detectadas e não são
sobrescritas silenciosamente. Cancelamentos retiram somente entradas futuras próprias
do calendário, preservando conteúdo compartilhado, sessões passadas e atividades feitas.

Depois abra o Garmin Connect no celular, sincronize com o relógio e confira as datas e
as etapas. Uma resposta positiva da API não comprova chegada ao Forerunner.

## Falhas e reconciliação

Uma resposta perdida durante criação pode significar que o objeto já existe na Garmin.
O programa bloqueia novas tentativas dessa operação até conferir os IDs, evitando
POSTs duplicados. Verifique o Connect/portal e execute:

```sh
orc garmin reconcile w-ID --remote-workout-id ID --remote-schedule-id ID
```

Se o problema ocorreu antes de qualquer tentativa de agendamento, pode bastar o ID do
treino. As referências e o conteúdo remoto são conferidos antes de recuperar o estado.
Não há repetição automática de escritas após timeout, 429 ou falha ambígua. Remova um
`garmin-sync.lock` residual só depois de confirmar que o processo anterior parou.

## Trazer resultados reais

A versão local usa opcionalmente a **Personal API oficial de leitura**, com chave
separada da aplicação Training. Crie sua chave na configuração de Personal API do
Garmin Connect. Guarde-a fora do repo, em arquivo privado ou na variável
`ORC_GARMIN_PERSONAL_API_KEY`.

```sh
orc garmin pull --start 2026-12-01 --end 2026-12-07 --key-file /pasta/privada/chave-garmin --utc-offset-minutes -180
```

Downloads FIT/ZIP são validados; a cópia temporária é descartada após extrair o resumo.
A associação automática exige um ID remoto de treino conhecido, não só distância ou
horário semelhante. Importações são deduplicadas. O retorno lista quais atividades
precisam de RPE, dor e cansaço em `debrief`. Não há feedback subjetivo inventado.
O receptor de webhooks da Activity API empresarial não foi hospedado nesta versão.

Para desconectar a associação OAuth, preservando o histórico:

```sh
orc garmin disconnect
```

A chave Personal API é separada: revogue-a na Garmin e remova a variável/arquivo local
caso também queira encerrar esse acesso. Credenciais locais são texto simples protegido
por permissões do sistema, não um cofre criptografado.
