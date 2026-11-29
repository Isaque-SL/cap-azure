# Deploy do CAP no Azure App Service

Este guia assume o repositório CAP e o projeto Django localizado em `mysite/`.
O App Service Linux é adequado para executar o projeto com Gunicorn. Em
produção, o app usa PostgreSQL gerenciado e os arquivos estáticos são servidos
por WhiteNoise.

## Auditoria e decisões

- Projeto Django 6.0.6; não há arquivo que declare a versão do Python. Django
  6 requer Python 3.12 ou superior. Configure o App Service com Python 3.12.
- O settings de desenvolvimento usa SQLite em `mysite/db_development.sqlite3`.
  Esse banco permanece para desenvolvimento local; não é adequado como banco
  persistente de produção no App Service.
- As configurações estão em `mysite/config/settings/`: `settings.py` é a base,
  com módulos de desenvolvimento, teste e produção. `manage.py` continua
  selecionando desenvolvimento por padrão.
- `wsgi.py` e `asgi.py` agora selecionam produção por padrão, sem sobrepor um
  `DJANGO_SETTINGS_MODULE` que tenha sido configurado explicitamente.
- Os estáticos já estão organizados nos diretórios `static/` dos aplicativos e
  os templates usam `{% static %}`. A configuração de produção inclui
  WhiteNoise e armazenamento com manifesto/compressão; a coleta não modifica
  templates ou a identidade visual.
- Há arquivos de estrutura/código antigos e uma pasta `mysite2/` no repositório.
  Eles foram preservados. O app executável e o diretório de trabalho usados
  neste guia são `mysite/`.
- Não há campos de upload (`FileField`/`ImageField`) no uso atual identificado.
  O armazenamento de mídia local não é compartilhado nem persistente em várias
  instâncias; para uploads futuros, provisionar Azure Blob Storage.

## Pré-requisitos

1. Uma assinatura Azure com permissão para criar recursos.
2. Azure App Service Linux configurado com runtime Python 3.12.
3. Um servidor **Azure Database for PostgreSQL Flexible Server**, com banco,
   usuário e conectividade de rede/TLS configurados.
4. Azure CLI (`az`) instalado e acesso ao GitHub/repositório.
5. Código deste repositório disponível localmente.

O App Service e o PostgreSQL são recursos separados e faturáveis. Configure a
rede/firewall do servidor PostgreSQL para permitir conexão a partir do App
Service (ou use integração de rede privada). Não exponha o servidor PostgreSQL
publicamente sem restrições.

## Alterações técnicas incluídas

- Chave aleatória temporária no settings-base para desenvolvimento; produção
  exige `DJANGO_SECRET_KEY`.
- Settings de produção `DEBUG=False`, hosts/origens configuráveis, PostgreSQL,
  HTTPS, cookies seguros, cabeçalhos HSTS e reconhecimento do proxy HTTPS do
  App Service.
- WhiteNoise no middleware e `CompressedManifestStaticFilesStorage`.
- `psycopg[binary]` como driver PostgreSQL; Gunicorn e WhiteNoise já estavam
  declarados nas dependências.
- WSGI/ASGI com seleção de produção por padrão.

## Variáveis de ambiente

Configure estas variáveis em **App Service → Configuração → Configurações do
aplicativo**. Marque informações sensíveis como *deployment slot setting* se
usar slots. O Azure fornece `WEBSITE_HOSTNAME` automaticamente.

| Nome | Obrigatória | Significado |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | Recomendado | Use `config.settings.production`. |
| `DJANGO_SECRET_KEY` | Sim | Segredo aleatório exclusivo, longo e privado; armazene como configuração secreta, nunca no Git. |
| `DJANGO_ALLOWED_HOSTS` | Condicional | Hosts adicionais separados por vírgula; o hostname padrão do App Service é incluído por `WEBSITE_HOSTNAME`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Condicional | Origens completas, com esquema, separadas por vírgula (por exemplo, `https://cap.exemplo.com`) para domínios personalizados. |
| `POSTGRES_DB` | Sim | Nome do banco PostgreSQL. |
| `POSTGRES_USER` | Sim | Usuário do banco. |
| `POSTGRES_PASSWORD` | Sim | Senha do usuário; configurar como segredo do App Service. |
| `POSTGRES_HOST` | Sim | FQDN do servidor PostgreSQL. |
| `POSTGRES_PORT` | Não | Porta do PostgreSQL; padrão `5432`. |
| `POSTGRES_SSLMODE` | Não | Modo TLS do driver; padrão `require`. |

