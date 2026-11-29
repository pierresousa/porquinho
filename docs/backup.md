# Backup do banco

Todo domingo de madrugada o workflow **Backup semanal** (`.github/workflows/backup.yml`) faz uma cópia
completa do banco do Neon com `pg_dump`, confere que o arquivo abre, criptografa com a sua senha
(`BACKUP_PASSPHRASE`, AES-256 via GPG) e envia para um bucket **privado** do Backblaze B2. Nada fica no
GitHub. Para rodar na hora: aba **Actions → Backup semanal → Run workflow**.

Se uma execução falhar, o GitHub manda e-mail para o dono do repositório.

## Configuração (uma vez)

1. **Backblaze B2** (backblaze.com → B2 Cloud Storage → Try for Free):
   - *Buckets → Create a Bucket*: nome `porquinho-backup` (ou outro), **Private**, criptografia do
     servidor pode ficar ligada.
   - No bucket, *Lifecycle Settings*: "Keep prior versions for this number of days" ou uma regra que
     apague arquivos com mais de 365 dias (o quanto quiser guardar).
   - *Application Keys → Add a New Application Key*: acesso só a esse bucket, tipo **Write Only**.
     Anote o `keyID` e o `applicationKey` (este aparece uma vez só).
   - O endpoint S3 aparece na página do bucket (ex.: `s3.us-west-004.backblazeb2.com`).
2. **GitHub** → Settings → Secrets and variables → Actions:
   - Variáveis: `B2_ENDPOINT` = `https://` + endpoint; `B2_BUCKET` = nome do bucket.
   - Segredos: `BACKUP_DATABASE_URL` (URL do Neon), `BACKUP_PASSPHRASE` (senha longa, guarde no seu
     gerenciador de senhas — sem ela o backup não abre), `B2_KEY_ID`, `B2_APP_KEY`.

## Restaurar

1. Baixe o arquivo `porquinho-AAAA-MM-DD.dump.gpg` no painel do Backblaze (*Browse Files*).
2. Descriptografe:
   ```bash
   gpg --decrypt -o porquinho.dump porquinho-AAAA-MM-DD.dump.gpg   # pede a BACKUP_PASSPHRASE
   ```
3. Crie um banco vazio (no Neon: *Branches → Create branch* vazio, ou um projeto novo) e restaure:
   ```bash
   pg_restore --no-owner --no-privileges -d "postgresql://...novo-banco..." porquinho.dump
   ```
   Para ver o que tem antes: `pg_restore --list porquinho.dump`.
   Para recuperar só uma tabela: `pg_restore -t transactions --data-only -d ... porquinho.dump`.
4. Aponte o `DATABASE_URL` do Render para o banco restaurado (ou copie dele só o que precisa).
5. Apague o `porquinho.dump` descriptografado do seu computador quando terminar.
