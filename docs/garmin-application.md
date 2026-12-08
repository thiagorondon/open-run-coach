# Solicitação de acesso Garmin — Open Run Coach

Autor e responsável pelo projeto: **Thiago Rondon**.
Estado: MVP em desenvolvimento, com código e site público; solicitação Garmin não enviada e aplicação não aprovada.
Conferência do formulário e das páginas oficiais: **7 de dezembro de 2026**.

## O caminho correto

1. Use sua conta Garmin para acessar o [Garmin Connect Developer Program](https://developer.garmin.com/gc-developer-program/).
2. Solicite **Starter Access** no [formulário oficial](https://www.garmin.com/en-US/forms/StarterGarminConnectDeveloperAccess/).
3. Solicite **Training API** para treinos/calendário e **Activity API** para atividades realizadas. Não marque Health API ou outras APIs sem uma necessidade concreta.
4. Aguarde aprovação e acesso ao Developer Portal. Cadastre a aplicação/credenciais e o endereço de retorno OAuth conforme o portal permitir.
5. Configure as credenciais somente no computador, por entrada privada. Autorize a conta de atleta na página da Garmin. Sincronize uma sessão de teste e confira a data e as etapas no Connect e no Forerunner 255.

A [FAQ oficial](https://developer.garmin.com/gc-developer-program/enterprise/program-faq/) menciona desenvolvedores individuais e startups. O formulário, entretanto, declara que se destina a empresas/organizações e serviços, e pede identificação do responsável legal. Um projeto individual open source deve apresentar essa condição com transparência. **Não há aprovação garantida nem base para inventar uma empresa ou CNPJ.** Caso o formulário não aceite seu enquadramento, peça esclarecimento à Garmin.

A Personal API é voltada à leitura dos próprios dados. Ela pode alimentar o retorno de atividades, mas não publica treinos no calendário. O Connect IQ é outro programa; não é necessário lançar um app de relógio ou um app em loja para ter uma integração de servidor/desktop com o Connect. A elegibilidade concreta será decidida pela Garmin.

## Campos efetivamente observados no formulário

- Organização responsável e URL do site.
- URL da política de privacidade.
- Nome, cargo, e-mail e endereço do contato responsável.
- Serviço principal e setor atendido.
- Descrição do aplicativo, experiência e uso das APIs.
- Modelo de negócio.
- Cada fornecedor, serviço de hospedagem, analytics ou IA que processe dados Garmin.
- APIs desejadas e estimativa de usuários nos próximos 12 meses.
- Eventual contato anterior com a Garmin.

Não foi observado um requisito explícito de aplicativo mobile, App Store/Play Store ou licença proprietária. O formulário não promete aceitar qualquer projeto individual; a política MIT, por si só, não garante acesso.

## Ficha factual para preencher

- Nome do produto: **Open Run Coach**.
- Responsável: **Thiago Rondon**. Organização jurídica: informar o enquadramento real.
- Categoria sugerida entre as opções: **Coaching & Training Programs**.
- Setor sugerido: **Personal Training & Coaching** ou **Fitness & Wellness**, conforme o uso real.
- Estágio: MVP Python local, em desenvolvimento; autor relatou teste bem-sucedido no Forerunner 255 via Garmin Connect. A nova integração API não foi validada ao vivo.
- Modelo atual: projeto open source, licença MIT, execução local, sem cobrança ou anúncios implementados.
- Usuários: estimativa a declarar pelo responsável; selecionar 0–100 somente se corresponder à expectativa real.
- Site: https://thiagorondon.github.io/open-run-coach/
- Privacidade: https://thiagorondon.github.io/open-run-coach/privacy.html
- Retorno OAuth proposto: https://thiagorondon.github.io/open-run-coach/callback.html — depende de aceite e registro no portal.
- Contato privado para usuários externos: a definir pelo responsável.
- Hospedagem: GitHub Pages somente para páginas estáticas; programa e dados do atleta ficam no computador. Não há servidor de sincronização hospedado.
- IA: a interface atual utiliza OpenAI/Codex a pedido do usuário; outras interfaces, como Claude, são opcionais. Informar o desenho final e fornecedores efetivamente usados, em vez de prometer ausência de processamento por terceiros. A CLI não envia dados automaticamente a provedores de IA.

## Texto de descrição proposto (revisar antes de enviar)

Open Run Coach is an open-source running coaching tool maintained by Thiago Rondon. It runs locally in Python and helps runners create structured workouts using configurable coaching profiles, explicit availability constraints, and training history. Users can interact through a command-line interface or an execution-capable AI assistant. We request the Training API to publish user-approved running workouts and their scheduled dates to Garmin Connect, and the Activity API to retrieve completed runs for comparison with the plan and user-reported feedback. Garmin Connect handles device synchronization. The project is currently a local MVP; the new API integration is not live yet. We do not request Garmin account passwords, and API credentials and athlete history are kept outside the public source repository.

## Pendências concretas antes do envio

1. Definir o responsável/organização e contato real.
2. Revisar a apresentação e a política publicadas antes de enviar o pedido Garmin.
3. Decidir quais dados podem ser compartilhados com quais interfaces de IA e declarar os fornecedores utilizados.
4. Confirmar com o portal a URL de retorno, permissões e especificação atual da Training API.
5. Após aprovação, manter a especificação e credenciais restritas na pasta privada. Não publicar documentos do portal que tenham restrições de distribuição.

O cadastro da aplicação não substitui o consentimento de cada atleta. A autorização OAuth ocorre separadamente. Uma resposta positiva da API confirma aceitação pelo Connect, não recebimento ou execução no relógio.


## Site GitHub Pages preparado

A apresentação, privacidade e retorno OAuth estão na pasta `site/`. O workflow
`.github/workflows/pages.yml` usa automaticamente o proprietário e nome do repositório
para gerar as URLs. Siga [o guia de publicação](publishing.md). Após publicar e revisar,
use a URL raiz como site e `privacy.html` como política. `callback.html` é uma proposta
de retorno; o endereço deverá ser registrado e aceito pela Garmin. Não há Client Secret
no site. A existência dessas páginas não representa aprovação do aplicativo.