Use um gerador de segredos confiável para `DJANGO_SECRET_KEY` e a senha do
banco. Não reutilize credenciais de desenvolvimento. Se for usado domínio
personalizado, acrescente-o a `DJANGO_ALLOWED_HOSTS` e sua origem HTTPS a
`DJANGO_CSRF_TRUSTED_ORIGINS`, além de configurar o certificado/hostname no
Azure.

Em desenvolvimento, `python manage.py ...` continua usando as configurações de
desenvolvimento e SQLite; a chave local é gerada para cada processo se
`DJANGO_SECRET_KEY` não estiver definida.

## Criar e configurar o App Service

1. No Portal Azure, crie um **Azure Database for PostgreSQL Flexible Server**.
   Crie um banco e usuário dedicados, exija TLS e registre host, nome do banco,
   usuário e senha. Configure regras de rede para o App Service. Faça backup
   antes de qualquer migração de dados existente; este deploy não migra nem
   apaga automaticamente o SQLite local.
2. Crie um **App Service** Linux com runtime Python 3.12. Escolha um plano
   compatível com sua carga e região.
3. Em **Configuração → Configurações gerais**, use o comando de inicialização:

   ```sh
   cd /home/site/wwwroot/mysite && gunicorn --bind=0.0.0.0:8000 --timeout 600 config.wsgi:application
   ```

4. Em **Configuração → Configurações do aplicativo**, defina as variáveis da
   tabela acima e `SCM_DO_BUILD_DURING_DEPLOYMENT=true`. Defina
   `DJANGO_SETTINGS_MODULE=config.settings.production`.
5. Em **Configuração → Configurações gerais**, habilite **HTTPS Only**. O
   settings de produção redireciona HTTP para HTTPS; o cabeçalho encaminhado
   `X-Forwarded-Proto` é confiado para evitar loops atrás do proxy Azure.
6. Salve a configuração e reinicie o App Service depois de a implantação e as
   configurações de banco estarem prontas.

O valor `WEBSITE_HOSTNAME` acrescentado pelo App Service permite o hostname
`*.azurewebsites.net` sem configuração manual. Não use `ALLOWED_HOSTS=["*"]` em
produção.

## Instalar dependências e enviar o código

O `requirements.txt` fica na raiz do repositório e o código Django em
`mysite/`. O build remoto do App Service instala as dependências desse arquivo.
Uma opção simples de publicação é o ZIP Deploy com Azure CLI, a partir da raiz
deste repositório. Para incluir as alterações atuais ainda não commitadas e
excluir o banco de desenvolvimento/arquivos gerados, execute:

```sh
zip -r -FS ../cap-deploy.zip . \
  -x '.git' '.git/*' '*/.git/*' '.env' '*/.env' '*.sqlite3' \
  '*.sqlite3-journal' 'mysite/static/*' '*/__pycache__/*' '*.pyc' \
  '.DS_Store' '*/.DS_Store' '.cap-azure-source-backup' \
  '.cap-azure-source-backup/*'
az login
az webapp deploy --resource-group <grupo-de-recursos> --name <nome-do-app> \
  --src-path ../cap-deploy.zip --type zip
```

Execute o comando na raiz do repositório `cap-azure`; o ZIP fica no diretório
acima para não ser incluído acidentalmente em uma implantação futura. Não faça
commit nem empacote segredos.

Alternativamente, configure **Deployment Center** para conectar o repositório
GitHub e selecione o branch a publicar. Confirme que o processo de build
instala `requirements.txt` na raiz do repositório. O build remoto é importante
para que dependências binárias sejam instaladas em Linux.

## Migrações e arquivos estáticos

Não execute migrações automaticamente em cada inicialização do Gunicorn. Depois
de publicar o código e configurar a conectividade do banco, use SSH/console do
App Service (ou um job de implantação de instância única) para executar:

