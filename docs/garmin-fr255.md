# Garmin Forerunner 255 — USB / FIT Workout

**Status atualizado (2026-12-07):** o autor relatou teste bem-sucedido no Forerunner
255 via Garmin Connect. Esse relato não demonstra a validação da nova conexão OAuth
nem identifica todos os detalhes de importação, firmware ou alertas. Os FITs também
passam por testes binários com dois decodificadores. A integração nova com o calendário
está descrita em [garmin-connect.md](garmin-connect.md) e ainda depende de aprovação
da aplicação e conferência do contrato real. O procedimento USB abaixo segue como
alternativa local.

## Português

1. Gere o treino com `orc workout …`. O resultado informa `fit` e `json`, em seu diretório privado.
2. Execute `orc validate-fit /caminho/treino.fit --expected /caminho/treino.json`.
3. Use um cabo USB **com dados**, conecte o relógio e verifique Configurações → Sistema → Modo USB. O modo de transferência pode aparecer como MTP ou armazenamento em massa, conforme variante/firmware. Feche Garmin Express se ele estiver ocupando a conexão.
4. No Windows, abra o dispositivo no Explorador; no Linux, use o gerenciador com suporte a MTP ou o volume montado. No macOS, dispositivos MTP podem **não aparecer no Finder**. Use um cliente MTP compatível e de sua confiança para acessar o armazenamento. Não existe um caminho `/Volumes/GARMIN` universal para todas as variantes do 255.
5. No armazenamento interno, encontre a pasta **`GARMIN/NewFiles/`** (maiúsculas/minúsculas podem variar na apresentação). Copie apenas o FIT Workout gerado. Não substitua pastas do sistema. Se a pasta não estiver acessível, confira a conexão e o modo USB antes de continuar.
6. Finalize a transferência e desconecte com segurança. Aguarde o processamento.
7. No relógio: START → Corrida → segure UP → Treino/Treinamento → Treinos (nomes variam). Abra o treino pelo nome e confira aquecimento, tiros, recuperação, número de repetições, desaquecimento e faixas de pace antes de iniciar.
8. Confira som/vibração e alertas do perfil de corrida. Um alvo de velocidade personalizado representa uma faixa de pace: o objetivo é alertar quando estiver rápido/lento. Latência de GPS, suavização, firmware e configurações influenciam os avisos. Faça um teste curto e confortável antes de depender dos alertas.

Os nomes no FIT têm até 31 caracteres ASCII e um sufixo do identificador. A recuperação
faz parte de cada repetição, **inclusive depois do último tiro**, seguida do desaquecimento.
Os arquivos não agendam automaticamente o treino no calendário do relógio.

Para analisar a corrida, copie seu FIT de atividade de `GARMIN/Activity/` quando
acessível, ou exporte o arquivo original da atividade no Garmin Connect. Importe com
`orc import-activity atividade.fit --workout ID --utc-offset-minutes -180`
para uma atividade ocorrida em São Paulo (UTC−3). Use o deslocamento correto do local
e da data da atividade; o padrão da CLI é UTC. Uma atividade concluída e um treino
futuro são tipos FIT diferentes. O importador de atividades do Connect não instala
arquivos Workout. Nenhuma credencial Garmin é necessária para esta CLI.

## English

Generate a workout and run `validate-fit` with its expected JSON. Connect a data-capable
USB cable, enable the device's transfer mode and open internal storage. Windows/Linux
may expose a mounted volume or MTP device; macOS may need a compatible MTP client
because Finder does not mount all Forerunner 255 variants. Transfer the workout to
`GARMIN/NewFiles/`, disconnect safely, then open Run → Training → Workouts on the watch.
Inspect every step and pace band, enable suitable sound/vibration alerts and test a short
easy session first. The author reported successful Connect-based Forerunner 255 use; the new OAuth integration is not live-verified. A generated
Workout FIT cannot be uploaded through Garmin Connect's completed-activity importer.
Import an original Activity FIT for analysis and specify the UTC offset at the run's
location/date when linking it to a planned workout.

## Fontes oficiais / Official references (checked 2026-12-07)

- [Garmin Workout file specification](https://developer.garmin.com/fit/file-types/workout/)
- [Garmin encoding recipe — manual device loading](https://developer.garmin.com/fit/cookbook/encoding-workout-files/)
- [Official Garmin Python SDK](https://github.com/garmin/fit-python-sdk)
- [Garmin MTP devices — includes Forerunner 255 family](https://support.garmin.com/en-US/?faq=CZqibgTHMb0dAYEaj2UiU7)
- [Forerunner 255 manual — system USB settings](https://www8.garmin.com/manuals-apac/webhelp/forerunner255series/EN-SG/GUID-F5E2CA23-D126-4386-A0ED-8378EEFE066C-664.html)
- [Forerunner 255 owner's manual](https://www8.garmin.com/manuals/webhelp/GUID-676967A0-1B23-4384-9BC9-76F3D643F1C8/EN-US/Forerunner_255_OM_EN-US.pdf)
