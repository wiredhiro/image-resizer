#!/bin/bash
set -e

# ==================================================
# GCP 画像リサイズサービス デプロイスクリプト
# ==================================================

# 設定（必要に応じて変更）
PROJECT_ID="${GCP_PROJECT_ID:-your-project-id}"
REGION="${GCP_REGION:-asia-northeast1}"
BUCKET_NAME="${GCP_BUCKET_NAME:-${PROJECT_ID}-image-resizer}"
FUNCTION_NAME="resize-image"

echo "=========================================="
echo "GCP 画像リサイズサービス デプロイ"
echo "=========================================="
echo "Project: ${PROJECT_ID}"
echo "Region: ${REGION}"
echo "Bucket: ${BUCKET_NAME}"
echo "=========================================="

# プロジェクトIDが設定されているか確認
if [ "$PROJECT_ID" = "your-project-id" ]; then
    echo "Error: GCP_PROJECT_ID を設定してください"
    echo "例: export GCP_PROJECT_ID=my-project"
    exit 1
fi

# gcloud設定
echo ">>> gcloud プロジェクト設定..."
gcloud config set project "$PROJECT_ID"

# APIを有効化
echo ">>> 必要なAPIを有効化..."
gcloud services enable cloudfunctions.googleapis.com
gcloud services enable cloudbuild.googleapis.com
gcloud services enable storage.googleapis.com
gcloud services enable eventarc.googleapis.com
gcloud services enable run.googleapis.com

# Cloud Storageバケット作成
echo ">>> Cloud Storageバケット作成..."
if ! gsutil ls -b "gs://${BUCKET_NAME}" &>/dev/null; then
    gsutil mb -l "$REGION" "gs://${BUCKET_NAME}"
    echo "バケット作成完了: ${BUCKET_NAME}"
else
    echo "バケットは既に存在します: ${BUCKET_NAME}"
fi

# uploadsフォルダ作成（プレースホルダー）
echo ">>> uploads/ フォルダ作成..."
echo "" | gsutil cp - "gs://${BUCKET_NAME}/uploads/.keep"

# Cloud Functions デプロイ
echo ">>> Cloud Functions デプロイ..."
gcloud functions deploy "$FUNCTION_NAME" \
    --gen2 \
    --runtime=python311 \
    --region="$REGION" \
    --source=. \
    --entry-point=resize_image \
    --trigger-event-filters="type=google.cloud.storage.object.v1.finalized" \
    --trigger-event-filters="bucket=${BUCKET_NAME}" \
    --memory=512MB \
    --timeout=120s \
    --set-env-vars="OUTPUT_BUCKET=${BUCKET_NAME}"

echo "=========================================="
echo "デプロイ完了!"
echo "=========================================="
echo ""
echo "使い方:"
echo "  gsutil cp your-image.jpg gs://${BUCKET_NAME}/uploads/"
echo ""
echo "リサイズ結果は以下に保存されます:"
echo "  gs://${BUCKET_NAME}/resized/thumbnail/"
echo "  gs://${BUCKET_NAME}/resized/medium/"
echo "  gs://${BUCKET_NAME}/resized/large/"
echo ""
