# Publicar no GitHub e ativar o site

Autor: Thiago Rondon. Este guia descreve a publicação do código e do site estático;
a ativação da integração Garmin depende de aprovação e configuração separadas.

## Repositório público

Crie um repositório público, preferencialmente `open-run-coach`, em sua conta GitHub.
Como README e licença MIT já existem aqui, crie o repositório remoto vazio para evitar
arquivos iniciais conflitantes. Na pasta local, quando decidir publicar:

```sh
git init
git branch -M main
git add .
git status --short
# Confira os arquivos preparados antes do commit.
git commit -m "Initial Open Run Coach release"
git remote add origin https://github.com/thiagorondon/open-run-coach.git
git push -u origin main
```

Substitua `thiagorondon` e o nome se usar outro repositório. `.venv`, `_site`, caches,
`build`, `dist`, arquivos pessoais FIT e diretórios privados estão excluídos pelo
`.gitignore`. Perfil, histórico, tokens e especificações Garmin ficam fora do checkout;
não os copie para o repositório. Exemplos versionados são sintéticos.

## GitHub Pages

1. No repositório publicado, abra **Settings → Pages**.
2. Em **Build and deployment → Source**, escolha **GitHub Actions**.
3. Abra **Actions → Publish project site → Run workflow** e execute na branch `main`.
4. Após a conclusão, a URL aparece no ambiente `github-pages` e em Settings → Pages.

O fluxo `.github/workflows/pages.yml` também publica alterações da pasta `site/` na
branch `main`, depois que o Pages estiver habilitado. Só o diretório estático construído
é enviado ao Pages. Testes, programa Python, credenciais e dados do atleta não fazem
parte desse artefato. O GitHub Pages não executa o Python nem hospeda a fila de sync.

O endereço padrão de um site de projeto será:

- Site: `https://thiagorondon.github.io/open-run-coach/`
- Privacidade: `https://thiagorondon.github.io/open-run-coach/privacy.html`
- Integração: `https://thiagorondon.github.io/open-run-coach/garmin.html`
- Retorno OAuth proposto: `https://thiagorondon.github.io/open-run-coach/callback.html`

O construtor usa `GITHUB_REPOSITORY` automaticamente no GitHub Actions. Não é preciso
editar HTML para trocar seu usuário/nome de repositório. Repositórios de usuário
`thiagorondon.github.io` também são suportados, sem subpasta. Um domínio personalizado
pode ser configurado depois; o construtor aceita `--base-url` para metadados de URL.

## Conferir antes de usar no pedido Garmin

Leia a apresentação e a página de privacidade e confirme que descrevem sua operação.
O responsável está identificado como Thiago Rondon; o contato inicial é o repositório.
Não peça nem receba dados sensíveis em issues públicas. Um contato privado próprio
pode ser incluído antes de aceitar usuários externos. A política descreve execução
local e uma integração ainda não ativada, sem prometer serviço hospedado ou aprovação.

Use o endereço público do site e de `privacy.html` no formulário Starter. O projeto é
individual e open source; declare isso. O formulário é voltado a organizações/serviços,
e a aceitação desse enquadramento é decisão da Garmin. Veja a
[ficha do cadastro](garmin-application.md).

A página `callback.html` permite concluir manualmente no terminal uma autorização
iniciada pelo programa. Ela não guarda Client Secret, não troca códigos por tokens,
não solicita senhas e não chama APIs. O endereço precisa ser registrado e aceito pela
Garmin. Códigos temporários são recebidos na URL, retirados da barra e copiados somente
por ação do usuário; a requisição inicial passa pela hospedagem do GitHub. Um app
multiusuário futuro deve manter segredos no servidor, não dentro de um app distribuído.

## Prévia local

```sh
python scripts/build_pages.py --repository thiagorondon/open-run-coach --output _site
python -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Abra `http://127.0.0.1:8000/`. O construtor aceita somente os arquivos públicos de
`site/`, valida o formato do repositório e recusa uma pasta de saída com arquivos
alheios. Sem bibliotecas de frontend, fontes externas, analytics ou etapa npm.

## Validação

```sh
python -m pytest -q
ruff check .
python -m build
```

Os testes de site verificam links locais, subpastas GitHub Pages, páginas em raiz e
isolamento dos arquivos públicos. O fluxo de CI valida o código, a demonstração e o
empacotamento. O fluxo Pages cuida somente da publicação estática.

Fontes oficiais:

- [Publicação com workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
- [GitHub Pages e tipos de site](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
- [Garmin Developer Program FAQ](https://developer.garmin.com/gc-developer-program/enterprise/program-faq/)
