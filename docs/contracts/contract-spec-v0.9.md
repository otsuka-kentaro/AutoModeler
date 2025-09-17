# 契約仕様 v0.9

## 1. 目的と背景
- 設計図から編集可能な3Dシーンを半自動生成するワークフローにおいて、glb_base・scene.json・各種 ops（materials / furniture / lighting）間の入出力契約を凍結し、チーム間の並行開発を可能にする。
- 本仕様は docs/project-overview.md に定義された全体アーキテクチャを前提とし、/ingest → /materials → /auto-place → /lighting → /compose のデータ授受を対象とする。

## 2. 適用範囲とバージョン
- 適用対象: ingest が生成する glb_base、scene.json、AI/ルール系が生成する materials.ops / furniture.ops / lighting.ops、compose が消費する各成果物。
- バージョン: 本書は v0.9。schema_version は "0.9.0" を既定値とし、将来メジャー更新時は互換チャネル（例: 0.9.x → 1.0.0）を明示する。
- 依存仕様: glTF 2.0（KHR 拡張の採否は §7参照）、JSON Schema 2020-12。

## 3. 共通方針
- 単位: 線形はメートル (m)、角度は度 (deg)。scene.json および各 ops の数値は SI ベースに統一する。
- 座標系: 右手系、+Y Up、+Z Forward、+X Right。全ファイルで一致させること。
- IDポリシー: 安定IDは `SCN_`/`LVL_`/`SPC_`/`WAL_`/`OPN_`/`N_`/`MAT_`/`LGT_`/`FUR_` プレフィックスとし、英大文字+数字+アンダースコア。glb ノード名と scene/ops の参照IDは 1:1 で紐付ける。
- バリデーション: JSON ベースの成果物は docs/contracts/schemas 配下の JSON Schema で検証する。glb_base は glTF Validator + 独自ルール（§4.4）。
- メタ情報: すべてのファイルは `ingest_id` を共有し、compose が整合性チェックできるようにする。

## 4. glb_base 契約
### 4.1 ノード階層と命名
- ルート: `Scene_Root`（extras.scene_contract.root=true）。
- 2階層目: `LEVEL_<ID>`。scene.json の level_id と一致。
- 3階層目: 用途別コンテナ `ZONE_<LEVEL>_<CATEGORY>`（CATEGORY = FLOORS / WALLS / CEILINGS / OPENINGS / FURNISHING_PLUG / LIGHTING_PLUG）。
- 実体ノード: `NODE_<CATEGORY>_<STABLE_ID>`。
- メッシュ名: `MESH_<CATEGORY>_<STABLE_ID>`。マテリアルはダミー `MAT_PLACEHOLDER` を割当。

### 4.2 extras フォーマット
- すべての編集対象ノードは `extras.scene_contract` を持つ。
```
{
  "scene_contract": {
    "schema_version": "0.9.0",
    "stable_id": "WAL_LVL00_001",
    "category": "wall",          // floor | wall | ceiling | door | window | opening | furnishing_slot | lighting_slot
    "subtype": "interior_partition",
    "tags": ["structural", "editable"],
    "unit_context": {"linear": "meter", "angular": "degree"},
    "axes": {"up": "+Y", "forward": "+Z", "handedness": "right"},
    "host_level_id": "LVL_00",
    "source_refs": [{"type": "ifc_guid", "value": "1J$H4sA"}],
    "metrics": {
      "area_m2": 12.5,
      "length_m": 4.5,
      "thickness_m": 0.12,
      "height_m": 2.7
    }
  }
}
```
- `category` と `metrics` のキーは §4.3 の定義に従う。不要なメトリクスは省略可。
- ノードが ops のターゲットになることを示す場合は `tags` に `"ops_target"` を付与。

### 4.3 カテゴリ別ルール
- `floor`: 水平トポロジ。`metrics` に `area_m2`、`perimeter_m`、`thickness_m` を推奨。
- `wall`: 垂直面。`metrics` に `length_m`、`height_m`、`thickness_m`。開口子ノードを子階層に持たない。
- `door`/`window`: `opening` カテゴリ。ジオメトリは枠含む。`metrics` に `width_m`、`height_m`、`sill_height_m`。
- `furnishing_slot`: 家具自動配置の参照点。ジオメトリは原点ガイドのみ。
- `lighting_slot`: ライト配置のアンカー。

### 4.4 バリデーション
- glTF Validator の Warning-free を必須。エクスポート前に法線・タンジェントを再計算。
- `extras.scene_contract.schema_version` が未設定の場合は compose が拒否する。
- `metrics` は m / 度基準で記録し、GLB 内で別単位にスケールしてはならない。
- `KHR_materials_variants` は glb_base では未使用。compose 後に追加。

