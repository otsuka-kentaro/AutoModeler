# サンプルフィクスチャとバリデータ

`/samples` 配下に並行開発を支援するモックデータ一式（ワンルーム、2LDK、オープンオフィス）が格納されています。SCHEMA は `docs/contracts/schemas` に準拠しており、`sample-validate` CLI で検証できます。

## 同梱内容

- `samples/<scenario>/glb_base.glb` : 契約準拠の GLB ベース
- `samples/<scenario>/scene.json` : `scene.schema.json` 対応メタデータ
- `samples/<scenario>/*.ops.json` : 材質/家具/照明 ops のダミー
- `src/vibe_samples/` : バリデータ実装（CLI + 検証ロジック）

## 使い方

```bash
sample-validate            # samples 配下の全ディレクトリを検証
sample-validate samples/one_room  # 個別ディレクトリのみ検証
```

検証ロジックは `jsonschema` と `pygltflib` に依存します。`pytest` で最小限の回帰テストを実行できます。
