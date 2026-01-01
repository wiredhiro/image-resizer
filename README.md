# GCP 画像リサイズサービス

Cloud Storage + Cloud Functions を使用した画像自動リサイズサービス

## アーキテクチャ

```
[ユーザー] → [Cloud Storage: uploads/] → [Cloud Functions] → [Cloud Storage: resized/]
```

画像を `uploads/` フォルダにアップロードすると、自動的に3サイズにリサイズされます。

## リサイズサイズ

| サイズ名 | 最大寸法 | 用途 |
|---------|---------|------|
| thumbnail | 150x150 | 一覧表示用 |
| medium | 500x500 | 詳細ページ用 |
| large | 1200x1200 | フルサイズ表示用 |

- アスペクト比を維持
- 出力形式: WebP（高圧縮・高品質）

## 前提条件

- GCP アカウント
- gcloud CLI インストール済み
- 認証済み (`gcloud auth login`)

## デプロイ

```bash
# プロジェクトIDを設定
export GCP_PROJECT_ID=your-project-id

# オプション: リージョン変更（デフォルト: asia-northeast1）
export GCP_REGION=asia-northeast1

# オプション: バケット名変更（デフォルト: ${PROJECT_ID}-image-resizer）
export GCP_BUCKET_NAME=my-custom-bucket

# デプロイ実行
./deploy.sh
```

## 使い方

### 画像アップロード

```bash
# 単一ファイル
gsutil cp image.jpg gs://YOUR_BUCKET/uploads/

# 複数ファイル
gsutil cp *.jpg gs://YOUR_BUCKET/uploads/
```

### リサイズ結果の確認

```bash
# リサイズ結果一覧
gsutil ls gs://YOUR_BUCKET/resized/

# ダウンロード
gsutil cp gs://YOUR_BUCKET/resized/thumbnail/image.webp ./
```

## 対応フォーマット

入力: JPEG, PNG, GIF, WebP, BMP
出力: WebP

## カスタマイズ

### リサイズサイズ変更

`main.py` の `RESIZE_CONFIGS` を編集:

```python
RESIZE_CONFIGS = {
    "thumbnail": (150, 150),
    "medium": (500, 500),
    "large": (1200, 1200),
}
```

### 出力形式変更

`main.py` の `resized_image.save()` を編集:

```python
# JPEG出力の場合
resized_image.save(output_buffer, format="JPEG", quality=85)
output_path = f"resized/{size_name}/{name_without_ext}.jpg"
```

## ローカルテスト

```bash
# 依存関係インストール
pip install -r requirements.txt

# Functions Framework でローカル実行
functions-framework --target=resize_image --signature-type=cloudevent
```

## トラブルシューティング

### デプロイ時に権限エラーが発生する場合

初回デプロイ時、Eventarc や Cloud Storage のサービスアカウント権限不足でエラーになることがあります。

```bash
# プロジェクト番号を取得
PROJECT_NUMBER=$(gcloud projects describe $GCP_PROJECT_ID --format='value(projectNumber)')

# Cloud Storage サービスアカウントに Pub/Sub Publisher 権限を付与
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:service-${PROJECT_NUMBER}@gs-project-accounts.iam.gserviceaccount.com" \
  --role="roles/pubsub.publisher"

# Eventarc サービスアカウントに Storage 読み取り権限を付与
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-eventarc.iam.gserviceaccount.com" \
  --role="roles/storage.objectViewer"

# Eventarc サービスアカウントにイベント受信権限を付与
gcloud projects add-iam-policy-binding $GCP_PROJECT_ID \
  --member="serviceAccount:service-${PROJECT_NUMBER}@gcp-sa-eventarc.iam.gserviceaccount.com" \
  --role="roles/eventarc.eventReceiver"
```

権限付与後、再度 `./deploy.sh` を実行してください。

### バケットの通知クォータ超過エラー

既存の通知設定が残っている場合に発生します。

```bash
# 既存の通知設定を確認
gsutil notification list gs://$GCP_BUCKET_NAME

# 通知設定を削除（表示されたIDごとに実行）
gsutil notification delete gs://$GCP_BUCKET_NAME
```

### リサイズ結果が生成されない場合

1. Cloud Functions のログを確認:
```bash
gcloud functions logs read resize-image --region=asia-northeast1 --limit=50
```

2. 画像が `uploads/` フォルダにあるか確認:
```bash
gsutil ls gs://$GCP_BUCKET_NAME/uploads/
```

3. 対応フォーマット（JPEG, PNG, GIF, WebP, BMP）か確認

## クリーンアップ

リソースを削除する場合:

```bash
# Cloud Functions 削除
gcloud functions delete resize-image --region=asia-northeast1

# バケット削除（中身も全て削除されます）
gsutil rm -r gs://$GCP_BUCKET_NAME
```

## 料金目安

- Cloud Functions: 月200万回まで無料枠
- Cloud Storage: 5GB まで無料枠
- 詳細は [GCP料金計算ツール](https://cloud.google.com/products/calculator) を参照