## 5. scene.json 契約
- JSON Schema: `docs/contracts/schemas/scene.schema.json`。
- 主構造:
```
{
  "schema_version": "0.9.0",
  "ingest_id": "...",
  "project_id": "...",
  "units": {"linear": "meter", "angular": "degree"},
  "axes": {"up": "+Y", "forward": "+Z", "handedness": "right"},
  "levels": [...],
  "spaces": [...],
  "walls": [...],
  "openings": [...],
  "annotations": [...]
}
```
- `levels`: `level_id`, `name`, `elevation_m`（海抜基準）、`height_m`（オプション）。
- `spaces`: `space_id`, `name`, `function`（living / kitchen / bedroom / circulation / service / exterior / custom）、`level_id`、`glb_node_id`、`dimensions`（floor_area_m2, volume_m3, ceiling_height_m）、`boundary`（2Dポリゴン：右手系 XY 平面）。
- `walls`: `wall_id`, `name`, `level_id`, `space_ids`（最大2件）、`glb_node_id`, `length_m`, `height_m`, `thickness_m`, `axis`（start/end XYZ）、`openings`（opening_id リスト）、`tags`。
- `openings`: `opening_id`, `type`（door / window / void / custom）、`host_wall_id`, `glb_node_id`, `width_m`, `height_m`, `sill_height_m`, `head_height_m`, `offset_from_start_m`, `swing`（door の場合: `hinge_side`, `direction`）。
- `annotations`: 任意。寸法線・テキスト。`target_ids` で関連オブジェクトを列挙。

## 6. ops 契約
### 6.1 共通ヘッダー
- JSON Schema: `docs/contracts/schemas/<type>.schema.json`。
- 全 ops ファイルは以下を共有:
```
{
  "schema_version": "0.9.0",
  "ingest_id": "...",
  "ops_id": "MAT-20250917-001",
  "generated_at": "2025-09-17T09:00:00Z",
  "generator": {"name": "materials-ai", "version": "1.2.0"},
  "operations": [...]
}
```
- `operations` 各要素は `op`, `target`, `payload`, `confidence`, `notes` を持つ。`confidence` は 0.0–1.0。

### 6.2 materials.ops
- 目的: glb_base ノードへのマテリアル付与、バリアント定義。
- `op` 語彙:
  - `assign_material`: `target.node_id`, `payload.material_id`, `payload.variant_id?`, `payload.parameters`（粗さ等）。
  - `clear_material`: 既存割当解除。
  - `define_material_variant`: `payload.variant_id`, `payload.label`, `payload.description`, `payload.material_overrides`。
  - `set_uv_transform`: `payload.scale` (vec2), `payload.offset` (vec2), `payload.rotation_deg`。
- `material_id` はアセット辞書と一致。PBR値は glTF Metallic-Roughness 基準。

### 6.3 furniture.ops
- 目的: 家具／機器アセットの設置・更新。
- `op` 語彙:
  - `place_asset`: `payload.asset_id`, `payload.instance_id`, `payload.transform`（position xyz, rotation_deg xyz, scale xyz）, `payload.anchor_node_id`（slot ノード）。
  - `update_transform`: 既存 instance のトランスフォーム更新。
  - `swap_asset`: `payload.instance_id`, `payload.new_asset_id`。
  - `remove_asset`: instance 削除。`payload.instance_id`。
  - `set_constraint`: 動線や衝突条件。`payload.instance_id`, `payload.constraint_type`（keepout / clearance / wall_attach 等）。
- `target.node_id` はスロット、`payload.instance_id` は `FUR_INST_<UUID>` 形式。

### 6.4 lighting.ops
- 目的: IBL・ポイントライト等の設定。
- `op` 語彙:
  - `set_environment`: `payload.hdri_id`, `payload.intensity`, `payload.rotation_deg_y`。
  - `place_light`: `payload.light_id`, `payload.type`（directional / point / spot / area）、`payload.transform`, `payload.intensity_lux`, `payload.color_kelvin`, `payload.range_m`, `payload.spot`（inner_deg / outer_deg）。
  - `update_light`: 既存ライト更新。
  - `remove_light`: `payload.light_id`。
  - `set_volume_profile`: ポストプロ設定。`payload.profile_id`, `payload.parameters`（bloom, exposure 等）。
- `light_id` は `LGT_<UUID>`。`payload.type=directional` の場合、`range_m` を省略可。

### 6.5 バリデーション規則
- `op` 列挙外はエラー。schema_version が 0.9.x 以外の場合は compose が拒否。
- operations 配列は apply 順序通り。compose は idempotent を保証するため、同一 `payload.instance_id` への複数操作は `revision` 番号（オプション）で競合解決可能。

## 7. エンジン互換性と glTF 拡張
- 採用: `KHR_lights_punctual`（compose 後にライトを注入）、`KHR_materials_variants`（マテリアル差替え）、`EXT_mesh_gpu_instancing`（同型家具）、`KHR_texture_transform`。
- 非採用（v0.9 時点）: `KHR_draco_mesh_compression`（編集版では未使用、配布用のみ任意）、`KHR_materials_unlit`（必要時のみ明示）。
- メートル系を前提とし、Unity（メートル, +Y up）および WebGL（three.js, +Y up）で座標変換無しで利用可能。

## 8. サンプルと参考実装
- サンプル一式: `docs/contracts/samples/apartment_v0.9/`。
  - `scene.sample.json`
  - `materials.sample.ops.json`
  - `furniture.sample.ops.json`
  - `lighting.sample.ops.json`
  - `glb_base.nodes.sample.json`（glb extras 抜粋）
- サンプルは schema と整合するよう CI で検証すること。

## 9. 変更管理
- 破壊的変更はメジャーバージョンに反映し、`schema_version` を更新。
- 追加フィールドは既存ワークフローを壊さないよう、必ず optional とし、仕様書に `Introduced in v0.x` を追記。
- 仕様改訂は RFC 流儀で docs/contracts/changelog.md に記録（v0.9 作成時点では未作成）。

