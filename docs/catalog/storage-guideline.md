# アセット格納・命名規約 v1.0

## 目的
- 材質・家具・HDRI・レンダリングプロファイルの参照を安定化し、`materials.ops` / `furniture.ops` / `lighting.ops` から差替え可能な状態を保つ。
- 物理ファイルの配置と命名をカタログ (`docs/catalog/catalog.json`) と同期させ、CIで検証しやすい構造を提供する。

## AssetID 命名規約
- フォーマット: `<TYPE>_<THEME>_<SERIES><REV>`
  - `TYPE`: `MAT` (材質) / `FUR` (家具) / `HDRI` (環境マップ) / `PRF` (URP/HDRP プロファイル)。
  - `THEME`: 英大文字と数字 3–8 文字。用途やカテゴリを表す (`WALL`, `SOF`, `OFFICE` など)。
  - `SERIES`: 3 桁の連番または 2–4 文字の識別子 (`001`, `SECT`, `DINE`)。
  - `REV`: 任意。改訂時は `B`, `C` ... を付ける (`MAT_WALL_001B`)。既存配布分とバイナリ互換が壊れる場合のみインクリメント。
- 文字種: 英大文字・数字・アンダースコアのみ。
- AssetID は `catalog.json` の `asset_id` とファイルシステム上のフォルダ名を完全一致させる。
- PBR テクスチャや GLB を差し替える場合は旧 AssetID を廃止せず、新しい AssetID を登録して `swap_asset` / `assign_material` で切り替える。

## ディレクトリ構成
```
assets/
  materials/
    <AssetID>/            # 例: MAT_WALL_001
      source/             # 元の SBSAR / EXR / GLTF 等
      baked/              # エクスポート済みテクスチャ (PNG/KTX2)
      previews/           # 球体・平面プレビュー (JPG/GLB)
      metadata.json       # ローカル固有メタ (手元でのみ使用)
  furniture/
    <AssetID>/            # 例: FUR_SOF_001
      meshes/
        unity/            # Unity 用 GLB/Prefab
        gltf/
      materials/          # メッシュ固有マテリアル
      collisions/         # コリジョンメッシュ (任意)
      previews/
  lighting/
    hdri/
      <AssetID>/          # 例: HDRI_INT_001
        8k/
        4k/
        previews/
    profiles/
      URP/<AssetID>/
      HDRP/<AssetID>/
```
- `assets/` 直下は Git LFS 対象。`docs/catalog` の JSON は軽量メタデータのみを保持する。
- サイズが 100MB を超えるファイルはアーカイブせず、外部ストレージ (S3 等) の署名付き URL を `catalog.json` の `sources` に記載する。

## ファイル命名ルール
- テクスチャ: `<AssetID>_<map>_<resolution>.<ext>` (例: `MAT_WALL_001_basecolor_4k.png`)。
- GLB/Prefab: `<AssetID>_<lod>.glb` (`lod` = `lod0`, `lod1` など)。LOD が 1 つの場合は `lod0` 固定。
- HDRI: `<AssetID>_<exposureEV>EV_<resolution>.hdr`。
- Volume プロファイル: `<AssetID>.asset` (Unity アセット) とし、YAML の `m_Name` も AssetID と同名にする。

## メタデータ運用
- `catalog.json` は **単一真実源**。CI で JSON Schema を適用し、欠落や重複 AssetID を検出する。
- バージョン列 (`version_major`, `version_minor`) を保持し、小数点単位で互換性を管理。
- 追加フィールドは後方互換を壊さない範囲で自由に拡張する。数値単位はメートル / 秒 / Kelvin / EV を厳守。
- `last_verified` はコンテンツを QA した日付 (ISO8601) を記録し、半年で再検証を行う。

## カタログ更新フロー
1. 新規アセットを作成 → `assets/` 配下にフォルダを作成し、命名規約に従ってファイルを配置。
2. `catalog.json` にエントリを追加し、`asset_id`・寸法・設置制約・提供ファイルを記載。
3. `pytest` を実行して既存スキーマ／検証が通ることを確認。
4. レビュー後に main ブランチへ統合。必要に応じて LFS や外部ストレージのポインタも更新。

## 差替え運用のヒント
- 家具の差替え: `furniture.ops` の `swap_asset` で元 AssetID と新 AssetID を指定する。旧インスタンスを維持する場合は `update_transform` で配置調整。
- 材質の差替え: `materials.ops` の `assign_material` で `material_id` を `MAT_*` に更新。UV スケールは `set_uv_transform` に記録。
- HDRI の差替え: `lighting.ops` の `set_environment` の `payload.hdri_id` を変更し、必要なら対応プロファイルを `set_volume_profile` で更新。

## 将来拡張
- 今後 VEH (設備) や DEC (装飾) など TYPE を追加する場合は、本文書に追記し、`catalog.json` の `schema_version` をマイナーアップデートする。
- Schema 定義は `docs/catalog/schema/catalog.schema.json` を追加して管理予定 (v1.0 時点では未提供)。