```sh
cd /home/site/wwwroot/mysite
python manage.py check --deploy --settings=config.settings.production
python manage.py migrate --noinput --settings=config.settings.production
python manage.py collectstatic --noinput --settings=config.settings.production
```

Execute `migrate` uma vez por release, antes de escalar para várias instâncias.
Verifique o backup do banco antes de mudanças de esquema. As migrações existentes
são preservadas; não execute `makemigrations` como substituto de `migrate`.

`collectstatic` reúne os arquivos dos aplicativos em `mysite/static/`. Esse
diretório está ignorado pelo Git; WhiteNoise publica os arquivos coletados.
Repita `collectstatic` após alterações de CSS, JavaScript ou imagens.

## Verificação do funcionamento

- Em **Log stream** do App Service, verifique a inicialização do Gunicorn sem
  erro de importação nem de conexão ao banco.
- Abra `https://<nome-do-app>.azurewebsites.net/` e verifique login, páginas
  principais e carregamento dos CSS/imagens.
- Acesse `/admin/` se houver um superusuário; crie-o com
  `python manage.py createsuperuser --settings=config.settings.production`.
- Teste uma operação de leitura e gravação (por exemplo, criar um evento de
  teste) e confirme que persiste após reiniciar o App Service.
- Verifique que HTTP redireciona para HTTPS e que uma origem/host não autorizado
  não acessa a aplicação.
- No ambiente local, a partir de `mysite/`, use:

  ```sh
  python manage.py check
  python manage.py test apps.calendarios.tests apps.core.tests \
    apps.eventos.tests apps.turmas.tests apps.usuarios.tests
  ```

  A execução sem rótulos (`python manage.py test`) atualmente não descobre os
  testes desses aplicativos; por isso, informe os módulos explicitamente.

O `check --deploy` pode emitir os avisos `security.W005` e `security.W021`
porque a configuração não habilita HSTS para subdomínios nem o preload. Essa
escolha evita impor HTTPS a subdomínios não verificados; habilite essas opções
somente depois de confirmar que todos os subdomínios e o domínio atendem aos
requisitos do HSTS preload.

## Problemas comuns

- **Falha de importação de Django/dependências**: verifique
  `SCM_DO_BUILD_DURING_DEPLOYMENT=true`, o build remoto e os logs do Deployment
  Center; confirme que o pacote contém o `requirements.txt` da raiz.
- **`ImproperlyConfigured` sobre segredo, host ou banco**: configure todas as
  variáveis obrigatórias e reinicie a aplicação.
- **`DisallowedHost`**: acrescente o hostname/domínio a
  `DJANGO_ALLOWED_HOSTS`; não habilite wildcard em produção.
- **Erro CSRF em domínio personalizado**: informe a origem completa `https://...`
  em `DJANGO_CSRF_TRUSTED_ORIGINS`.
- **Erro/timeout PostgreSQL**: confirme FQDN, credenciais, porta 5432, regra de
  rede/firewall, rota privada e TLS (`POSTGRES_SSLMODE=require`).
- **Redirecionamento HTTPS em loop**: mantenha o proxy encaminhando
  `X-Forwarded-Proto` e confirme `SECURE_PROXY_SSL_HEADER`; use HTTPS Only no
  App Service.
- **Estáticos ausentes ou 404**: execute novamente `collectstatic`, confirme
  que `STATIC_ROOT` é gravável e examine os logs de inicialização do WhiteNoise.
- **Dados locais não aparecem no Azure**: SQLite de desenvolvimento não é
  copiado nem convertido. A importação de dados para PostgreSQL é uma operação
  separada, que exige plano e backup próprios.

## Itens que exigem ação no Azure

- Criar/configurar App Service Linux e servidor PostgreSQL Flexible Server.
- Configurar rede/Firewall/VNet entre App Service e PostgreSQL.
- Inserir segredos e demais App Settings; habilitar HTTPS Only e configurar
  domínio/certificado se aplicável.
- Configurar fonte de implantação/build e realizar publicação.
- Executar e validar manualmente as migrações e a coleta de estáticos, e
  configurar backup/monitoramento para produção.
