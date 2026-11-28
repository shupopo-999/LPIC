# LPIC 学習サイトの開発環境

Django 5.2 と PostgreSQL 18.7 を使用します。以下の PowerShell コマンドはプロジェクトのルートで実行してください。

## 開発を始める

この PC では PostgreSQL を Windows ユーザー単位で起動します。PC の再起動後も次のコマンドで開発を再開できます。

```powershell
.\scripts\postgres.ps1 start
.\.venv\Scripts\python.exe manage.py runserver
```

学習者はアカウントを作成すると、同じブラウザーで解いたゲストの履歴も引き継げます。次回はユーザー名とパスワードでログインすると、解答履歴と復習リストを開けます。 [アカウント作成](http://127.0.0.1:8000/accounts/signup/) · [ログイン](http://127.0.0.1:8000/accounts/login/)

管理者が問題を追加するときは [Django 管理画面](http://127.0.0.1:8000/admin/) を使います。初回は次のコマンドで管理者のユーザー名とパスワードを設定してください。

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

## 試験と問題の登録

| レベル | 登録済みの試験コード |
| --- | --- |
| LPIC Level 1 | 101、102 |
| LPIC Level 2 | 201、202 |

各試験の画面で分野を選ぶと、その分野の未解答問題から演習を始められます。検索欄では、キーワード・分野名・出題項目や教材で問題を探せます。管理画面から追加する問題には、試験、分野、問題文、4つの選択肢、正解を1つ登録します。解説は任意です。

ホームには全体と試験別の正答率、解答済み問題数、要復習の問題数を表示します。正答率は四択の正解回数を四択の総解答回数で割った値です。同じ問題の再挑戦も1回に数え、「わからない」は不正解になります。移行前の回答は履歴と学習進捗に残ります。

Level 3 を追加するには、管理画面でレベル番号 `3`、対象の試験、その試験内の分野を順に登録し、問題を追加します。

## 収録教材と利用条件

各試験の収録数です。問題検索で教材を絞り込めます。

| 試験 | オリジナル | LPI公式教材 | Linux Journey | 合計 |
| --- | ---: | ---: | ---: | ---: |
| 101 | 60 | 226 | 426 | 712 |
| 102 | 60 | 259 | 190 | 509 |
| 201 | 60 | 0 | 175 | 235 |
| 202 | 60 | 0 | 84 | 144 |

LPI Learning Materials の日本語版から、101・102の演習および発展演習と掲載解答を原文で抜粋しています。四択部分は LPIC Lab が同じ学習項目に合わせて作成した確認問題です。公式教材の原文は演習・解答画面で開けます。© 2021 Linux Professional Institute Inc. 非営利での利用と改変禁止の条件が適用されます。 [101教材](https://learning.lpi.org/ja/learning-materials/101-500/) · [102教材](https://learning.lpi.org/ja/learning-materials/102-500/) · [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)

Linux Journey 日本語版の選択問題は、LPIC Lab が試験・分野別に分類し、選択肢を1つ追加して四択に編集しました。クレジットは Cindy Quach、LabEx チームおよび Linux Journey の貢献者に帰属します。掲載版にも同じライセンスを適用します。問題ごとの原文リンクは演習画面と解答画面にあります。 [Linux Journey](https://labex.io/linuxjourney) · [収録版の利用条件](https://github.com/labex-labs/linuxjourney/blob/1b3c5217a0c37ad60573f673a3f792c49a10d566/README.md#license-and-usage) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

## 公開環境での起動

既存のLinux実行環境で `DJANGO_SETTINGS_MODULE=lpic.production` を指定します。環境変数 `DJANGO_SECRET_KEY` に本番専用のランダムな鍵を、`PGHOST`、`PGDATABASE`、`PGUSER`、`PGPASSWORD` に本番のPostgreSQL接続情報を設定します。DBサーバーの証明書を検証するため、`PGSSLROOTCERT` に信頼するCA証明書のパスを指定できます。

```sh
python -m pip install -r requirements-production.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
gunicorn lpic.wsgi:application --bind "0.0.0.0:${PORT:-8000}"
```

マイグレーションは公開用の空のデータベースに1,600問を登録します。ローカルの学習者アカウントや回答履歴の転送は不要です。公開ホスト名は `lpic.shupopo.net` です。プロキシがオリジンのホスト名を送る構成では `DJANGO_ORIGIN_HOST` にその名前を設定します。HTTPSを終端する信頼済みのプロキシが外部からの `X-Forwarded-Proto` を取り除き正しい値を設定する場合に限り、`DJANGO_TRUST_PROXY_PROTO=1` を指定します。プロキシ経由の動的ページはキャッシュせず、Cookie、クエリ文字列、フォームのPOSTをオリジンに渡します。

## PostgreSQL の操作

```powershell
.\scripts\postgres.ps1 status
.\scripts\postgres.ps1 stop
```

この開発環境の接続先は `127.0.0.1:5432`、データベース名は `lpic`、接続ロールは `lpic_app` です。ロールには Django テスト用のデータベースを作成する権限があります。データファイルは `%LOCALAPPDATA%\LPIC\PostgreSQL\instance\data` に保存します。

Django はプロジェクト直下の `.pgpass` から接続パスワードを読み込みます。このファイルはバージョン管理の対象外です。別の PostgreSQL に接続するときは、環境変数 `PGHOST`、`PGPORT`、`PGDATABASE`、`PGUSER` と `PGPASSFILE` に接続情報とパスワードファイルのパスを指定します。

モデルや依存パッケージが更新されたら、仮想環境に反映してマイグレーションを適用してください。

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
```

SQL を直接実行するには、PowerShell の現在のセッションに `psql` の場所を追加し、Django の接続設定で開きます。

```powershell
$env:Path = "$env:LOCALAPPDATA\LPIC\PostgreSQL\18.7\bin;$env:Path"
.\.venv\Scripts\python.exe manage.py dbshell
```
