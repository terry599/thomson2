# ファーストAPI仕様書

製造進捗管理の試行プロトタイプを、FastAPI で動かすための仕様である。対象は `C:\Development\トムソン2` に展開済みの第6版の作業保存点で、完成版ではない。このソフトは本プロジェクトの作者が書いたものではなく、これを土台にする。

## 1. 現行構成

Flask は使っていない。HTTP は Python 標準ライブラリの `http.server` である。

### 起動

`runtime/start.bat` が Python 3.13 で `runtime/webui.py` を起動する。待ち受けは `127.0.0.1:5000` だけである。外部には出ていない。依存関係の宣言は `runtime/requirements.txt` の `openpyxl` のみで、Web フレームワークは入っていない。

`webui.py` の末尾で、起動のたびに次を実行してからサーバを立てる。

1. `app.init`
2. `revision6.init`
3. `expand.expand`
4. `operations.init`
5. `v3.init`
6. `operations.init6`
7. `v3.auto_match`

### ルーティング

入口は `runtime/webui.py` の `Handler` である。URL は `/` の1本で、画面の切り替えはクエリ `view` で行う。`presentation.py` がリンクとフォームを `/?view=名前` として直書きしている。

GET は `presentation.render` が HTML を返す。`view=column_script` のときだけ `runtime/columns.js` を返す。未知の `view` は `progress`（製造進捗管理）に落ちる。

画面名は次のとおり。

| view | 画面 |
| --- | --- |
| progress | 製造進捗管理 |
| product_order | 生産手配 |
| wip_order | 仕掛品手配 |
| edit | 工程製造指示 |
| work_order | 作業指示 |
| wip_result | 仕掛品実績 |
| process | 工程実績 |
| work | 作業実績 |
| H | H品目入庫 |
| receipt | S品目入庫 |
| allocate | S品目分配 |
| history | 実績履歴 |
| bom | BOM管理 |
| expanded_bom | 展開BOM |
| work_bom | 作業BOM管理 |
| match | Excel作業実績照合 |
| import | Excel初回取込 |
| review_issue | 確認事項 |
| sap_link | SAP指図照合 |
| sap_actual | SAP仕掛品・工程実績原票 |

POST は通常のフォームと、Excel 用の multipart の2種類である。フォームはフィールド `action` で処理を選ぶ。処理後は 303 で `/?view=` に戻す。登録系の action は `product`、`process`、`work`、`H`、`bom`、`edit`、`match`、`receipt`、`allocate`、`add_product`、`update_product`、`confirm_product`、`new_instruction`、`instruction_state`、`wip_result`、`sap_link`、`complete`、`reopen` である。

Excel は 20MB 以下の xlsx だけを受ける。初回取込は `app.import_excel`、SAP 原票は `revision6.ingest` を呼ぶ。

### SQLite

データベースファイルは `runtime/prototype.sqlite3` である。中身は試行データであり、本番データではない。接続は `app.connect()` がリクエストのたびに開き、`row_factory` を `sqlite3.Row` にし、外部キーを有効にする。テーブル作成と業務処理は `app.py`、`operations.py`、`expand.py`、`v3.py`、`revision6.py` に分かれている。画面用の HTML 組み立ては `presentation.py` にあり、データベースの定義とは別である。

### openpyxl

`openpyxl` は Excel の読み取りだけに使う。初回取込の対象シートは「作業実績」「生産手配」「ＢＯＭ抽出」で、2行目のヘッダが設計と一致しないファイルは拒否する。初回取込は1回限りで、既存の取込バッチがあるデータベースには上書きしない。SAP 原票の取込は別処理で、製番別の配分は保留のまま原行を保存する。

## 2. FastAPI への移行手順

業務ロジックと画面生成は動かさない。置き換えるのは `webui.py` の HTTP 受け口だけである。

### エンドポイント

`runtime/main.py` を新設し、今の URL を維持する。`presentation.py` のリンクを一括で書き換える移行にはしない。

