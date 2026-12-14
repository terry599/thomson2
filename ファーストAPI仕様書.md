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

### パス

トムソンの画面とメニューは、パスの先頭を `/thomson/` にする。`GET /` は `GET /thomson/`、`POST /` は `POST /thomson/` である。メニュー、画面遷移、フォームの戻り先、`columns.js` も `/thomson/` の配下に統一する。`presentation.py` のリンクとフォームは、この接頭辞に合わせて書き換える。

こまくさ既存の `POST /barcode` と `/docs` は、この接頭辞の外に残す。

### エンドポイント

`runtime/main.py` を新設する。

- `GET /thomson/` に `view` が無いときは、メニュー画面を返す。画面本体ではない。
- `GET /thomson/?view=名前` は、その画面の HTML を `presentation.render` で返す。`view=column_script` のときは `columns.js` を返す。
- `POST /thomson/` はフォームの `action` を、今の `webui.py` と同じ分岐で実行する。成功も失敗も 303 で `/thomson/?view=` とメッセージに戻す。二重送信防止の token は残す。
- Excel の POST も `POST /thomson/` で受け、一時ファイルに書き、20MB 以下かつ拡張子 xlsx のときだけ `app.import_excel` または `revision6.ingest` を呼ぶ。

起動時の初期化は、上の7段を FastAPI の lifespan に移す。

SQLite は `app.connect()` のまま、リクエストごとに開いて閉じる。接続をプロセス全体で共有しない。uvicorn のワーカーは1つにする。ファイルの場所は `runtime/prototype.sqlite3` のままとする。

`openpyxl` は残す。`runtime/requirements.txt` に `fastapi` と `uvicorn` を追加する。

### 起動方法

ローカルでの確認は、`runtime` をカレントにして次を実行する。

```
python -m uvicorn main:app --host 127.0.0.1 --port 5000
```

ブラウザで `http://127.0.0.1:5000/thomson/` を開き、進捗の表示、Excel 取込、登録、再表示を確認する。HTML を生成しただけでは合格にしない。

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

トムソンの画面を 8000 番に載せるときの URL は `http://52.199.166.179:8000/thomson/` である。`POST /barcode` はルートのまま残す。試行のまま社内確認にとどめる間は、公開の 8000 番へ出さない。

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

## 5. 設計書からの反映

根拠は `docs` の7ファイルである。実装の基準は `第5段階第6版_統合基本設計書.md` で、競合するときは第11章を優先する。それより新しい追補は `最新決定事項.md` と `コメント5-5の確認.md` である。`第5段階第6版_未確定事項説明確認書.md` の回答欄は空なので、無回答の事項は未確定のままにする。第7版と Excel 取込の検討書は継承と検討案であり、未確定の規則を確定させない。

第2節は、現行 `runtime` を FastAPI に移すときの受け口の話である。パスは `/thomson/` に統一する。画面の中身、メニュー順、数量の型は本節に合わせる。

### 4階層

製品、仕掛品、工程、作業の4階層は独立して持つ。上下の完成数は自動で集計しない。例外として連動させるのは H品目入庫と S品目分配だけである。二重計上は防ぐ。

### SAP と在庫

SAP との接続は Excel 取込だけである。内部の工程手配番号は SAP へ送らない。品目名だけでの照合はしない。SAP品目在庫は参照専用の受け皿で、このシステムでは増減しない。未入手は空欄とし、ゼロと区別する。在庫の基準日時と取込日時は別である。S品目の未分配在庫は SAP 在庫とは別の独立在庫である。

### 未確定

次は承認前に実装しない。

- SAP指図番号がプラントをまたいで一意かどうか
- まとめ手配の完成数を製番別に配分するかどうか。指図の完成累計と次工程への払出は別表示のままにする
- #工程と製品完成の同期。第7版は同期、第6版は独立が優先案で、競合は保留とする。両方の原データは残す
- S分配の訂正。マイナス分配、確定済み指示の変更、保留の解除は自動で行わない

未確定の自動配分、自動合算、訂正規則は追加しない。

### 数量の型

論理モデルの数量は小数型である。現行の `prototype.sqlite3` は数量を文字型で持っている。移行するときは対応表を作り、文字型から小数型へ変換する。既存データベースは削除も上書きもせず、原本を残して移す。

### 試行の範囲

設計書は FastAPI を指定していない。Python の Web を想定し、技術製品は未確定である。試行は Windows のローカル環境が前提で、認証、権限、同時更新、TLS は本番の別設計である。公開の 8000 番に出すことは、この試行範囲の外である。

### メニューと S分配

メニュー順は、05作業指示、18仕掛品実績、06工程実績、07作業実績とする。S分配は入庫伝票の選択から始めない。品目の未分配在庫を検索し、その品目の工程手配を選んで数量を入れる。在庫の再検証、分配、S工程への反映、上位の追加指示は、同じトランザクションで行う。確定済みの指示は上書きしない。

こまくさの `POST /barcode` は、この設計のバーコードではない。設計側のバーコードは指示書番号の印刷と読取で、様式も機器も未定である。

## 6. ログインとメニュー

第2節の `view` クエリは、製造進捗管理や生産手配などの画面本体に使う。ログイン画面とメニュー画面は、そのクエリ方式ではない。第4節のとおり、現行の `runtime` にはログインが無い。この節がその不足を埋める仕様である。実装するまでは、公開したときに誰でも登録できる、という問題は残る。

