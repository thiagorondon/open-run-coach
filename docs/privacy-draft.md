# Política de privacidade — rascunho do Open Run Coach

Autor: Thiago Rondon. **Rascunho para revisão; faltam identificação jurídica, contato, URL pública e definição final da implantação. Não apresentar como política publicada.**

## Responsável e finalidade

O Open Run Coach é um projeto de treinamento de corrida mantido por Thiago Rondon. Identificação do responsável legal, contato de privacidade e data de vigência devem ser definidos antes da publicação.
O projeto organiza preferências e histórico de corrida, gera treinos estruturados, pode publicar treinos autorizados no Garmin Connect e comparar atividades concluídas com o planejamento.

## Dados utilizados

Apelido/nome, idade adulta, objetivos, disponibilidade, volume de corrida, referência de desempenho quando fornecida, relato de dor/cansaço/esforço/sono, treinos planejados, datas, resumos de atividades e identificadores Garmin necessários à associação. FITs originais podem conter coordenadas GPS e outros dados do dispositivo; a importação processa o arquivo localmente, retém o resumo suportado e descarta a cópia temporária do FIT, sem persistir coordenadas no histórico do programa. O arquivo original que o usuário já possuía não é apagado.

## Armazenamento e segurança

O perfil, histórico, credenciais e registros de sincronização ficam no diretório privado configurado pelo usuário, fora do repositório público. Arquivos novos usam permissões Unix restritas quando disponíveis; no Windows aplicam-se os controles do sistema de arquivos. Os arquivos locais não são criptografados pelo programa; o usuário deve proteger o computador e seus backups. Não existe um servidor de produção ou hospedagem definido nesta versão local.

## Garmin e autorização

A integração oficial utiliza autorização OAuth na Garmin. O programa não solicita a senha da conta Garmin. Somente operações explicitamente acionadas de sincronização transferem treinos e datas ao Garmin Connect. Leituras de atividades exigem o acesso/permissões correspondentes. Desconectar revoga a associação OAuth quando a Garmin estiver acessível e remove as credenciais locais; o histórico local e treinos já presentes no Connect são preservados, salvo ação específica do usuário.

## Interfaces de IA e outros fornecedores

A CLI de cálculo não envia dados a uma IA. Caso o usuário escolha uma interface de IA com acesso ao projeto/arquivos, informações lidas ou compartilhadas na conversa poderão ser processadas por esse serviço. A interface atual inclui OpenAI/Codex; o uso de Anthropic/Claude ou outro serviço depende da escolha e configuração do usuário. Cada serviço tem suas próprias condições e configurações de tratamento de dados. A implantação pública deverá identificar os fornecedores efetivamente usados, suas finalidades e as escolhas do usuário. Esta política não promete ausência de retenção, transferência internacional ou uso de dados por terceiros além do controle do projeto.

## Retenção, acesso e exclusão

O histórico local é mantido até o usuário removê-lo. É possível acessar e copiar os arquivos privados. O procedimento de exclusão deve distinguir credenciais, histórico local, backups, dados compartilhados com IA e registros no Garmin Connect; apagar uma cópia local não apaga automaticamente cópias em outros serviços. Contato e procedimento de atendimento de solicitações precisam ser definidos antes da publicação.

## Escopo

Ferramenta destinada a adultos. Não oferece diagnóstico ou reabilitação e não valida clinicamente os treinadores fictícios. A política e os fluxos finais precisam ser revisados conforme a jurisdição e a operação real do responsável antes de aceitar usuários externos.