- `GET /` はクエリ `view` を受け、`presentation.render` の HTML を返す。`view=column_script` のときは `columns.js` を返す。
- `POST /` はフォームの `action` を、今の `webui.py` と同じ分岐で実行する。成功も失敗も 303 で `/?view=` とメッセージに戻す。二重送信防止の token は残す。
- Excel の POST はアップロードファイルを一時ファイルに書き、20MB 以下かつ拡張子 xlsx のときだけ `app.import_excel` または `revision6.ingest` を呼ぶ。

起動時の初期化は、上の7段を FastAPI の lifespan に移す。

SQLite は `app.connect()` のまま、リクエストごとに開いて閉じる。接続をプロセス全体で共有しない。uvicorn のワーカーは1つにする。ファイルの場所は `runtime/prototype.sqlite3` のままとする。

`openpyxl` は残す。`runtime/requirements.txt` に `fastapi` と `uvicorn` を追加する。

### 起動方法

ローカルでの確認は、`runtime` をカレントにして次を実行する。

```
python -m uvicorn main:app --host 127.0.0.1 --port 5000
```

ブラウザで `http://127.0.0.1:5000/` を開き、進捗の表示、Excel 取込、登録、再表示を確認する。HTML を生成しただけでは合格にしない。

`start.bat` は Python 3.13 を指定している。こまくさで動いている既存の FastAPI は Python 3.11 である。載せる前に、このコードが 3.11 で動くことを確認するか、こまくさに 3.13 を入れる。

### uvicorn

開発中の待ち受けは `127.0.0.1` のままにする。利用者に渡す段階で、ホストを `0.0.0.0`、ポートを 8000 にする。

```
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

SSH のセッションが終わると、その子プロセスは一緒に止まる。こまくさで常時動かすときは、セッションから切り離した起動にする。

## 3. こまくさ上の 8000 番

こまくさの公開IPは 52.199.166.179 である。管理用の SSH は WireGuard 経由だけにする。

- 22 番（SSH）は外に出さない。AWS のセキュリティグループも変更しない。このPCからはトンネル越しに、`komakusa-develop@10.10.10.3` へ入る。
- 8000 番（FastAPI）は API 利用者向けの入口として、意図的に外へ開けてある。公開URLは `http://52.199.166.179:8000` である。

この試行画面を利用者向け入口にするときは、今 8000 番で動いている別の FastAPI（`C:\fastapi_app`、`POST /barcode`）を止めてから、本仕様の uvicorn を 8000 番で起動する。試行のまま社内確認にとどめる間は、8000 番をこの画面で置き換えない。

配置先は `C:\fastapi_app` ではなく、本プロトタイプ専用のフォルダとする。データベースは試行データの `prototype.sqlite3` をコピーし、原本は残す。

`https://api.hobby-jp.com/` は Cloudflare 経由のサーバー1のログイン画面であり、こまくさの 8000 番とは別の入口である。

## 4. 現行プロトタイプの問題点

`runtime` の試行コードを読んだ結果である。未修正のまま残っている。

- ログインは未実装である。待ち受けは `127.0.0.1:5000` だけなので、今は外から届かない。公開の 8000 番に出すと、到達できる人は誰でも登録と Excel 取込ができる。
- 数量は数値型ではなく、文字型のまま保存されている。
- データベースは 27 テーブルに分かれている。数量の型、外部キー、二次インデックスが揃っていない。
- `start.bat` は起動のたびに `pip install` する。`requirements.txt` は `openpyxl` だけで、バージョンは固定されていない。
- フォームの token は、表示のたびに新しい UUID を発行するだけである。セッションと照合していない。未使用の UUID を付けた POST は通る。二重送信の防止であり、CSRF の防止ではない。
- 検索フィルタは SQL の WHERE ではなく、取得済みの行をメモリ上で比較している。

次の点は、読んだ範囲では問題になっていなかった。

- 画面への出力は `presentation.py` の `e()` でエスケープしている。
- フォームの値は SQL の `?` で渡している。
- Excel は一時フォルダの固定名に書き、アップロードされたパスではファイルを開いていない。