### ログイン

ログイン画面のパスは `/thomson/login` だけである。

- `GET /thomson/login` は、入力フォームを表示する。画面の題名と見出しは「トムソン プロトタイプ ログイン」である。欄は ID（ユーザー名）とパスワードの2つだけである。ボタンはログインだけで、戻るボタンは付けない。
- `POST /thomson/login` は、送られた ID とパスワードで認証する。試行で通る ID は「thomson」である。
- 未ログインで `/thomson/` 配下を開いたときは、`/thomson/login` へ戻す。
- 認証に成功したら、Cookie のセッションを発行し、`/thomson/` へ戻す。
- 一致しなければセッションは作らず、ログイン画面に戻す。
- ログアウトはセッションを消し、再び `/thomson/login` へ戻す。
- セッションは `/thomson/` 配下の画面と登録に必要である。`POST /barcode` と `/docs` は、このログインの対象外である。

現行プロトタイプにも設計書の試行範囲にも、ユーザー一覧とパスワードの保存先は無い。保存先とパスワードの扱いを決めるまで、ログインは実装しない。

### メニュー

`GET /thomson/` の初期表示はメニューである。利用できる画面へのリンクを一覧にする。リンク先は、各画面の `view` である。

| view | 画面 | リンク |
| --- | --- | --- |
| progress | 製造進捗管理 | `/thomson/?view=progress` |
| product_order | 生産手配 | `/thomson/?view=product_order` |
| wip_order | 仕掛品手配 | `/thomson/?view=wip_order` |
| edit | 工程製造指示 | `/thomson/?view=edit` |
| work_order | 作業指示 | `/thomson/?view=work_order` |
| wip_result | 仕掛品実績 | `/thomson/?view=wip_result` |
| process | 工程実績 | `/thomson/?view=process` |
| work | 作業実績 | `/thomson/?view=work` |
| H | H品目入庫 | `/thomson/?view=H` |
| receipt | S品目入庫 | `/thomson/?view=receipt` |
| allocate | S品目分配 | `/thomson/?view=allocate` |
| history | 実績履歴 | `/thomson/?view=history` |
| bom | BOM管理 | `/thomson/?view=bom` |
| expanded_bom | 展開BOM | `/thomson/?view=expanded_bom` |
| work_bom | 作業BOM管理 | `/thomson/?view=work_bom` |
| match | Excel作業実績照合 | `/thomson/?view=match` |
| import | Excel初回取込 | `/thomson/?view=import` |
| review_issue | 確認事項 | `/thomson/?view=review_issue` |
| sap_link | SAP指図照合 | `/thomson/?view=sap_link` |
| sap_actual | SAP仕掛品・工程実績原票 | `/thomson/?view=sap_actual` |

メニューの並びは第5節のとおり、05作業指示の次を18仕掛品実績にする。未ログインではこの一覧を出さず、ログイン画面へ戻す。

## 7. こまくさの FastAPI に機能を足す手順

対象は `C:\fastapi_app` である。今後、ここに機能を足すときは次を標準にする。

1. 変更の前に、既存の `main.py` を `main.py.bak` に残す。
2. 新機能は別ファイルのルータとして作り、`main.py` から読み込んで統合する。`main.py` を丸ごと置き換えない。
3. デプロイのあと、既存のエンドポイント（`POST /barcode` など）が壊れていないことを必ず確認する。
4. 8000番は外に開いている。新しい機能もインターネットから見える前提で、セキュリティを考慮する。
5. セッションが必要な機能は、session middleware を設定する。

## 8. 2026-12-14 の作業

この日に行ったことを残す。

1. 製造進捗管理の試行プロトタイプ（第6版）を `C:\Development\トムソン2` に展開し、構成を読んだ。起動指定は Python 3.13、データは SQLite、Excel は openpyxl、受け口は標準ライブラリの `http.server`、待ち受けは `127.0.0.1:5000` である。
2. 試行データ `runtime/prototype.sqlite3` を確認した。テーブルは 27、生産手配は 5 件である。
3. 問題点を洗い出し、第4節に書いた。認証が無いこと、数量が文字型であること、27 テーブルに分かれていること、パッケージの版が固定されていないこと、UUID トークンがセッションと照合されないこと、検索がメモリ上であることの6点である。
4. FastAPI への移行手順をこの仕様書にまとめ、GitHub の thomson2（https://github.com/terry599/thomson2）へ送った。
5. `docs` フォルダの7ファイルを同じリポジトリへ送った。統合基本設計書は 723 行である。
6. 設計書を読んだ。製品、仕掛品、工程、作業の4階層は独立である。SAP との接続は Excel 取込だけである。SAP の品目在庫は参照専用である。未確定事項は説明確認書の U6-01 から U6-06 の6項目である。
7. ログイン画面の仕様を第6節に追加した。パスは `/thomson/login`。欄は ID とパスワードの2つ、ボタンはログインだけである。
8. ログイン画面を `runtime/main.py` に実装した。認証は ID `thomson`、パスワード `0000`。見出しは「トムソン プロトタイプ ログイン」である。
9. こまくさ（10.10.10.3）の 8000 番 FastAPI に、ログイン画面をルータとして追加した。`POST /barcode` は残した。変更前の `main.py` は `C:\fastapi_app\main.py.bak` に残した。
10. こまくさの FastAPI に機能を足す標準手順5点を、第7節に書いた。
